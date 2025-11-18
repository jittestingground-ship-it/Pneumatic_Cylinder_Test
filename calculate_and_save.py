import os
import h5py
import sqlite3
import glob
from datetime import datetime

EXT_DRIVE = "/media/kw/Seagate Expansion Drive"
CALC_DB_PATH = os.path.join(EXT_DRIVE, "Test_Calculations.db")
TEST_DATA_DIR = os.path.join(EXT_DRIVE, "test_data")

# Helper to get next sub_id (like autoproto)
def get_next_sub_id(order_id):
    conn = sqlite3.connect(CALC_DB_PATH)
    c = conn.cursor()
    c.execute("SELECT sub_id FROM calculations WHERE order_id=?", (order_id,))
    rows = c.fetchall()
    conn.close()
    next_index = len(rows) + 1
    return f"T{next_index:03d}"

def calculate_and_save(order_id):
    h5_files = sorted(glob.glob(f"{TEST_DATA_DIR}/{order_id}_*.h5"))
    if not h5_files:
        print(f"No HDF5 files found for order_id {order_id}")
        return
    for h5_file in h5_files:
        with h5py.File(h5_file, "r") as f:
            pa = f["data/pressure_a"][:]
            pb = f["data/pressure_b"][:]
            ts = f["data/timestamp"][:]
            samples = len(pa)
            pa_avg = sum(pa) / samples if samples else 0
            pb_avg = sum(pb) / samples if samples else 0
            max_diff = max(abs(a - b) for a, b in zip(pa, pb)) if samples else 0
            # Calculate the highest pressure used during the test
            max_pressure = max(max(pa) if len(pa) else 0, max(pb) if len(pb) else 0)
            test_pass_fail = 1 if max_diff < 5 else 0
            set_pressure = 70.0
            cycle_count = 1
            test_time = round(max(ts) - min(ts), 1) if samples else 0
            saved_at = None
            if "metadata" in f:
                try:
                    saved_at = f["metadata/saved_at"][()]
                    if isinstance(saved_at, bytes):
                        saved_at = saved_at.decode("utf-8")
                except Exception:
                    saved_at = datetime.now().isoformat()
            else:
                saved_at = datetime.now().isoformat()

            # Determine sub_id as P001, P002, ... for pass, F001, F002, ... for fail
            prefix = 'P' if test_pass_fail == 0 else 'F'
            conn = sqlite3.connect(CALC_DB_PATH)
            c = conn.cursor()
            c.execute("SELECT sub_id FROM calculations WHERE order_id=? AND sub_id LIKE ?", (order_id, f'{prefix}%'))
            existing = c.fetchall()
            # Extract numbers after prefix, find max, increment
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
            # Insert into calculations table with file_path
            c.execute("""
                INSERT INTO calculations (
                    order_id, sub_id, saved_at, set_pressure, avg_pressure_a, avg_pressure_b, max_leak_pressure, max_pressure, cycle_count, test_time, test_pass_fail, samples, file_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                order_id, sub_id, saved_at, set_pressure, round(pa_avg,2), round(pb_avg,2), round(max_diff,2), round(max_pressure,2), cycle_count, test_time, test_pass_fail, samples, h5_file
            ))
            conn.commit()
            conn.close()
            print(f"Inserted calculations for {order_id} sub_id {sub_id} (file: {h5_file})")

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python3 calculate_and_save.py <order_id>")
    else:
        calculate_and_save(sys.argv[1])
