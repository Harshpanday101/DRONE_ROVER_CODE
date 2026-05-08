import { useState, useEffect, useRef } from 'react'
import { MapContainer, TileLayer, Marker, Popup, useMap, useMapEvents } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import L from 'leaflet'
import { Plane, Car, Activity, Target, MapPin, Crosshair, Play, Square } from 'lucide-react'
import axios from 'axios'

// Fix Leaflet marker icons
import icon from 'leaflet/dist/images/marker-icon.png';
import iconShadow from 'leaflet/dist/images/marker-shadow.png';

let DefaultIcon = L.icon({
  iconUrl: icon,
  shadowUrl: iconShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41]
});

L.Marker.prototype.options.icon = DefaultIcon;

// Backend Config
const WS_URL = "ws://localhost:8000/ws";
const API_URL = "http://localhost:8000";

function App() {
  const [telemetry, setTelemetry] = useState({
    drone: { lat: 28.545, lon: 77.192, alt: 0, heading: 0, speed: 0, status: 'Disconnected' },
    rover: { lat: 28.545, lon: 77.192, heading: 0, speed: 0, status: 'Disconnected' },
    detections: []
  });

  const [missionParams, setMissionParams] = useState({
    lat: 28.545,
    lon: 77.192,
    grid_size: 5
  });

  const ws = useRef(null);

  useEffect(() => {
    ws.current = new WebSocket(WS_URL);
    ws.current.onopen = () => console.log("WS Connected");
    ws.current.onmessage = (event) => {
      const data = JSON.parse(event.data);
      setTelemetry(prev => ({ ...prev, ...data }));
    };
    return () => { if (ws.current) ws.current.close(); };
  }, []);

  const startDroneMission = async () => {
    try {
      await axios.post(`${API_URL}/command/drone/start`, missionParams);
      console.log("Drone Mission Started", missionParams);
    } catch (error) {
      console.error("Failed to start drone:", error);
    }
  };

  const stopDrone = async () => axios.post(`${API_URL}/command/drone/stop`);
  const stopRover = async () => axios.post(`${API_URL}/command/rover/stop`);

  const dispatchRover = async (lat, lon) => {
    // eslint-disable-next-line no-restricted-globals
    if (!confirm(`Dispatch Rover to ${lat.toFixed(6)}, ${lon.toFixed(6)}?`)) return;
    try {
      await axios.post(`${API_URL}/command/rover/goto`, { lat, lon });
      console.log("Rover dispatched to", lat, lon);
    } catch (error) {
      console.error("Failed to dispatch rover:", error);
    }
  };

  return (
    <div className="h-screen flex flex-col bg-gray-900 text-white font-sans overflow-hidden">
      {/* HEADER */}
      <header className="bg-gray-800 p-3 shadow-md flex justify-between items-center z-10 border-b border-gray-700">
        <div className="flex items-center gap-2">
          <Activity className="text-blue-500" />
          <h1 className="text-lg font-bold tracking-wider">DRONE-ROVER COMMAND</h1>
        </div>
        <div className="flex gap-4 text-xs">
          <StatusBadge label="DRONE" status={telemetry.drone.status} />
          <StatusBadge label="ROVER" status={telemetry.rover.status} />
        </div>
      </header>

      <div className="flex-1 flex overflow-hidden">

        {/* LEFT SIDEBAR: MISSION CONTROL */}
        <div className="w-80 bg-gray-800 border-r border-gray-700 flex flex-col p-4 gap-6 overflow-y-auto">

          {/* INPUT CONFIG */}
          <div className="bg-gray-900 p-4 rounded-lg border border-gray-700">
            <h3 className="text-blue-400 font-bold mb-3 flex items-center gap-2">
              <Crosshair size={16} /> MISSION TARGET
            </h3>
            <div className="space-y-3">
              <div>
                <label className="text-xs text-gray-500 block mb-1">LATITUDE</label>
                <input
                  type="number" step="0.000001"
                  value={missionParams.lat}
                  onChange={(e) => setMissionParams({ ...missionParams, lat: parseFloat(e.target.value) })}
                  className="w-full bg-gray-800 border border-gray-600 rounded px-2 py-1 text-sm focus:border-blue-500 outline-none"
                />
              </div>
              <div>
                <label className="text-xs text-gray-500 block mb-1">LONGITUDE</label>
                <input
                  type="number" step="0.000001"
                  value={missionParams.lon}
                  onChange={(e) => setMissionParams({ ...missionParams, lon: parseFloat(e.target.value) })}
                  className="w-full bg-gray-800 border border-gray-600 rounded px-2 py-1 text-sm focus:border-blue-500 outline-none"
                />
              </div>
              <div>
                <label className="text-xs text-gray-500 block mb-1">GRID SIZE (Meters)</label>
                <input
                  type="number"
                  value={missionParams.grid_size}
                  onChange={(e) => setMissionParams({ ...missionParams, grid_size: parseInt(e.target.value) })}
                  className="w-full bg-gray-800 border border-gray-600 rounded px-2 py-1 text-sm focus:border-blue-500 outline-none"
                />
              </div>

              <button onClick={startDroneMission} className="w-full bg-blue-600 hover:bg-blue-500 text-white font-bold py-2 rounded flex items-center justify-center gap-2 mt-2">
                <Play size={16} /> LAUNCH DRONE
              </button>
              <button onClick={stopDrone} className="w-full bg-red-900/50 hover:bg-red-900 text-red-200 text-xs py-1 rounded border border-red-800">
                ABORT DRONE
              </button>
            </div>
          </div>

          {/* ROVER MANUAL CONTROL */}
          <div className="bg-gray-900 p-4 rounded-lg border border-gray-700">
            <h3 className="text-green-400 font-bold mb-3 flex items-center gap-2">
              <Car size={16} /> ROVER CONTROL
            </h3>
            <button onClick={stopRover} className="w-full bg-red-600 hover:bg-red-500 text-white font-bold py-2 rounded mb-2">
              EMERGENCY STOP
            </button>
            <p className="text-xs text-gray-500 text-center">
              Select a target from the list to dispatch rover.
            </p>
          </div>

        </div>

        {/* MIDDLE: MAP */}
        <div className="flex-1 relative">
          <MapContainer center={[28.545, 77.192]} zoom={18} className="h-full w-full bg-gray-900">
            <TileLayer
              attribution='&copy; OpenStreetMap'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            <VehicleMarker position={[telemetry.drone.lat, telemetry.drone.lon]} type="drone" heading={telemetry.drone.heading} />
            <VehicleMarker position={[telemetry.rover.lat, telemetry.rover.lon]} type="rover" heading={telemetry.rover.heading} />
            <ClickMarker setParams={setMissionParams} />

            {/* Render Detection Markers */}
            {telemetry.detections && telemetry.detections.map((d) => (
              <Marker key={d.id} position={[d.lat, d.lon]}>
                <Popup>
                  <div className="text-black">
                    <b>Target #{d.id}</b><br />
                    <img src={d.image} className="w-32 h-24 object-cover mt-2 mb-2 rounded" />
                    <button onClick={() => dispatchRover(d.lat, d.lon)} className="bg-green-600 text-white text-xs px-2 py-1 rounded w-full">
                      DISPATCH ROVER HERE
                    </button>
                  </div>
                </Popup>
              </Marker>
            ))}
          </MapContainer>

          {/* OVERLAY TELEMETRY */}
          <div className="absolute top-4 right-4 bg-black/80 backdrop-blur p-3 rounded border border-gray-600 z-[400] text-xs">
            <div className="mb-2 text-blue-300 font-bold">DRONE</div>
            <div>Alt: {telemetry.drone.alt.toFixed(1)}m</div>
            <div>Spd: {telemetry.drone.speed.toFixed(1)}m/s</div>
            <div className="mt-2 text-green-300 font-bold">ROVER</div>
            <div>Spd: {telemetry.rover.speed.toFixed(1)}m/s</div>
          </div>
        </div>

        {/* RIGHT SIDEBAR: DETECTIONS */}
        <div className="w-80 bg-gray-800 border-l border-gray-700 flex flex-col">
          <div className="p-3 border-b border-gray-700 font-bold flex items-center gap-2">
            <Target size={16} className="text-red-400" /> DETECTED TARGETS
            <span className="bg-gray-700 text-xs px-2 rounded-full">{telemetry.detections?.length || 0}</span>
          </div>

          <div className="flex-1 overflow-y-auto p-3 space-y-3">
            {telemetry.detections && telemetry.detections.length === 0 && (
              <div className="text-gray-500 text-center text-sm mt-10">No detections yet...</div>
            )}
            {telemetry.detections && [...telemetry.detections].reverse().map((d) => (
              <div key={d.id} className="bg-gray-900 rounded border border-gray-700 overflow-hidden hover:border-gray-500 transition-colors">
                <img src={d.image} className="w-full h-40 object-cover" />
                <div className="p-3">
                  <div className="flex justify-between items-start mb-2">
                    <span className="font-bold text-red-400">Target #{d.id}</span>
                    <span className="text-xs text-gray-500">
                      {new Date(d.timestamp * 1000).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="text-xs text-gray-400 font-mono mb-3">
                    {d.lat.toFixed(6)}, {d.lon.toFixed(6)}
                  </div>
                  <button
                    onClick={() => dispatchRover(d.lat, d.lon)}
                    className="w-full bg-green-700 hover:bg-green-600 text-white text-xs font-bold py-2 rounded flex items-center justify-center gap-2"
                  >
                    <Car size={14} /> SEND ROVER
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

      </div>
    </div>
  )
}

// SUB-COMPONENTS

const StatusBadge = ({ label, status }) => (
  <div className={`flex items-center gap-2 px-2 py-0.5 rounded text-[10px] font-bold border ${status === 'Connected' ? 'bg-green-900/30 border-green-800 text-green-400' : 'bg-red-900/30 border-red-800 text-red-400'}`}>
    <div className={`w-1.5 h-1.5 rounded-full ${status === 'Connected' ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`}></div>
    {label}
  </div>
)

const VehicleMarker = ({ position, type, heading }) => {
  return (
    <Marker position={position}>
      <Popup>
        <div className="text-black font-bold uppercase text-xs">{type}</div>
      </Popup>
    </Marker>
  )
}

// Map Click Handler to set coordinates
const ClickMarker = ({ setParams }) => {
  const map = useMapEvents({
    click(e) {
      setParams(prev => ({ ...prev, lat: e.latlng.lat, lon: e.latlng.lng }));
    },
  })
  return null
}

export default App
