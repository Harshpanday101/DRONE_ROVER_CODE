# Drone-Rover Dashboard

A cooperative platform dashboard for autonomous border surveillance and threat response.

## 🛠 Prerequisites

-   **Python 3.8+**
-   **Node.js 18+** (We installed v20)
-   **Google Chrome** or modern browser

## 🚀 Quick Start Guide

You need to run the **Backend** and **Frontend** simultaneously.

### 1. Start the Backend
Open a terminal and run:

```bash
cd dashboard/backend
# Install dependencies (only needed once)
pip install -r requirements.txt

# Start Server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Start the Frontend
Open a **new** terminal and run:

```bash
cd dashboard/frontend
# Install dependencies (only needed once)
npm install

# Start App
npm run dev
```
Click the link shown (usually `http://localhost:5173`) to open the dashboard.

### 3. Connect Vehicles

#### Option A: Simulation (Testing)
To see data moving without real hardware, open a **third** terminal:
```bash
python mock_vehicles.py
```

#### Option B: Real Hardware
1.  Open `drone_code.py` and `rover.py`.
2.  Find the `BASE_IP` variable.
3.  Change it to your laptop's local IP address (e.g., `192.168.1.100`).
4.  Run the scripts on your Jetson/Pi.

## 📡 System Components

-   **Frontend**: React, TailwindCSS, Leaflet Map.
-   **Backend**: FastAPI, WebSockets (for real-time data), UDP Listener (for vehicle telemetry).
-   **Communication**: Vehicles send UDP packets -> Backend broadcasts via WebSocket -> Frontend updates UI.
