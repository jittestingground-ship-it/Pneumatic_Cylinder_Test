import sqlite3
import os

EXT_DRIVE = "/media/kw/Seagate Expansion Drive"
DB_PATH = os.path.join(EXT_DRIVE, "Test_Calculations.db")

def add_file_path_column():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Check if file_path column exists
    c.execute("PRAGMA table_info(calculations)")
    columns = [row[1] for row in c.fetchall()]
    if 'file_path' not in columns:
        c.execute("ALTER TABLE calculations ADD COLUMN file_path TEXT")
        print("file_path column added.")
    else:
        print("file_path column already exists.")
    conn.commit()
    conn.close()

if __name__ == "__main__":
    add_file_path_column()
    print("Checked/added file_path column in calculations table.")
