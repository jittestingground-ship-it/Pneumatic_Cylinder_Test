import os
import subprocess
import sys
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, jsonify
import h5py  # Ensure h5py is installed: pip install h5py
import random
import smtplib
import json
import glob


import os
import subprocess
import sys
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, jsonify
import h5py
import random
import smtplib
import json
import glob

def find_external_drive():
    return "/media/kw/Seagate Expansion Drive"
#def find_external_drive():
  #  """Find the Seagate external drive by UUID (works on any Pi or user)."""
  #  pass
    #target_uuid = "E418D00818CFD826"  # <-- your Seagate's unique ID

   #try:
        #result = subprocess.run(['lsblk', '-o', 'NAME,MOUNTPOINT,UUID'], capture_output=True, text=True)
        #for line in result.stdout.splitlines():
            #if target_uuid in line:
               # parts = line.split()
               # if len(parts) >= 2:
                   # mount_point = parts[1]
                   # print(f"✅ Found external drive mounted at: {mount_point}")
                   # return mount_point
       # print("❌ External drive found by UUID but not mounted. Please plug it in or mount it.")
       # return None
   # except Exception as e:
    #    print(f"❌ Error checking drives: {e}")
     #   return None


# === Find and verify the external drive ===
EXT_DRIVE = "/media/kw/Seagate Expansion Drive"
if not os.path.exists(EXT_DRIVE):
    print(f"❌ No external drive found at {EXT_DRIVE} — cannot start autoproto.")
    sys.exit(1)

# === Define key external paths ===
DB_PATH = os.path.join(EXT_DRIVE, "OrderData.db")
EXT_TEST_DATA = os.path.join(EXT_DRIVE, "test_data")
EXT_REPORT_IMAGES = os.path.join(EXT_DRIVE, "report_images")

# === Sub-ID tracking helpers ===
def get_next_suffix(order_id):
    """
    Count how many test results already exist for this order ID
    and return the next suffix like 'T001'. The letter will be
    changed to P/F once the test result is known.
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS test_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT,
            sub_id TEXT,
            max_leak_pressure REAL,
            test_pass_fail INTEGER,
            saved_at TEXT
        )
    """)
    c.execute("SELECT sub_id FROM test_results WHERE order_id=?", (order_id,))
    rows = c.fetchall()
    conn.close()

    next_index = len(rows) + 1
    return f"T{next_index:03d}"  # temporary prefix (T=testing)


# Email configuration
DEFAULT_EMAIL = "kane@jitindustries.com"

app = Flask(__name__)

# Register header editor blueprint
from header_editor_routes import header_editor_bp
app.register_blueprint(header_editor_bp)

@app.route("/dashboard")
def dashboard():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    orders = c.execute("SELECT * FROM orders ORDER BY ts DESC").fetchall()
    conn.close()
    return render_template("dashboard.html", orders=orders)

