#!/usr/bin/env python3
"""
Check if PLC is ready to start a test
"""
from pymodbus.client import ModbusTcpClient

def check_plc_ready():
    print("=== PLC Readiness Check ===")
    
    client = ModbusTcpClient('192.168.0.11', port=502)
    if not client.connect():
        print("❌ Cannot connect to PLC")
        return False
    
    print("✅ PLC Connected")
    
    # Check important status registers
    print("\n--- Status Registers ---")
    
    status_regs = [
        (6, "DS7 (Pressure A)"),
        (7, "DS8 (Pressure B)"), 
        (9, "DS10 (Set Pressure)"),
        (13, "DS14 (Test Time)"),
        (16, "DS17 (Cycle Count)"),
        (38, "DS39 (Max Leak Pressure)"),
        (49, "DS50 (Test Pass/Fail)"),
        (51, "DS52 (Delta A Avg)"),
        (52, "DS53 (Delta B Avg)")
    ]
    
    for addr, name in status_regs:
        result = client.read_holding_registers(addr, 1, slave=1)
        if not result.isError():
            value = result.registers[0]
            print(f"{name}: {value}")
        else:
            print(f"{name}: ERROR")
    
    # Check important coils
    print("\n--- Control Coils ---")
    
    coil_addrs = [
        (16384, "C1 (Test Running)"),
        (16534, "C151 (Start Trigger)")
    ]
    
    for addr, name in coil_addrs:
        result = client.read_coils(addr, 1, slave=1)
        if not result.isError():
            state = "ON" if result.bits[0] else "OFF"
            print(f"{name}: {state}")
        else:
            print(f"{name}: ERROR")
    
    # Check a range of coils around the important ones to see what else might be relevant
    print("\n--- Nearby Coils (might indicate system status) ---")
    
    # Check coils around C1 
    result = client.read_coils(16380, 10, slave=1)
    if not result.isError():
        for i, bit in enumerate(result.bits):
            coil_num = 16380 + i
            if bit:  # Only show ON coils
                print(f"C{coil_num - 16383} (addr {coil_num}): ON")
    
    # Check for any error conditions
    print("\n--- Potential Error Conditions ---")
    
    # Read some registers that might indicate errors or status
    error_regs = [
        (0, "DS1 (System Status?)"),
        (1, "DS2 (Error Code?)"),
        (2, "DS3 (Ready Status?)"),
        (3, "DS4 (Calibration?)"),
        (4, "DS5 (Safety?)"),
        (5, "DS6 (Mode?)")
    ]
    
    for addr, name in error_regs:
        result = client.read_holding_registers(addr, 1, slave=1)
        if not result.isError():
            value = result.registers[0]
            if value != 0:  # Only show non-zero values
                print(f"{name}: {value}")
    
    client.close()
    return True

if __name__ == "__main__":
    check_plc_ready()