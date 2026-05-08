import socket
import json

# ----------- BASE SETTINGS -----------
DRONE_PORT = 5005        # listen from drone
ROVER_IP = "192.168.1.120"   # <-- CHANGE to rover IP
ROVER_PORT = 6006

# Socket to receive from drone
recv_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
recv_sock.bind(("0.0.0.0", DRONE_PORT))

# Socket to send to rover
send_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

print("📡 Base station running...")
print("Listening for drone data...")

while True:
    data, addr = recv_sock.recvfrom(1024)
    message = data.decode()

    try:
        msg = json.loads(message)

        if msg["type"] == "aruco_detected":
            print("\n🎯 ARUCO DETECTED FROM DRONE")
            print(f"Latitude : {msg['lat']}")
            print(f"Longitude: {msg['lon']}")
            print(f"Altitude : {msg['alt']}")

            # Forward to rover
            rover_msg = {
                "type": "rover_mission",
                "lat": msg["lat"],
                "lon": msg["lon"]
            }

            send_sock.sendto(
                json.dumps(rover_msg).encode(),
                (ROVER_IP, ROVER_PORT)
            )

            print("🚗 Mission sent to rover")

    except Exception as e:
        print("Error:", e)