@app.route("/details/<order_id>")
def details(order_id):



    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    order = c.execute("SELECT * FROM orders WHERE orderID=?", (order_id,)).fetchone()
    c.execute("SELECT sub_id FROM test_results WHERE order_id=? ORDER BY id ASC", (order_id,))
    all_sub_ids = [row[0] for row in c.fetchall()]
    # Fetch all test results for this order (for table display)
    c.execute("SELECT sub_id, test_pass_fail, max_leak_pressure, set_pressure, test_time, cycle_count, delta_a_avg, delta_b_avg, file_path, saved_at FROM test_results WHERE order_id=? ORDER BY id ASC", (order_id,))
    all_test_results = c.fetchall()

    selected_sub_id = request.args.get("sub_id")
    if not selected_sub_id and all_sub_ids:
        c.execute("SELECT sub_id FROM test_results WHERE order_id=? AND test_pass_fail=0 ORDER BY id ASC LIMIT 1", (order_id,))
        first_pass = c.fetchone()
        selected_sub_id = first_pass[0] if first_pass else all_sub_ids[0]

    # Fetch file_path for selected_sub_id
    test_file = None
    if selected_sub_id:
        c.execute("SELECT file_path FROM test_results WHERE order_id=? AND sub_id=?", (order_id, selected_sub_id))
        test_file_row = c.fetchone()
        if test_file_row and test_file_row[0]:
            test_file = (test_file_row[0],)
    conn.close()

    # This is the only place you need to fetch first_pass_suffix for display
    first_pass_suffix = None
    if all_sub_ids:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT sub_id FROM test_results WHERE order_id=? AND test_pass_fail=0 ORDER BY id ASC LIMIT 1", (order_id,))
        first_pass = c.fetchone()
        conn.close()
        first_pass_suffix = first_pass[0] if first_pass else None


    chart_data = {"pressure_a": [], "pressure_b": [], "timestamp": []}
    meta = {}

    # First check database for test file
    if test_file:
        try:
            with h5py.File(test_file[0], "r") as f:
                chart_data["pressure_a"] = f["data/pressure_a"][:].tolist()
                chart_data["pressure_b"] = f["data/pressure_b"][:].tolist()
                chart_data["timestamp"] = f["data/timestamp"][:].tolist()
                # Try to get metadata from attributes, fallback to datasets
                m = f["metadata"].attrs
                meta = dict(m.items())
                if not meta:
                    # Fallback: extract from datasets
                    md = f["metadata"]
                    try:
                        order_id_data = md["order_id"][()]
                        if isinstance(order_id_data, bytes):
                            order_id_data = order_id_data.decode("utf-8")
                        samples = md["samples"][()]
                        saved_at_data = md["saved_at"][()]
                        if isinstance(saved_at_data, bytes):
                            saved_at_data = saved_at_data.decode("utf-8")
                        pa_avg = sum(chart_data["pressure_a"]) / len(chart_data["pressure_a"]) if chart_data["pressure_a"] else 0
                        pb_avg = sum(chart_data["pressure_b"]) / len(chart_data["pressure_b"]) if chart_data["pressure_b"] else 0
                        max_diff = max(abs(a - b) for a, b in zip(chart_data["pressure_a"], chart_data["pressure_b"])) if chart_data["pressure_a"] and chart_data["pressure_b"] else 0
                        max_pressure = max(max(chart_data["pressure_a"]) if chart_data["pressure_a"] else 0, max(chart_data["pressure_b"]) if chart_data["pressure_b"] else 0)
                        meta = {
                            "order_id": order_id_data,
                            "samples": int(samples),
                            "saved_at": saved_at_data,
                            "set_pressure": 70.0,  # Not available in file, fallback
                            "avg_pressure_a": round(pa_avg, 2),
                            "avg_pressure_b": round(pb_avg, 2),
                            "max_leak_pressure": round(max_diff, 2),
                            "max_pressure": round(max_pressure, 2),
                            "cycle_count": 1,
                            "test_time": round(max(chart_data["timestamp"]) - min(chart_data["timestamp"]) if chart_data["timestamp"] else 0, 1),
                            "test_pass_fail": 1 if max_diff < 5 else 0,
                            "sub_id": selected_sub_id,
                        }
                    except Exception as e:
                        meta = {"message": f"Error extracting metadata: {str(e)}"}
        except Exception as e:
            test_file = None

    # If no database file, look in test_data folder where scanner saves
    if not test_file:
        test_data_dir = EXT_TEST_DATA
        if os.path.exists(test_data_dir):
            h5_files = glob.glob(f"{test_data_dir}/{order_id}_*.h5")
            if h5_files:
                latest_file = max(h5_files, key=os.path.getctime)
                try:
                    with h5py.File(latest_file, "r") as f:
                        pressure_a_data = f["data/pressure_a"][:]
                        pressure_b_data = f["data/pressure_b"][:]
                        timestamp_data = f["data/timestamp"][:]

                        chart_data["pressure_a"] = [float(x) for x in pressure_a_data]
                        chart_data["pressure_b"] = [float(x) for x in pressure_b_data]
                        chart_data["timestamp"] = [float(x) for x in timestamp_data]

                        # Normalize timestamp for charts
                        if chart_data["timestamp"]:
                            if max(chart_data["timestamp"]) > 100000:
                                start_time = min(chart_data["timestamp"]) / 1000
                                chart_data["timestamp"] = [(t / 1000) - start_time for t in chart_data["timestamp"]]
                            else:
                                start_time = min(chart_data["timestamp"])
                                chart_data["timestamp"] = [t - start_time for t in chart_data["timestamp"]]

                        # Create metadata from H5 file
                        if "metadata" in f:
                            try:
                                order_id_data = f["metadata/order_id"][()]
                                if isinstance(order_id_data, bytes):
                                    order_id_data = order_id_data.decode("utf-8")
                                samples = f["metadata/samples"][()]
                                saved_at_data = f["metadata/saved_at"][()]
                                if isinstance(saved_at_data, bytes):
                                    saved_at_data = saved_at_data.decode("utf-8")

                                pa_avg = sum(chart_data["pressure_a"]) / len(chart_data["pressure_a"])
                                pb_avg = sum(chart_data["pressure_b"]) / len(chart_data["pressure_b"])
                                max_diff = max(abs(a - b) for a, b in zip(chart_data["pressure_a"], chart_data["pressure_b"]))

                                                                
                                # === Use stored sub-ID (no new ID on view) ===
                                final_sub_id = selected_sub_id

                                


                                # Try to get set_pressure from HDF5 metadata, fallback to 70.0 if missing
                                try:
                                    set_pressure = f["metadata"].attrs["set_pressure"]
                                except Exception:
                                    set_pressure = 70.0
                                # Calculate max_pressure as the highest value in pressure_a or pressure_b
                                max_pressure = max(max(chart_data["pressure_a"]) if chart_data["pressure_a"] else 0, max(chart_data["pressure_b"]) if chart_data["pressure_b"] else 0)
                                meta = {
                                    "order_id": order_id_data,
                                    "samples": int(samples),
                                    "saved_at": saved_at_data,
                                    "set_pressure": set_pressure,
                                    "avg_pressure_a": round(pa_avg, 2),
                                    "avg_pressure_b": round(pb_avg, 2),
                                    "max_leak_pressure": round(max_diff, 2),
                                    "max_pressure": round(max_pressure, 2),
                                    "cycle_count": 1,
                                    "test_time": round(max(chart_data["timestamp"]) - min(chart_data["timestamp"]), 1),
                                    "test_pass_fail": 1 if max_diff < 5 else 0,
                                    "sub_id": final_sub_id,
                                }
                            except:
                                meta = {"samples": len(chart_data["pressure_a"]), "message": "Test data found"}
                        else:
                            meta = {"samples": len(chart_data["pressure_a"]), "message": "Test data found"}
                except Exception as e:
                    meta = {"message": f"Error reading test file: {str(e)}"}

    if not meta or (not chart_data["timestamp"] and "message" not in meta):
        meta = {"message": "No test data available for this order"}

    print(f"DEBUG: order_id={order_id} all_sub_ids={all_sub_ids}")
    return render_template(
        "details.html",
        order=order,
        meta=meta,
        chart_data=chart_data,
        all_sub_ids=all_sub_ids,         # <-- this must be present
        selected_sub_id=selected_sub_id, # <-- this too
        first_pass_suffix=first_pass_suffix,
        all_test_results=all_test_results
    )



