import socket
import time
import json
import math
import random
import threading
import requests

# Config
BASE_IP = "127.0.0.1"
BASE_PORT = 5005
API_URL = f"http://{BASE_IP}:8000"

DRONE_CMD_PORT = 6001
ROVER_CMD_PORT = 6002

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# State
drone_state = {
    "running": False,
    "lat": 28.545,
    "lon": 77.192,
    "heading": 0,
    "target": None
}

rover_state = {
    "running": False,
    "lat": 28.545,
    "lon": 77.192,
    "heading": 0,
    "target": None
}

# Listeners for commands
def listen_for_commands(port, vehicle_name):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", port))
    print(f"👂 {vehicle_name} listening on {port}")
    
    while True:
        try:
            data, _ = s.recvfrom(1024)
            msg = json.loads(data.decode())
            cmd = msg.get("command")
            print(f"📩 {vehicle_name} received: {cmd}")
            
            if vehicle_name == "Drone":
                if cmd == "START":
                    drone_state["running"] = True
                    # If target provided, set it
                    if "lat" in msg:
                        drone_state["target"] = {"lat": msg["lat"], "lon": msg["lon"]}
                        print(f"✈️ Drone heading to mission target: {msg['lat']}, {msg['lon']}")
                        
                elif cmd == "STOP":
                    drone_state["running"] = False
                    
            elif vehicle_name == "Rover":
                if cmd == "START":
                    rover_state["running"] = True
                elif cmd == "STOP":
                    rover_state["running"] = False
                    rover_state["target"] = None
                elif cmd == "GOTO":
                    rover_state["running"] = True
                    rover_state["target"] = {"lat": msg["lat"], "lon": msg["lon"]}
                    print(f"🚙 Rover dispatching to: {msg['lat']}, {msg['lon']}")
                
        except Exception as e:
            print(f"Error parsing command: {e}")

threading.Thread(target=listen_for_commands, args=(DRONE_CMD_PORT, "Drone"), daemon=True).start()
threading.Thread(target=listen_for_commands, args=(ROVER_CMD_PORT, "Rover"), daemon=True).start()

def upload_fake_detection(lat, lon):
    try:
        # Create a dummy image (1x1 pixel) or just simulation logs
        # For simulation, we can't easily upload a real image without a file
        # But we can trigger the endpoint if we had a file.
        # Since we don't have a real file, we will mock the request or just print
        print(f"📸 [SIMULATION] Detection at {lat}, {lon}")
        
        # We can actually send a request if we create a dummy file
        dummy_content = b'fake_image_content'
        files = {
            'file': ('sim_target.jpg', dummy_content, 'image/jpeg'),
            'lat': (None, str(lat)),
            'lon': (None, str(lon))
        }
        requests.post(f"{API_URL}/upload_image", files=files, timeout=1)
        
    except Exception as e:
        print(f"Upload sim failed: {e}")

def move_towards(current, target, speed):
    if not target: return current
    
    d_lat = target["lat"] - current["lat"]
    d_lon = target["lon"] - current["lon"]
    dist = math.sqrt(d_lat**2 + d_lon**2)
    
    if dist < 0.00005: # Reached
        return target
    
    # Move
    factor = speed / dist if dist > 0 else 0
    new_lat = current["lat"] + d_lat * factor
    new_lon = current["lon"] + d_lon * factor
    
    return {"lat": new_lat, "lon": new_lon}

def send_telemetry():
    print("🚀 Advanced Simulation Started...")
    print("👉 Use the Dashboard to send commands!")
    
    t = 0
    while True:
        t += 1
        
        # --- DRONE LOGIC ---
        if drone_state["running"]:
            if drone_state["target"]:
                # Move to target
                new_pos = move_towards(drone_state, drone_state["target"], 0.0001)
                drone_state["lat"] = new_pos["lat"]
                drone_state["lon"] = new_pos["lon"]
                
                # If reached, maybe simulate grid search (wobble)
                if new_pos == drone_state["target"]:
                    drone_state["lat"] += random.uniform(-0.0001, 0.0001)
                    drone_state["lon"] += random.uniform(-0.0001, 0.0001)
                    
                    # Random chance to find target
                    if random.random() < 0.05:
                        upload_fake_detection(drone_state["lat"], drone_state["lon"])
                        
            else:
                # Just circle if no specific target
                drone_state["lat"] += 0.0001 * math.cos(t * 0.1)
                drone_state["lon"] += 0.0001 * math.sin(t * 0.1)

        drone_data = {
            "id": "drone",
            "lat": drone_state["lat"], "lon": drone_state["lon"],
            "alt": 20 if drone_state["running"] else 0,
            "heading": (t * 10) % 360,
            "speed": 5.0 if drone_state["running"] else 0,
            "status": "Active" if drone_state["running"] else "Standby"
        }

        # --- ROVER LOGIC ---
        if rover_state["running"]:
            if rover_state["target"]:
                # Drive to specific target (Dispatch)
                new_pos = move_towards(rover_state, rover_state["target"], 0.00005)
                rover_state["lat"] = new_pos["lat"]
                rover_state["lon"] = new_pos["lon"]
                
                if new_pos == rover_state["target"]:
                    print("🚙 Rover reached dispatch location!")
                    rover_state["target"] = None # Stop moving
                    rover_state["running"] = False
            else:
                # Just drive straight if generic start
                rover_state["lat"] += 0.00002
        
        rover_data = {
            "id": "rover",
            "lat": rover_state["lat"], "lon": rover_state["lon"],
            "heading": 90,
            "speed": 2.0 if rover_state["running"] else 0,
            "status": "Active" if rover_state["running"] else "Standby"
        }
        
        sock.sendto(json.dumps(drone_data).encode(), (BASE_IP, BASE_PORT))
        sock.sendto(json.dumps(rover_data).encode(), (BASE_IP, BASE_PORT))
        
        time.sleep(0.1)

if __name__ == "__main__":
    send_telemetry()
