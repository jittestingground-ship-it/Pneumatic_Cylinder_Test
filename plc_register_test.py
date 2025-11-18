from pymodbus.client import ModbusTcpClient

PLC_IP = "192.168.0.11"
PLC_PORT = 502

# Register addresses (from scanner_gui.py)
SET_PRESSURE = 9    # DS10 
TEST_TIME = 13      # DS14
CYCLE_COUNT = 16    # DS17
MAX_LEAK_PRESSURE = 38  # DS39 
TEST_PASS_FAIL = 49     # DS50   0=Pass, 1=Fail
DELTA_A_AVG = 51        # DS52
DELTA_B_AVG = 52        # DS53

registers = [
    ("set_pressure", SET_PRESSURE),
    ("test_time", TEST_TIME),
    ("cycle_count", CYCLE_COUNT),
    ("max_leak_pressure", MAX_LEAK_PRESSURE),
    ("test_pass_fail", TEST_PASS_FAIL),
    ("delta_a_avg", DELTA_A_AVG),
    ("delta_b_avg", DELTA_B_AVG),
]

def read_register(client, addr):
    rr = client.read_holding_registers(addr, 1, slave=1)
    if not rr.isError():
        return rr.registers[0]
    return None

def main():
    client = ModbusTcpClient(PLC_IP, port=PLC_PORT)
    if not client.connect():
        print(f"Failed to connect to PLC at {PLC_IP}:{PLC_PORT}")
        return
    print(f"Connected to PLC at {PLC_IP}:{PLC_PORT}")
    for name, addr in registers:
        value = read_register(client, addr)
        print(f"{name} (address {addr}): {value}")
    client.close()

if __name__ == "__main__":
    main()