@app.route("/report/<order_id>")
def report(order_id):
    # Connect to the existing database on the external drive

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Try to get the order and related test file
    order = c.execute("SELECT * FROM orders WHERE orderID=?", (order_id,)).fetchone()
    test_file = c.execute("SELECT file_path FROM testing_files WHERE order_id=?", (order_id,)).fetchone()
    conn.close()

    # --- Removed Excel JSON lookup code (no longer needed) ---

    # Prepare placeholders for chart data and metadata
    chart_data = {"pressure_a": [], "pressure_b": [], "timestamp": []}
    meta = {}

    # If test file exists in database, read it
    if test_file:
        try:
            with h5py.File(test_file[0], "r") as f:
                chart_data["pressure_a"] = f["data/pressure_a"][:].tolist()
                chart_data["pressure_b"] = f["data/pressure_b"][:].tolist()
                chart_data["timestamp"] = f["data/timestamp"][:].tolist()
                m = f["metadata"].attrs
                meta = dict(m.items())
        except:
            test_file = None

    # If no test file in DB, check external test_data folder
    if not test_file:
        test_data_dir = EXT_TEST_DATA
        if os.path.exists(test_data_dir):
            h5_files = glob.glob(f"{test_data_dir}/{order_id}_*.h5")
            if h5_files:
                latest_file = max(h5_files, key=os.path.getctime)
                try:
                    with h5py.File(latest_file, "r") as f:
                        # Read pressure and timestamp data
                        pressure_a_data = f["data/pressure_a"][:]
                        pressure_b_data = f["data/pressure_b"][:]
                        timestamp_data = f["data/timestamp"][:]
                        chart_data["pressure_a"] = [float(x) for x in pressure_a_data]
                        chart_data["pressure_b"] = [float(x) for x in pressure_b_data]
                        chart_data["timestamp"] = [float(x) for x in timestamp_data]

                        # Normalize timestamps to seconds
                        if chart_data["timestamp"]:
                            if max(chart_data["timestamp"]) > 100000:
                                start_time = min(chart_data["timestamp"]) / 1000
                                chart_data["timestamp"] = [(t/1000) - start_time for t in chart_data["timestamp"]]
                            else:
                                start_time = min(chart_data["timestamp"])
                                chart_data["timestamp"] = [t - start_time for t in chart_data["timestamp"]]

                        # Build test metadata
                        if "metadata" in f:
                            try:
                                order_id_data = f["metadata/order_id"][()]
                                if isinstance(order_id_data, bytes):
                                    order_id_data = order_id_data.decode('utf-8')
                                samples = f["metadata/samples"][()]
                                saved_at_data = f["metadata/saved_at"][()]
                                if isinstance(saved_at_data, bytes):
                                    saved_at_data = saved_at_data.decode('utf-8')

                                pa_avg = sum(chart_data["pressure_a"]) / len(chart_data["pressure_a"])
                                pb_avg = sum(chart_data["pressure_b"]) / len(chart_data["pressure_b"])
                                max_diff = max(abs(a - b) for a, b in zip(chart_data["pressure_a"], chart_data["pressure_b"]))

                                # Try to get set_pressure from HDF5 metadata, fallback to 70.0 if missing
                                try:
                                    set_pressure = f["metadata"].attrs["set_pressure"]
                                except Exception:
                                    set_pressure = 70.0
                                # Calculate max_pressure as the highest value in pressure_a or pressure_b
                                max_pressure = max(max(chart_data["pressure_a"]) if chart_data["pressure_a"] else 0, max(chart_data["pressure_b"]) if chart_data["pressure_b"] else 0)
                                meta = {
                                    "order_id": order_id_data,
                                    "samples": int(samples),
                                    "saved_at": saved_at_data,
                                    "set_pressure": set_pressure,
                                    "avg_pressure_a": round(pa_avg, 2),
                                    "avg_pressure_b": round(pb_avg, 2),
                                    "max_leak_pressure": round(max_diff, 2),
                                    "max_pressure": round(max_pressure, 2),
                                    "cycle_count": 1,
                                    "test_time": round(max(chart_data["timestamp"]) - min(chart_data["timestamp"]), 1),
                                    "test_pass_fail": 1 if max_diff < 5 else 0
                                }
                            except:
                                meta = {"samples": len(chart_data["pressure_a"]), "message": "Test data found"}
                        else:
                            meta = {"samples": len(chart_data["pressure_a"]), "message": "Test data found"}
                except Exception as e:
                    meta = {"message": f"Error reading test file: {str(e)}"}

    # If no test data found anywhere, show a clear message
    if not meta or (not chart_data["timestamp"] and "message" not in meta):
        meta = {"message": "No test data available for this order"}


    return render_template("report.html", order=order, meta=meta, chart_data=chart_data)



