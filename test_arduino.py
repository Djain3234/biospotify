"""
BioSpotify Quick Start - Simplified Arduino Reader
Reads Arduino serial data and displays it in real-time
"""

import serial
import serial.tools.list_ports
import time

print("\n" + "="*60)
print("🌿 BIOSPOTIFY - Arduino Reader")
print("="*60 + "\n")

# Find Arduino
print("🔍 Searching for Arduino...")
arduino_port = None
ports = serial.tools.list_ports.comports()

for port in ports:
    print(f"  Found: {port.device} - {port.description}")
    if 'Arduino' in port.description or 'CH340' in port.description or 'USB' in port.description:
        arduino_port = port.device
        print(f"  ✅ Selected: {arduino_port}")
        break

if not arduino_port:
    print("\n❌ No Arduino found!")
    print("Available ports:")
    for i, port in enumerate(ports):
        print(f"  {i}: {port.device}")
    choice = input("\nEnter port number: ")
    arduino_port = ports[int(choice)].device

# Connect
try:
    ser = serial.Serial(arduino_port, 115200, timeout=1)
    time.sleep(2)
    print(f"\n✅ Connected to {arduino_port}")
    print("\n" + "="*60)
    print("📊 LIVE DATA (press Ctrl+C to stop):")
    print("="*60 + "\n")
    
    while True:
        if ser.in_waiting:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if line:
                print(line)
                
                # Parse and display nicely
                if line.startswith("PLANT:"):
                    parts = line.split(',')
                    data = {}
                    for part in parts:
                        key, val = part.split(':')
                        data[key] = val
                    
                    # Visual indicator for touch
                    touch = int(data.get('TOUCH', 0))
                    if touch > 0:
                        print(f"  🌟 TOUCH DETECTED! Intensity: {touch}/10 " + "█"*touch)
                    
except KeyboardInterrupt:
    print("\n\n👋 Stopping...")
except Exception as e:
    print(f"\n❌ Error: {e}")
finally:
    if 'ser' in locals():
        ser.close()
    print("Disconnected.")
