import asyncio
import websockets
import serial
import serial.tools.list_ports
import json
import time

# Find Arduino
def find_arduino():
    ports = serial.tools.list_ports.comports()
    for port in ports:
        if 'Arduino' in port.description or 'CH340' in port.description or 'USB' in port.description:
            return port.device
    for port in ports:
        if 'COM' in port.device:
            return port.device
    return None

# Global state
clients = set()
arduino = None

# Connection status tracking
signal_history = []
HISTORY_SIZE = 20

def detect_connection_status(signal_value):
    """Detect if electrodes are properly connected based on signal pattern"""
    global signal_history
    signal_history.append(signal_value)
    if len(signal_history) > HISTORY_SIZE:
        signal_history.pop(0)
    
    if len(signal_history) < 10:
        return "initializing"
    
    # Check for rapid oscillation between extremes (electrodes disconnected)
    extreme_count = sum(1 for s in signal_history if s < 50 or s > 1000)
    if extreme_count > len(signal_history) * 0.7:
        return "electrodes_disconnected"
    
    # Check for stuck at max (module possibly disconnected)
    max_count = sum(1 for s in signal_history if s > 1000)
    if max_count == len(signal_history):
        return "module_disconnected"
    
    # Check for stuck at zero (module possibly disconnected)
    zero_count = sum(1 for s in signal_history if s < 10)
    if zero_count == len(signal_history):
        return "module_disconnected"
    
    return "connected"

def calculate_touch(signal_value):
    if signal_value < 200:
        return 10
    elif signal_value < 300:
        return 8
    elif signal_value < 350:
        return 6
    elif signal_value < 380:
        return 4
    elif signal_value < 400:
        return 3
    elif signal_value < 420:
        return 2
    elif signal_value < 450:
        return 1
    else:
        return 0

async def broadcast(message):
    if clients:
        dead = set()
        for client in clients:
            try:
                await client.send(message)
            except:
                dead.add(client)
        clients.difference_update(dead)

async def handler(websocket):
    clients.add(websocket)
    print(f" Client connected! Total: {len(clients)}")
    try:
        await websocket.wait_closed()
    finally:
        clients.discard(websocket)
        print(f" Client disconnected. Total: {len(clients)}")

last_plant_data = {"signal": 0, "touch": 0, "status": "initializing"}
last_idle_broadcast = 0
last_status = "initializing"
last_status_print = 0

async def read_serial():
    global arduino, last_plant_data, last_idle_broadcast, last_status, last_status_print
    while True:
        try:
            if arduino and arduino.in_waiting:
                line = arduino.readline().decode('utf-8', errors='ignore').strip()
                if line.isdigit():
                    signal_value = int(line)
                    touch = calculate_touch(signal_value)
                    status = detect_connection_status(signal_value)
                    
                    last_plant_data = {"signal": signal_value, "touch": touch, "status": status}
                    data = json.dumps({
                        "type": "plant_data",
                        "data": last_plant_data
                    })
                    
                    # Print status change warnings
                    if status != last_status or (time.time() - last_status_print) > 5:
                        last_status = status
                        last_status_print = time.time()
                        if status == "electrodes_disconnected":
                            print(f" ⚠️  ELECTRODES NOT CONNECTED - Attach electrodes to plant/skin")
                        elif status == "module_disconnected":
                            print(f" ⚠️  ECG MODULE ISSUE - Check AD8232 connection to Arduino")
                        elif status == "connected":
                            print(f" ✅ CONNECTED - Signal: {signal_value}")
                    else:
                        print(f" TOUCH: {touch}/10 - Signal: {signal_value}")
                    
                    await broadcast(data)
            else:
                # No Arduino or no data
                if arduino is None:
                    last_plant_data["status"] = "arduino_disconnected"
                if clients and (time.time() - last_idle_broadcast) > 1.0:
                    last_idle_broadcast = time.time()
                    await broadcast(json.dumps({"type": "plant_data", "data": last_plant_data}))
        except Exception as e:
            print(f"Error: {e}")
        await asyncio.sleep(0.05)

async def main():
    global arduino
    
    # Start WebSocket server first so browser can connect even without Arduino
    server = await websockets.serve(handler, "127.0.0.1", 8765)
    
    print("\n" + "="*60)
    print(" BIOSPOTIFY BRIDGE")
    print("="*60)
    print(" WebSocket: ws://127.0.0.1:8765")
    
    print(" Finding Arduino...")
    port = find_arduino()
    if port:
        try:
            arduino = serial.Serial(port, 115200, timeout=1)
            await asyncio.sleep(2)
            arduino.reset_input_buffer()
            print(f" Arduino: {port} OK")
        except Exception as e:
            print(f" Serial error (Arduino not used): {e}")
            arduino = None
    else:
        print(" No Arduino found - Touch will show 0 until you connect one.")
    
    print("="*60 + "\n")
    
    await read_serial()

if __name__ == "__main__":
    asyncio.run(main())
