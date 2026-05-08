from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Body
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List, Optional
import json
import asyncio
import socket
import logging
import time
from pydantic import BaseModel

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Backend")

app = FastAPI()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------- CONFIGURATION ----------------
DRONE_IP = "127.0.0.1"
ROVER_IP = "127.0.0.1"
DRONE_PORT_OUT = 6001
ROVER_PORT_OUT = 6002
LISTEN_PORT = 5005

send_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# ---------------- DATA MODELS ----------------
class MissionParams(BaseModel):
    lat: float
    lon: float
    grid_size: int = 5
    grid_spacing: float = 3.0

class RoverTarget(BaseModel):
    lat: float
    lon: float

# ---------------- STATE MANAGEMENT ----------------
class TelemetryStore:
    def __init__(self):
        self.data = {
            "drone": {"lat": 28.545, "lon": 77.192, "alt": 0, "heading": 0, "speed": 0, "status": "Disconnected"},
            "rover": {"lat": 28.545, "lon": 77.192, "heading": 0, "speed": 0, "status": "Disconnected"},
            "detections": []  # List of {id, lat, lon, image, timestamp}
        }

    def update(self, vehicle_type: str, new_data: dict):
        if vehicle_type in self.data:
            self.data[vehicle_type].update(new_data)
            self.data[vehicle_type]["status"] = "Connected"

    def add_detection(self, lat, lon, image_data):
        detection = {
            "id": len(self.data["detections"]) + 1,
            "lat": lat,
            "lon": lon,
            "image": image_data,
            "timestamp": time.time()
        }
        self.data["detections"].append(detection)
        return detection

store = TelemetryStore()

# ---------------- WEBSOCKET MANAGER ----------------
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass

manager = ConnectionManager()

# ---------------- UDP LISTENER ----------------
async def udp_listener():
    """Listens for UDP packets from Drone and Rover."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", LISTEN_PORT))
    sock.setblocking(False)
    
    loop = asyncio.get_running_loop()
    logger.info(f"📡 UDP Listener started on port {LISTEN_PORT}")

    while True:
        try:
            data, addr = await loop.sock_recvfrom(sock, 1024)
            message = json.loads(data.decode())
            
            sender = message.get("id", "unknown")
            if sender == "drone":
                global DRONE_IP
                DRONE_IP = addr[0]
                store.update("drone", message)
            elif sender == "rover":
                global ROVER_IP
                ROVER_IP = addr[0]
                store.update("rover", message)
                
            await manager.broadcast(store.data)
            
        except Exception as e:
            logger.error(f"UDP Error: {e}")
            await asyncio.sleep(0.1)

# ---------------- API ENDPOINTS ----------------
@app.on_event("startup")
async def startup_event():
    asyncio.create_task(udp_listener())

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        await websocket.send_json(store.data)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.post("/command/drone/start")
async def start_drone(params: MissionParams):
    """Start Drone Mission with Parameters"""
    cmd = {
        "command": "START",
        "lat": params.lat,
        "lon": params.lon,
        "grid_size": params.grid_size,
        "grid_spacing": params.grid_spacing
    }
    send_sock.sendto(json.dumps(cmd).encode(), (DRONE_IP, DRONE_PORT_OUT))
    logger.info(f"Sent START to Drone: {cmd}")
    return {"status": "sent", "command": cmd}

@app.post("/command/drone/stop")
async def stop_drone():
    cmd = {"command": "STOP"}
    send_sock.sendto(json.dumps(cmd).encode(), (DRONE_IP, DRONE_PORT_OUT))
    logger.info("Sent STOP to Drone")
    return {"status": "sent", "command": "STOP"}

@app.post("/command/rover/goto")
async def rover_goto(target: RoverTarget):
    """Send Rover to specific coordinates"""
    cmd = {
        "command": "GOTO",
        "lat": target.lat,
        "lon": target.lon
    }
    send_sock.sendto(json.dumps(cmd).encode(), (ROVER_IP, ROVER_PORT_OUT))
    logger.info(f"Sent GOTO to Rover: {target}")
    return {"status": "sent", "command": cmd}

@app.post("/command/rover/stop")
async def stop_rover():
    cmd = {"command": "STOP"}
    send_sock.sendto(json.dumps(cmd).encode(), (ROVER_IP, ROVER_PORT_OUT))
    logger.info("Sent STOP to Rover")
    return {"status": "sent", "command": "STOP"}

@app.post("/upload_image")
async def upload_image(
    lat: float = Body(...),
    lon: float = Body(...),
    file: UploadFile = File(...)
):
    """Receives image from Drone when target is detected."""
    import base64
    contents = await file.read()
    encoded_image = base64.b64encode(contents).decode("utf-8")
    img_str = f"data:image/jpeg;base64,{encoded_image}"
    
    # Add to detection history
    detection = store.add_detection(lat, lon, img_str)
    
    await manager.broadcast(store.data)
    return {"status": "Image received", "detection": detection}
