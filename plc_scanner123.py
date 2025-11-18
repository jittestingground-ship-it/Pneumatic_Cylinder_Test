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
TEST_PASS_FAIL = 49     #DS50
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
                
                # Auto-send email after test completion
                self.send_test_email(order_id, len(pressure_a))
                
                # Signal system monitor that test result is recorded
                with open('/home/kw/Desktop/newcly_a/test_complete.flag', 'w') as f:
                    f.write(order_id)
                    
            else:
                self.log("⚠️ No data collected")
                self.log("⚠️ No Data - Test Failed")
                
        finally:
            client.write_coil(START_COIL, False, slave=1)
            client.close()
    
    def send_test_email(self, order_id, sample_count):
        """Auto-send email with screenshot of preview page"""
        try:
            self.log(f"📧 Capturing email preview for {order_id}...")
            
            # Wait for data to be fully saved
            time.sleep(2)
            
            # Take screenshot of email preview page
            preview_url = f"http://localhost:5050/email_preview/{order_id}"
            screenshot_path = f"/tmp/email_preview_{order_id}.png"
            
            # Use chromium to capture screenshot
            screenshot_cmd = [
                "chromium-browser", "--headless", "--disable-gpu",
                "--window-size=1200,800", "--screenshot=" + screenshot_path,
                preview_url
            ]
            
            result = subprocess.run(screenshot_cmd, capture_output=True, timeout=30)
            
            if os.path.exists(screenshot_path):
                # Send email with screenshot attachment
                sender = "jitrndhost@gmail.com"
                password = "ddko ocle ezwa gsmt"
                to_addr = "kane@jitindustries.com"
                
                msg = MIMEMultipart()
                msg['From'] = sender
                msg['To'] = to_addr
                msg['Subject'] = f"Test Results Complete - Order {order_id}"
                
                # Embed screenshot inline
                with open(screenshot_path, 'rb') as f:
                    img = MIMEImage(f.read())
                    img.add_header('Content-ID', '<test_results>')
                    img.add_header('Content-Disposition', 'inline')
                    msg.attach(img)
                
                # Add HTML body to display full image without cropping
                html_body = f'<html><body style="margin:0; padding:10px; overflow:auto;"><img src="cid:test_results" alt="Test Results {order_id}" style="width:100%; height:auto; display:block;"></body></html>'
                msg.attach(MIMEText(html_body, 'html'))
                
                server = smtplib.SMTP("smtp.gmail.com", 587)
                server.starttls()
                server.login(sender, password)
                server.sendmail(sender, to_addr, msg.as_string())
                server.quit()
                
                # Clean up screenshot file
                os.remove(screenshot_path)
                
                self.log(f"📧 Email with screenshot sent for {order_id}")
            else:
                self.log(f"📧 Screenshot failed for {order_id}")
                
        except Exception as e:
            self.log(f"📧 Email failed: {str(e)}")
    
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