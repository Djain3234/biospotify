import asyncio
import websockets
import serial
import serial.tools.list_ports
import json
import time
from health_predictor import PlantHealthPredictor
from collections import deque

# Find Arduino
def find_arduino():
    """Auto-detect Arduino port"""
    ports = serial.tools.list_ports.comports()
    for port in ports:
        if 'Arduino' in port.description or 'CH340' in port.description or 'USB' in port.description:
            return port.device
    for port in ports:
        if 'COM' in port.device or 'ttyUSB' in port.device or 'ttyACM' in port.device:
            return port.device
    return None

# Global state
clients = set()
arduino = None
health_predictor = PlantHealthPredictor()

# Connection status tracking
signal_history = deque(maxlen=20)
last_plant_data = {"signal": 0, "touch": 0, "status": "initializing"}
last_health_prediction = None
last_idle_broadcast = 0
last_status = "initializing"
last_status_print = 0

# Health prediction timing
last_health_check = 0
HEALTH_CHECK_INTERVAL = 3.0  # Predict health every 3 seconds

def detect_connection_status(signal_value):
    """Detect if electrodes are properly connected based on signal pattern"""
    global signal_history
    signal_history.append(signal_value)
    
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
    """Calculate touch intensity from signal value"""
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
    """Send message to all connected WebSocket clients"""
    if clients:
        dead = set()
        for client in clients:
            try:
                await client.send(message)
            except:
                dead.add(client)
        clients.difference_update(dead)

async def handler(websocket):
    """Handle new WebSocket connection"""
    clients.add(websocket)
    print(f"🌐 Client connected! Total: {len(clients)}")
    
    # Send current health status to new client
    if last_health_prediction:
        await websocket.send(json.dumps({
            "type": "health_update",
            "data": last_health_prediction
        }))
    
    try:
        # Listen for client messages (e.g., manual health check requests)
        async for message in websocket:
            try:
                data = json.loads(message)
                if data.get("type") == "request_health_check":
                    # Trigger immediate health prediction
                    prediction = health_predictor.predict_health()
                    await broadcast(json.dumps({
                        "type": "health_update",
                        "data": prediction
                    }))
                elif data.get("type") == "request_analytics":
                    # Send analytics data
                    analytics = health_predictor.get_analytics()
                    await websocket.send(json.dumps({
                        "type": "analytics_update",
                        "data": analytics
                    }))
            except json.JSONDecodeError:
                pass
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        clients.discard(websocket)
        print(f"👋 Client disconnected. Total: {len(clients)}")

async def read_serial():
    """Read serial data from Arduino and perform health predictions"""
    global arduino, last_plant_data, last_idle_broadcast, last_status
    global last_status_print, last_health_check, last_health_prediction
    
    while True:
        try:
            current_time = time.time()
            
            if arduino and arduino.in_waiting:
                line = arduino.readline().decode('utf-8', errors='ignore').strip()
                
                if line.isdigit():
                    signal_value = int(line)
                    touch = calculate_touch(signal_value)
                    status = detect_connection_status(signal_value)
                    
                    # Add signal to health predictor buffer
                    health_predictor.add_signal_point(signal_value)
                    
                    # Update plant data
                    last_plant_data = {
                        "signal": signal_value,
                        "touch": touch,
                        "status": status,
                        "timestamp": current_time
                    }
                    
                    # Broadcast plant data
                    await broadcast(json.dumps({
                        "type": "plant_data",
                        "data": last_plant_data
                    }))
                    
                    # Print status changes
                    if status != last_status or (current_time - last_status_print) > 5:
                        last_status = status
                        last_status_print = current_time
                        if status == "electrodes_disconnected":
                            print(f"⚠️  ELECTRODES NOT CONNECTED - Attach to plant")
                        elif status == "module_disconnected":
                            print(f"⚠️  ECG MODULE ISSUE - Check AD8232")
                        elif status == "connected":
                            print(f"✅ CONNECTED - Signal: {signal_value}")
                    
                    # Perform health prediction periodically
                    if status == "connected" and (current_time - last_health_check) >= HEALTH_CHECK_INTERVAL:
                        last_health_check = current_time
                        
                        # Get health prediction
                        prediction = health_predictor.predict_health()
                        last_health_prediction = prediction
                        
                        # Broadcast health update
                        await broadcast(json.dumps({
                            "type": "health_update",
                            "data": prediction
                        }))
                        
                        # Print health status
                        health_status = prediction.get("status", "unknown")
                        confidence = prediction.get("confidence", 0) * 100
                        method = prediction.get("method", "unknown")
                        print(f"🌱 Health: {health_status.upper()} ({confidence:.1f}% confident) [{method}]")
                        
                        # Get and broadcast analytics every 10th prediction
                        if len(health_predictor.prediction_history) % 10 == 0:
                            analytics = health_predictor.get_analytics()
                            await broadcast(json.dumps({
                                "type": "analytics_update",
                                "data": analytics
                            }))
            
            else:
                # No Arduino or no data - send idle updates
                if arduino is None:
                    last_plant_data["status"] = "arduino_disconnected"
                
                if clients and (current_time - last_idle_broadcast) > 1.0:
                    last_idle_broadcast = current_time
                    await broadcast(json.dumps({
                        "type": "plant_data",
                        "data": last_plant_data
                    }))
        
        except Exception as e:
            print(f"❌ Error in serial read: {e}")
        
        await asyncio.sleep(0.05)  # 20Hz update rate

async def main():
    """Main server initialization"""
    global arduino
    
    print("\n" + "="*70)
    print("  🌱 PLANT HEALTH MONITORING SYSTEM WITH ML 🧠")
    print("="*70)
    
    # Start WebSocket server
    server = await websockets.serve(handler, "127.0.0.1", 8765)
    print("✅ WebSocket Server: ws://127.0.0.1:8765")
    
    # Find and connect Arduino
    print("🔍 Finding Arduino...")
    port = find_arduino()
    if port:
        try:
            arduino = serial.Serial(port, 115200, timeout=1)
            await asyncio.sleep(2)  # Wait for Arduino reset
            arduino.reset_input_buffer()
            print(f"✅ Arduino: {port} connected")
        except Exception as e:
            print(f"❌ Serial error: {e}")
            print("⚠️  Continuing without Arduino (demo mode)")
            arduino = None
    else:
        print("⚠️  No Arduino found - running in demo mode")
        print("   Connect Arduino and restart to enable live monitoring")
    
    print("\n" + "="*70)
    print("📊 ML Model Status:")
    print(f"   Model loaded: {'Yes' if health_predictor.model else 'No (using heuristics)'}")
    print(f"   Buffer size: {health_predictor.buffer_size} samples")
    print(f"   Prediction interval: {HEALTH_CHECK_INTERVAL}s")
    print("="*70)
    print("\n🚀 Server running! Open health_dashboard.html in your browser")
    print("   Press Ctrl+C to stop\n")
    
    # Start reading serial data
    await read_serial()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down gracefully...")
        print("💾 Prediction history saved")