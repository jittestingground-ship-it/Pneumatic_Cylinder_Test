#!/usr/bin/env python3
import tkinter as tk
from tkinter import scrolledtext
import time
import numpy as np
import h5py
import os
import random
from datetime import datetime
from pymodbus.client import ModbusTcpClient
import serial
import threading
import smtplib
import subprocess
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from autoproto import find_external_drive


# Find external drive


EXT_DRIVE = find_external_drive()
if EXT_DRIVE is None:
    print("Error: External drive not found")
    exit(1)
    
DATA_DIR = os.path.join(EXT_DRIVE, "test_data")

# Config
PLC_IP = "192.168.0.11"
PLC_PORT = 502
SERIAL_PORT = "/dev/ttyUSB0"
SERIAL_BAUD = 9600
MAX_SAMPLES = 10000
INTERVAL = 0.01


# Timing configuration
WAIT_FOR_C15_ON = 10      # seconds to wait for test start watching c1 instead of c15
WAIT_FOR_C15_OFF = 300    # seconds max test duration
SCANNER_TIMEOUT = 3      # seconds to wait for barcode scan
SCAN_RETRY_DELAY = 1      # seconds between scan attempts



# Modbus addresses
START_COIL = 16534   # C151 triggers test
RUN_COIL = 16384    # C1 = test running
PRESSURE_ADDR = 6   # DS7 (Pressure A)
REG_COUNT = 2       # DS7 + DS8
SET_PRESSURE = 9    # DS10 
TEST_TIME = 13      # DS14
CYCLE_COUNT = 16    # DS17
MAX_LEAK_PRESSURE = 38  #DS39 
TEST_PASS_FAIL = 49     #DS50   1=Pass, 2=Fail
DELTA_A_AVG = 51        #DS52
DELTA_B_AVG = 52        #DS53


class ScannerGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Scanner Activity")
        self.root.geometry("400x300+350+200")  # Centered height
        self.root.configure(bg='#2c3e50')
        
        # Keep window on top and prevent focus issues
        self.root.attributes('-topmost', True)
        self.root.lift()
        self.root.focus_force()
        
        # Status display
        self.status_label = tk.Label(self.root, text="Scanner Initializing...", 
                                   font=("Arial", 16, "bold"), fg="white", bg='#2c3e50')
        self.status_label.pack(pady=20)
        
        # PLC Status Indicator
        self.plc_frame = tk.Frame(self.root, bg='#2c3e50')
        self.plc_frame.pack(pady=10)
        
        self.plc_status_label = tk.Label(self.plc_frame, text="PLC Status:", 
                                       font=("Arial", 12, "bold"), fg="white", bg='#2c3e50')
        self.plc_status_label.pack(side='left', padx=5)
        
        # Status light (circle)
        self.status_light = tk.Label(self.plc_frame, text="●", font=("Arial", 20), 
                                   fg="gray", bg='#2c3e50')
        self.status_light.pack(side='left', padx=5)
        
        # PLC status text
        self.plc_text = tk.Label(self.plc_frame, text="Checking...", 
                               font=("Arial", 12), fg="white", bg='#2c3e50')
        self.plc_text.pack(side='left', padx=5)
        
        # Activity log
        self.log_text = scrolledtext.ScrolledText(self.root, width=50, height=15,
                                                bg='#34495e', fg='white', font=("Courier", 10))
        self.log_text.pack(padx=10, fill='both', expand=True)
        
        self.running = True
        self.log("Scanner GUI Started")
        
        # Start PLC monitoring thread
        self.plc_thread = threading.Thread(target=self.monitor_plc_status, daemon=True)
        self.plc_thread.start()
        
        # Start scanner thread
        self.scanner_thread = threading.Thread(target=self.continuous_scan_loop, daemon=True)
        self.scanner_thread.start()
        
    def log(self, message):
        # Thread-safe GUI update
        self.root.after(0, lambda: self._update_log(message))
        
    def _update_log(self, message):
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)
        
    def update_status(self, status):
        # Thread-safe GUI update
        self.root.after(0, lambda: self._update_status(status))

    def _update_status(self, status):
        self.status_label.config(text=status)

    def update_plc_status(self, connected, status_text, error_msg=None):
        """Update PLC status indicator"""
        if connected:
            self.root.after(0, lambda: self.status_light.config(fg="green"))
            self.root.after(0, lambda: self.plc_text.config(text=status_text, fg="lightgreen"))
        else:
            self.root.after(0, lambda: self.status_light.config(fg="red"))
            self.root.after(0, lambda: self.plc_text.config(text=status_text, fg="lightcoral"))
            if error_msg:
                self.log(f"❌ PLC Error: {error_msg}")
    
    def monitor_plc_status(self):
        """Continuously monitor PLC connection status"""
        while self.running:
            try:
                client = ModbusTcpClient(PLC_IP, port=PLC_PORT)
                if client.connect():
                    # Test reading a coil to verify communication
                    coil = client.read_coils(RUN_COIL, 1, slave=1)
                    if not coil.isError():
                        is_running = coil.bits[0]
                        status = "RUNNING" if is_running else "READY"
                        
                        # Try to read pressure values for live display in main status
                        try:
                            rr = client.read_holding_registers(PRESSURE_ADDR, REG_COUNT, slave=1)
                            if not rr.isError():
                                pa, pb = rr.registers[0], rr.registers[1]
                                status_detail = f"{status} | P_A:{pa} P_B:{pb}"
                                self.update_status("Scanner Running")
                            else:
                                status_detail = f"{status} | Pressure: N/A"
                                self.update_status("Scanner Running")
                        except:
                            status_detail = status
                            self.update_status("Scanner Running")
                            
                        self.update_plc_status(True, "Connected")
                        # Don't print debug info since status is now in main display
                    else:
                        self.update_plc_status(False, "Read Error", "Cannot read coil data")
                        self.update_status("❌ PLC Read Error")
                    client.close()
                else:
                    self.log(f"[DEBUG] PLC connection failed to {PLC_IP}:{PLC_PORT}")
                    self.update_plc_status(False, "Disconnected", f"Cannot connect to {PLC_IP}:{PLC_PORT}")
                    self.update_status("❌ PLC Disconnected")
                    
            except Exception as e:
                self.log(f"[DEBUG] Exception in monitor_plc_status: {e}")
                self.update_plc_status(False, "Error", str(e))
                self.update_status("❌ PLC Error")
                
            time.sleep(2)  # Check every 2 seconds for more responsive updates
        
    def get_barcode(self):
        try:
            ser = serial.Serial(SERIAL_PORT, SERIAL_BAUD, timeout=.1)
            self.log(f"Scanner ready on {SERIAL_PORT}")
            self.update_status("Scanner Running")
            
           # Wait up to 5 seconds for a barcode
            start_time = time.time()
            while self.running and (time.time() - start_time) < SCANNER_TIMEOUT:
                line = ser.readline().decode(errors="ignore").strip()
                if line:
                    self.log(f"📦 Scanned: {line}")
                    # Clear scanner buffer to prevent memory full error
                    ser.write(b'RESET\r\n')
                    time.sleep(0.1)  # Give scanner time to process reset
                    ser.close()
                    return line
            time.sleep(0.1)  # Small delay
        
            # Timeout - no barcode detected
            ser.close()
            return None
        
        except Exception as e:
            self.log("Please connect scanner.")
            self.update_status("Please connect scanner.")
            time.sleep(2)
            return None
            
    def run_test(self, order_id):
        self.log(f"🔧 Initializing Test: {order_id}")
        self.log(f"Starting test for {order_id}")

        client = ModbusTcpClient(PLC_IP, port=PLC_PORT)
        if not client.connect():
            self.log("❌ PLC connection failed")
            return

        try:
            self.log("🚀 Starting PLC Test Sequence")
            client.write_coil(START_COIL, True, slave=1)
            self.log("▶️ PLC test started")

            # Collect data
            timestamps, pressure_a, pressure_b = [], [], []
            self.log("⏳ Waiting for PLC Response...")

            start_wait = time.time()
            while True:
                coil = client.read_coils(RUN_COIL, 1, slave=1)
                if not coil.isError() and coil.bits[0]:
                    self.log("✅ PLC Active - Test Running")
                    self.log("📊 Test running...")
                    break
                if time.time() - start_wait > WAIT_FOR_C15_ON:  # Wait up to 60 seconds for C1 coil activation
                    self.log("❌ Test timeout - C1 coil did not activate within 60 seconds")
                    return
                # Show remaining wait time
                elapsed = time.time() - start_wait
                remaining = 60 - elapsed
                self.log(f"⏳ Waiting for C1 coil... {remaining:.0f}s remaining")
                time.sleep(0.5)

            # Data collection loop with live updates
            sample_count = 0
            last_update_time = time.time()
            test_start_time = time.time()  # Record when test data collection starts

            for i in range(MAX_SAMPLES):
                coil = client.read_coils(RUN_COIL, 1, slave=1)
                if coil.isError() or not coil.bits[0]:
                    self.log("⏹️ Test Sequence Complete")
                    self.log("⏹️ Test complete")
                    break

                rr = client.read_holding_registers(PRESSURE_ADDR, REG_COUNT, slave=1)
                if not rr.isError():
                    pressure_a.append(rr.registers[0])
                    pressure_b.append(rr.registers[1])
                    sample_count += 1

                    # Live status updates every 0.5 seconds
                    if time.time() - last_update_time > 0.5:
                        # Suppress raw numeric data; only update time
                        last_update_time = time.time()
                else:
                    pressure_a.append(-1)
                    pressure_b.append(-1)
                    self.log(f"⚠️ Read Error - Sample {sample_count}")

                # Store timestamp as seconds from test start (0, 0.01, 0.02, etc.)
                elapsed_seconds = time.time() - test_start_time
                timestamps.append(elapsed_seconds)
                time.sleep(INTERVAL)



            # Save data with live feedback
            if len(pressure_a) > 0:
                self.log(f"💾 Saving {len(pressure_a)} samples...")
                file_path = f"{DATA_DIR}/{order_id}_{datetime.now().strftime('%Y%m%dT%H%M%S')}.h5"


                with h5py.File(file_path, "w") as f:
                    self.log("💾 Writing timestamp data...")
                    f.create_dataset("data/timestamp", data=np.array(timestamps), compression="gzip")

                    self.log("💾 Writing pressure A data...")
                    f.create_dataset("data/pressure_a", data=np.array(pressure_a), compression="gzip")

                    self.log("💾 Writing pressure B data...")
                    f.create_dataset("data/pressure_b", data=np.array(pressure_b), compression="gzip")

                    self.log("💾 Writing metadata...")
                    meta_grp = f.create_group("metadata")
                    meta_grp.create_dataset("order_id", data=order_id.encode('utf-8'))
                    meta_grp.create_dataset("samples", data=len(pressure_a))
                    meta_grp.create_dataset("saved_at", data=datetime.now().isoformat().encode('utf-8'))
                    # Store actual timestamp for metadata (not the 0-based test timestamps)
                    meta_grp.create_dataset("test_started_at", data=int(test_start_time * 1000))  # Original timestamp in ms

                self.log(f"✅ Saved: {file_path} ({len(pressure_a)} samples)")

                # --- Read all required PLC result registers after test completes ---
                plc_results = {}
                def safe_read(addr, count=1):
                    rr = client.read_holding_registers(addr, count, slave=1)
                    if not rr.isError():
                        if count == 1:
                            return rr.registers[0]
                        return rr.registers
                    return -1 if count == 1 else [-1]*count

                plc_results['set_pressure'] = safe_read(SET_PRESSURE)
                plc_results['test_time'] = safe_read(TEST_TIME)
                plc_results['cycle_count'] = safe_read(CYCLE_COUNT)
                plc_results['max_leak_pressure'] = safe_read(MAX_LEAK_PRESSURE)
                plc_results['test_pass_fail'] = safe_read(TEST_PASS_FAIL)
                plc_results['delta_a_avg'] = safe_read(DELTA_A_AVG)
                plc_results['delta_b_avg'] = safe_read(DELTA_B_AVG)



                # --- Determine test result and sub_id, and save to test_results table ---
                import sqlite3
                DB_PATH = os.path.join(EXT_DRIVE, "OrderData.db")
                pa_avg = sum(pressure_a) / len(pressure_a)
                pb_avg = sum(pressure_b) / len(pressure_b)
                max_diff = max(abs(a - b) for a, b in zip(pressure_a, pressure_b))
                # Use PLC's pass/fail: 1 = pass ('P'), 2 = fail ('F')
                test_pass_fail = int(plc_results['test_pass_fail'])
                if test_pass_fail == 1:
                    prefix = 'P'
                elif test_pass_fail == 2:
                    prefix = 'F'
                else:
                    prefix = 'X'  # Unexpected value



                # Enforce sub_id prefix logic right before sub_id is created
                db_inserted = False
                conn = sqlite3.connect(DB_PATH)
                c = conn.cursor()
                c.execute("CREATE TABLE IF NOT EXISTS test_results (id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT, sub_id TEXT, max_leak_pressure REAL, test_pass_fail INTEGER, saved_at TEXT)")
                columns = [row[1] for row in c.execute("PRAGMA table_info(test_results)")]
                alter_map = {
                    'set_pressure': 'REAL',
                    'test_time': 'REAL',
                    'cycle_count': 'REAL',
                    'delta_a_avg': 'REAL',
                    'delta_b_avg': 'REAL'
                }
                for col, typ in alter_map.items():
                    if col not in columns:
                        c.execute(f"ALTER TABLE test_results ADD COLUMN {col} {typ}")
                c.execute("SELECT sub_id FROM test_results WHERE order_id=? AND sub_id LIKE ?", (order_id, f'{prefix}%'))
                existing = c.fetchall()
                max_num = 0
                for row in existing:
                    sid = row[0]
                    if sid and sid.startswith(prefix):
                        try:
                            num = int(sid[1:])
                            if num > max_num:
                                max_num = num
                        except Exception:
                            pass
                sub_id = f"{prefix}{max_num+1:03d}"

                # --- Insert test result into database, robustly matching schema and column order ---
                c.execute("""
                    INSERT INTO test_results 
                    (order_id, sub_id, max_leak_pressure, test_pass_fail, saved_at,
                     set_pressure, test_time, cycle_count, delta_a_avg, delta_b_avg, file_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    order_id, sub_id, plc_results.get('max_leak_pressure'), test_pass_fail,
                    datetime.now().isoformat(),
                    plc_results.get('set_pressure'), plc_results.get('test_time'),
                    plc_results.get('cycle_count'), plc_results.get('delta_a_avg'),
                    plc_results.get('delta_b_avg'),
                    file_path
                ])
                conn.commit()
                conn.close()


                # Signal system monitor that test result is recorded
                with open('/home/kw/Desktop/newcly_a/test_complete.flag', 'w') as f:
                    f.write(order_id)

                # --- Auto-send report only if test passes AND all required qty have passed ---
                if test_pass_fail == 1:
                    try:
                        import sqlite3
                        DB_PATH = os.path.join(EXT_DRIVE, "OrderData.db")
                        conn = sqlite3.connect(DB_PATH)
                        c = conn.cursor()
                        # Get required qty for this order
                        c.execute("SELECT qty FROM orders WHERE orderID=?", (order_id,))
                        row = c.fetchone()
                        qty_required = int(row[0]) if row and row[0] is not None else 1
                        # Count number of passing tests for this order
                        c.execute("SELECT COUNT(*) FROM test_results WHERE order_id=? AND test_pass_fail=1", (order_id,))
                        pass_count = c.fetchone()[0]
                        conn.close()
                        if pass_count == qty_required:
                            self.log(f"All required tests PASSED ({pass_count}/{qty_required}). Triggering report and email...")
                            import requests
                            resp = requests.post(f"http://localhost:5050/trigger_capture_report/{order_id}", timeout=30)
                            if resp.status_code == 200:
                                self.log("Report and email sent successfully.")
                            else:
                                self.log(f"Report/email trigger failed: {resp.text}")
                        else:
                            self.log(f"Test PASSED ({pass_count}/{qty_required}), waiting for all to pass before sending report/email.")
                    except Exception as e:
                        self.log(f"Error checking pass count or triggering report/email: {e}")
                else:
                    self.log("Test FAILED: Report/email will NOT be sent.")

            else:
                self.log("⚠️ No data collected")
                self.log("⚠️ No Data - Test Failed")

        finally:
            client.write_coil(START_COIL, False, slave=1)
            client.close()
    
    
    def run_scanner_subprocess(self):
        # Run scanner.py as a subprocess and capture its output
        proc = subprocess.Popen(['python', 'scanner.py'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=os.getcwd())
        while self.running:
            line = proc.stdout.readline()
            if line:
                self.log(line.strip())  # Display in GUI log
            time.sleep(0.1)
            proc.terminate()
                
    def show(self):
        try:
            self.root.mainloop()
        finally:
            self.running = False

    def stop_scanner_subprocess(self):
        self.running = False


    def continuous_scan_loop(self):
        while self.running:
            try:
                # Get barcode
                barcode = self.get_barcode()
                if barcode:
                    self.log(f"Scanned barcode: {barcode}")
                    # Run the test
                    self.run_test(barcode)
                else:
                    self.log("No barcode detected, waiting...")
                
                # Wait 1 second before next scan
                time.sleep(1)
            
            except Exception as e:
                self.log(f"Scan error: {str(e)}")
                time.sleep(2)  # Wait longer on error


if __name__ == "__main__":
    app = ScannerGUI()
    app.show()