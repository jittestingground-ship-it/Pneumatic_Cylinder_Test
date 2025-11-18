import sqlite3
import os

EXT_DRIVE = "/media/kw/Seagate Expansion Drive"
DB_PATH = os.path.join(EXT_DRIVE, "Test_Calculations.db")

def create_calculations_table():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS calculations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT,
            sub_id TEXT,
            saved_at TEXT,
            set_pressure REAL,
            avg_pressure_a REAL,
            avg_pressure_b REAL,
            max_leak_pressure REAL,
            cycle_count INTEGER,
            test_time REAL,
            test_pass_fail INTEGER,
            samples INTEGER
        )
    """)
    conn.commit()
    conn.close()

if __name__ == "__main__":
    create_calculations_table()
    print("Test_Calculations.db and calculations table created.")
