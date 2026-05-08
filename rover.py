from dronekit import connect, VehicleMode, LocationGlobalRelative
import socket
import json
import time
import threading

# ------------------ CONFIGURATION ------------------
# ⚠️ IMPORTANT: Set this to your LAPTOP's IP Address
BASE_IP = "192.168.1.X"       
TELEMETRY_PORT = 5005
COMMAND_PORT = 6002

# Global State
mission_running = False
stop_signal = False
target_coords = None

print("Connecting to Rover Pixhawk via USB...")
# Use /dev/ttyACM0 for Jetson connected via USB
vehicle = connect('/dev/ttyACM0', baud=115200, wait_ready=True)

# ------------------ NETWORKING ------------------
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
cmd_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
cmd_sock.bind(("0.0.0.0", COMMAND_PORT))
cmd_sock.setblocking(False)

# ------------------ TELEMETRY LOOP ------------------
def telemetry_loop():
    while True:
        try:
            loc = vehicle.location.global_frame
            data = {
                "id": "rover",
                "lat": loc.lat,
                "lon": loc.lon,
                "heading": vehicle.heading,
                "speed": vehicle.groundspeed
            }
            sock.sendto(json.dumps(data).encode(), (BASE_IP, TELEMETRY_PORT))
        except Exception:
            pass
        time.sleep(0.5)

t_telemetry = threading.Thread(target=telemetry_loop, daemon=True)
t_telemetry.start()

# ------------------ COMMAND LISTENER ------------------
def check_commands():
    global mission_running, stop_signal, target_coords
    try:
        data, _ = cmd_sock.recvfrom(1024)
        msg = json.loads(data.decode())
        cmd = msg.get("command")
        
        if cmd == "START":
             if not mission_running:
                 mission_running = True
                 print("✅ Rover Mission Started")
        
        elif cmd == "STOP":
            stop_signal = True
            mission_running = False
            print("🛑 STOP SIGNAL")
            vehicle.mode = VehicleMode("HOLD")

        elif cmd == "GOTO":
            # Direct dispatch command
            if "lat" in msg and "lon" in msg:
                target_coords = (msg["lat"], msg["lon"])
                mission_running = True # Auto start on dispatch
                print(f"📍 Dispatch Received: {target_coords}")

    except BlockingIOError:
        pass
    except Exception as e:
        print(f"Command Error: {e}")

# ------------------ MAIN LOOP ------------------
def arm_rover():
    while not vehicle.is_armable:
        time.sleep(1)
    vehicle.mode = VehicleMode("GUIDED")
    vehicle.armed = True
    while not vehicle.armed:
        time.sleep(1)
    print("Rover Armed")

try:
    print("⏳ Rover waiting for COMMAND...")
    while not mission_running:
        check_commands()
        time.sleep(1)

    if not stop_signal:
        arm_rover()
        
        # Drive logic
        while True:
            check_commands()
            if stop_signal: break
            
            # If we have a target, drive to it
            if target_coords:
                target = LocationGlobalRelative(target_coords[0], target_coords[1], 0)
                print(f"Driving to {target_coords}...")
                vehicle.simple_goto(target)
                
                # Wait until reached or new command
                while True:
                    check_commands()
                    if stop_signal: break
                    
                    # Check distance
                    current = vehicle.location.global_frame
                    dist = ((current.lat - target.lat)**2 + (current.lon - target.lon)**2)**0.5
                    if dist < 0.00001: # Approx 1 meter
                        print("✅ Reached Target")
                        target_coords = None # Clear target
                        vehicle.mode = VehicleMode("HOLD")
                        break
                    
                    # If target changed mid-drive?
                    # Simplified: just loop keeps checking logic
                    
                    time.sleep(1)
            else:
                 # IDLE wait for command
                 time.sleep(1)

except KeyboardInterrupt:
    pass
finally:
    vehicle.close()
