from dronekit import connect, VehicleMode, LocationGlobalRelative
import time
import math
import cv2
import numpy as np
import socket
import json
import threading
import requests
import base64

# ------------------ CONFIGURATION ------------------
# ⚠️ IMPORTANT: Set this to your LAPTOP's IP Address (where Dashboard is running)
BASE_IP = "192.168.1.X"   
TELEMETRY_PORT = 5005
COMMAND_PORT = 6001
API_URL = f"http://{BASE_IP}:8000"

# Default params (can be overwritten by Dashboard)
TAKEOFF_ALT = 10
grid_size = 5
grid_spacing = 3.0
target_location = None

# Global State
mission_running = False
stop_signal = False

# ------------------ CONNECTION ------------------
print("Connecting to Pixhawk via USB...")
# Use /dev/ttyACM0 for Jetson connected via USB
vehicle = connect('/dev/ttyACM0', baud=115200, wait_ready=True) 

# ------------------ UDP SOCKETS ------------------
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
cmd_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
cmd_sock.bind(("0.0.0.0", COMMAND_PORT))
cmd_sock.setblocking(False)

# ------------------ TELEMETRY LOOP ------------------
def telemetry_loop():
    while True:
        try:
            loc = vehicle.location.global_relative_frame
            data = {
                "id": "drone",
                "lat": loc.lat,
                "lon": loc.lon,
                "alt": loc.alt,
                "heading": vehicle.heading,
                "speed": vehicle.groundspeed
            }
            sock.sendto(json.dumps(data).encode(), (BASE_IP, TELEMETRY_PORT))
        except Exception as e:
            pass
        time.sleep(0.5)

t_telemetry = threading.Thread(target=telemetry_loop, daemon=True)
t_telemetry.start()

# ------------------ COMMAND LISTENER ------------------
def check_commands():
    global mission_running, stop_signal, target_location, grid_size, grid_spacing
    try:
        data, _ = cmd_sock.recvfrom(1024)
        msg = json.loads(data.decode())
        cmd = msg.get("command")
        print(f"📥 Received Command: {cmd}")
        
        if cmd == "START":
            if not mission_running:
                # Parse Parameters
                if "lat" in msg and "lon" in msg:
                    target_location = LocationGlobalRelative(msg["lat"], msg["lon"], TAKEOFF_ALT)
                    if "grid_size" in msg: grid_size = msg["grid_size"]
                    if "grid_spacing" in msg: grid_spacing = msg["grid_spacing"]
                    print(f"🎯 Target Set: {msg['lat']}, {msg['lon']} | Grid: {grid_size}x{grid_size}")
                
                mission_running = True
                print("✅ Mission Start Approved")
        
        elif cmd == "STOP":
            stop_signal = True
            mission_running = False
            print("🛑 STOP SIGNAL RECEIVED - RTL")
            vehicle.mode = VehicleMode("RTL")

    except BlockingIOError:
        pass
    except Exception as e:
        print(f"Command Error: {e}")

# ------------------ MISSION FUNCTIONS ------------------
def arm_and_takeoff(alt):
    while not vehicle.is_armable:
        print("Waiting for vehicle to initialize...")
        time.sleep(1)

    vehicle.mode = VehicleMode("GUIDED")
    vehicle.armed = True

    while not vehicle.armed:
        time.sleep(1)

    print("Taking off...")
    vehicle.simple_takeoff(alt)

    while True:
        if vehicle.location.global_relative_frame.alt >= alt * 0.95:
            print("Reached target altitude")
            break
        check_commands()
        if stop_signal: return
        time.sleep(1)

def get_location_offset_meters(original, dNorth, dEast):
    earth_radius = 6378137.0
    dLat = dNorth / earth_radius
    dLon = dEast / (earth_radius * math.cos(math.pi * original.lat / 180))
    newlat = original.lat + (dLat * 180 / math.pi)
    newlon = original.lon + (dLon * 180 / math.pi)
    return LocationGlobalRelative(newlat, newlon, original.alt)

def generate_grid(center, size, spacing):
    grid = []
    half = size // 2
    for i in range(-half, half + 1):
        for j in range(-half, half + 1):
            north = i * spacing
            east = j * spacing
            grid.append(get_location_offset_meters(center, north, east))
    return grid

# ------------------ ARUCO & IMAGE UPLOAD ------------------
aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
aruco_params = cv2.aruco.DetectorParameters()
cap = cv2.VideoCapture(0)

def upload_image(frame, lat, lon):
    try:
        _, img_encoded = cv2.imencode('.jpg', frame)
        # Send lat/lon as metadata with image
        files = {
            'file': ('target.jpg', img_encoded.tobytes(), 'image/jpeg'),
            'lat': (None, str(lat)),
            'lon': (None, str(lon))
        }
        requests.post(f"{API_URL}/upload_image", files=files, timeout=2)
        print("📸 Image uploaded to Dashboard")
    except Exception as e:
        print(f"Upload failed: {e}")

def detect_aruco():
    ret, frame = cap.read()
    if not ret: return False

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    corners, ids, _ = cv2.aruco.detectMarkers(gray, aruco_dict, parameters=aruco_params)

    if ids is not None:
        print("🎯 ArUco Detected:", ids.flatten())
        
        # Draw marker
        cv2.aruco.drawDetectedMarkers(frame, corners, ids)
        
        # Upload with current location
        loc = vehicle.location.global_relative_frame
        upload_image(frame, loc.lat, loc.lon)
        return True

    return False

# ------------------ MAIN LOGIC ------------------
try:
    print("⏳ Waiting for START command from Dashboard...")
    while not mission_running:
        check_commands()
        time.sleep(1)
    
    if not stop_signal:
        arm_and_takeoff(TAKEOFF_ALT)

        # Use target from dashboard if available
        if target_location:
            print(f"Going to target location: {target_location.lat}, {target_location.lon}")
            vehicle.simple_goto(target_location)
            # Wait to reach (simplified)
            time.sleep(15) 
        
        if not stop_signal:
            current_loc = vehicle.location.global_relative_frame
            # Generate grid around current location (or target if specified)
            center = target_location if target_location else current_loc
            
            print(f"Generating {grid_size}x{grid_size} grid...")
            grid_points = generate_grid(center, grid_size, grid_spacing)
            
            for point in grid_points:
                if stop_signal: break
                
                vehicle.simple_goto(point)
                
                # Check for commands while moving
                start_move = time.time()
                while time.time() - start_move < 5: 
                    check_commands()
                    if stop_signal: break
                    time.sleep(0.5)
                
                # Scan
                if detect_aruco():
                     print("✅ Target Found & Uploaded")
                     # Continue searching or specific logic here?
                     # For now continue grid
                
                time.sleep(1)

    print("Mission End. RTL.")
    vehicle.mode = VehicleMode("RTL")

except KeyboardInterrupt:
    print("Mission Aborted")
finally:
    cap.release()
    vehicle.close()