@app.route('/trigger_capture_report/<order_id>', methods=['POST'])
def trigger_capture_report(order_id):
    """Generate a report image for a specific order using the Playwright script."""
    try:
        # Confirm that the external report images path exists
        if not os.path.exists(EXT_REPORT_IMAGES):
            return jsonify({'status': False, 'message': 'Report images directory not found.'}), 500

        # Run the Playwright script for the given order ID
        result = subprocess.run(
            ['/home/kw/Desktop/newcly_a/venv/bin/python', 'capture_and_preview.py', order_id],
            cwd='/home/kw/Desktop/newcly_a',
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            print(f"✅ Report generated successfully for order {order_id}")
            return jsonify({'status': True, 'message': 'Image processed successfully'})
        else:
            print(f"⚠️ Report generation failed: {result.stderr}")
            return jsonify({'status': False, 'message': 'Report generation failed', 'error': result.stderr}), 500

    except Exception as e:
        print(f"❌ Error triggering report: {e}")
        return jsonify({'status': False, 'message': f'Error triggering report: {str(e)}'}), 500


@app.route('/report_image/<filename>')
def serve_report_image(filename):
    """Serve report images safely from the external drive."""
    from flask import send_from_directory
    if not os.path.exists(os.path.join(EXT_REPORT_IMAGES, filename)):
        return jsonify({'status': False, 'message': 'Report image not found.'}), 404
    return send_from_directory(EXT_REPORT_IMAGES, filename)


@app.route('/email_preview/<order_id>')
def email_preview(order_id):
    """Display the email preview for a given order."""
    if not order_id:
        return jsonify({'status': False, 'message': 'Invalid order ID.'}), 400
    return render_template('email_preview.html', order_id=order_id)

@app.route("/send_email/<order_id>", methods=["POST"])
def send_email(order_id):
    """Send the test report image for the given order via email."""

    # --- Step 1: Get order info from database ---
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        order = c.execute("SELECT * FROM orders WHERE orderID=?", (order_id,)).fetchone()
        test_file = c.execute("SELECT file_path FROM testing_files WHERE order_id=?", (order_id,)).fetchone()
        conn.close()
    except Exception as e:
        return jsonify({"status": "Error", "error": f"Database error: {e}"}), 500

    if not order:
        return jsonify({"status": "Error", "error": f"No order found for ID {order_id}"}), 404

   
    # --- Step 3: Locate report image ---
    img_path = os.path.join(EXT_REPORT_IMAGES, f"{order_id}.png")
    if not os.path.exists(img_path):
        return jsonify({"status": "Error", "error": f"Report image not found at {img_path}"}), 404

    # --- Step 4: Prepare and send the email ---
    sender = "jitrndhost@gmail.com"
    password = "ddko ocle ezwa gsmt"
    to_addr = DEFAULT_EMAIL
    subject = f"Report Image for Order {order_id}"

    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart
    from email.mime.base import MIMEBase
    from email import encoders

    msg = MIMEMultipart('related')
    msg['From'] = sender
    msg['To'] = to_addr
    msg['Subject'] = subject

    from flask import render_template_string
    # Load promo config for header
    config_path = os.path.join(os.path.dirname(__file__), 'header_editor', 'promo_config.json')
    with open(config_path, 'r') as f:
        config = json.load(f)
    # Render the email body using Jinja2 template
    html = render_template(
        "email_body.html",
        order_id=order_id,
        config=config
    )
    msg.attach(MIMEText(html, 'html'))


    # Attach report image
    try:
        with open(img_path, 'rb') as f:
            img = MIMEBase('image', 'png')
            img.set_payload(f.read())
            encoders.encode_base64(img)
            img.add_header('Content-ID', '<reportimage>')
            img.add_header('Content-Disposition', 'inline', filename=os.path.basename(img_path))
            msg.attach(img)

        # Attach promo image for header
        promo_path = os.path.join(os.path.dirname(__file__), 'static', 'promos', 'current_promo.png')
        with open(promo_path, 'rb') as f:
            promo_img = MIMEBase('image', 'png')
            promo_img.set_payload(f.read())
            encoders.encode_base64(promo_img)
            promo_img.add_header('Content-ID', '<promoimage>')
            promo_img.add_header('Content-Disposition', 'inline', filename='current_promo.png')
            msg.attach(promo_img)

        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender, password)
        server.sendmail(sender, to_addr, msg.as_string())
        server.quit()
        print(f"✅ Email sent successfully to {to_addr} for order {order_id}")
        return jsonify({"status": "Success", "message": f"Report image sent to {to_addr}"})
    except Exception as e:
        print(f"❌ Error sending email: {e}")
        return jsonify({"status": "Error", "error": str(e)}), 500




if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=True)