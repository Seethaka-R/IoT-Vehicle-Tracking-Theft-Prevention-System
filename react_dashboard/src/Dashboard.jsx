import { useEffect, useMemo, useState } from "react";
import { Circle, MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from "react-leaflet";
import L from "leaflet";
import mqtt from "mqtt";
import { AlertTriangle, Car, MapPin, Radio, ShieldCheck } from "lucide-react";

const MQTT_URL = import.meta.env.VITE_MQTT_URL || "wss://broker.hivemq.com:8884/mqtt";
const MQTT_TOPIC = import.meta.env.VITE_MQTT_TOPIC || "iot/vehicle-tracking/demo/telemetry";

const defaultTelemetry = {
  deviceId: "waiting-for-telemetry",
  source: "mqtt",
  latitude: 12.9715987,
  longitude: 77.5945627,
  speedKmph: 0,
  armed: true,
  vehicleStatus: "WAITING",
  geofenceAlert: false,
  theftAlert: false,
  gpsFix: false,
  distanceFromCenterM: 0,
  geofenceCenter: { lat: 12.9715987, lon: 77.5945627 },
  geofenceRadiusM: 120,
  timestamp: new Date().toISOString(),
};

const vehicleIcon = new L.DivIcon({
  className: "vehicle-marker",
  html: "<div class='vehicle-marker__pin'>CAR</div>",
  iconSize: [48, 48],
  iconAnchor: [24, 24],
});

function RecenterMap({ telemetry }) {
  const map = useMap();

  useEffect(() => {
    if (!telemetry?.latitude || !telemetry?.longitude) return;
    map.flyTo([telemetry.latitude, telemetry.longitude], Math.max(map.getZoom(), 16), {
      duration: 0.8,
    });
  }, [map, telemetry?.latitude, telemetry?.longitude]);

  return null;
}

function StatusCard({ icon: Icon, title, value, tone, detail }) {
  return (
    <section className={`status-card status-card--${tone}`}>
      <div className="status-card__icon">
        <Icon size={20} strokeWidth={2.2} />
      </div>
      <div>
        <p>{title}</p>
        <strong>{value}</strong>
        <span>{detail}</span>
      </div>
    </section>
  );
}

function normalizeTelemetry(raw) {
  return {
    ...defaultTelemetry,
    ...raw,
    latitude: Number(raw.latitude),
    longitude: Number(raw.longitude),
    speedKmph: Number(raw.speedKmph || 0),
    geofenceRadiusM: Number(raw.geofenceRadiusM || defaultTelemetry.geofenceRadiusM),
    distanceFromCenterM: Number(raw.distanceFromCenterM || 0),
    geofenceCenter: raw.geofenceCenter || defaultTelemetry.geofenceCenter,
  };
}

export default function Dashboard() {
  const [telemetry, setTelemetry] = useState(defaultTelemetry);
  const [path, setPath] = useState([[defaultTelemetry.latitude, defaultTelemetry.longitude]]);
  const [connectionStatus, setConnectionStatus] = useState("CONNECTING");
  const [lastMessageAt, setLastMessageAt] = useState(null);

  useEffect(() => {
    const client = mqtt.connect(MQTT_URL, {
      clientId: `react_vehicle_dashboard_${Math.random().toString(16).slice(2)}`,
      clean: true,
      reconnectPeriod: 2000,
      connectTimeout: 8000,
    });

    client.on("connect", () => {
      setConnectionStatus("CONNECTED");
      client.subscribe(MQTT_TOPIC);
    });

    client.on("reconnect", () => setConnectionStatus("RECONNECTING"));
    client.on("close", () => setConnectionStatus("DISCONNECTED"));
    client.on("error", () => setConnectionStatus("ERROR"));

    client.on("message", (_topic, payload) => {
      try {
        const parsed = JSON.parse(payload.toString());
        const nextTelemetry = normalizeTelemetry(parsed);
        setTelemetry(nextTelemetry);
        setLastMessageAt(new Date());
        setPath((currentPath) => [
          ...currentPath.slice(-99),
          [nextTelemetry.latitude, nextTelemetry.longitude],
        ]);
      } catch (error) {
        console.error("Invalid MQTT payload", error);
      }
    });

    return () => client.end(true);
  }, []);

  const mapCenter = useMemo(
    () => [telemetry.latitude, telemetry.longitude],
    [telemetry.latitude, telemetry.longitude]
  );

  const geofenceCenter = useMemo(
    () => [telemetry.geofenceCenter.lat, telemetry.geofenceCenter.lon],
    [telemetry.geofenceCenter.lat, telemetry.geofenceCenter.lon]
  );

  const alertTone = telemetry.theftAlert ? "danger" : telemetry.geofenceAlert ? "warning" : "safe";

  return (
    <main className="dashboard">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand__mark">
            <Car size={24} />
          </div>
          <div>
            <h1>Vehicle Tracker</h1>
            <p>ESP32 + GPS + MQTT</p>
          </div>
        </div>

        <div className="status-grid">
          <StatusCard
            icon={Car}
            title="Vehicle Status"
            value={telemetry.vehicleStatus}
            tone={alertTone}
            detail={`${telemetry.speedKmph.toFixed(2)} km/h`}
          />
          <StatusCard
            icon={MapPin}
            title="Geofence Alert"
            value={telemetry.geofenceAlert ? "BREACHED" : "INSIDE"}
            tone={telemetry.geofenceAlert ? "warning" : "safe"}
            detail={`${telemetry.distanceFromCenterM.toFixed(2)} m from center`}
          />
          <StatusCard
            icon={AlertTriangle}
            title="Theft Alert"
            value={telemetry.theftAlert ? "ACTIVE" : "CLEAR"}
            tone={telemetry.theftAlert ? "danger" : "safe"}
            detail={telemetry.armed ? "Vehicle armed" : "Vehicle disarmed"}
          />
          <StatusCard
            icon={Radio}
            title="MQTT Link"
            value={connectionStatus}
            tone={connectionStatus === "CONNECTED" ? "safe" : "warning"}
            detail={lastMessageAt ? lastMessageAt.toLocaleTimeString() : MQTT_TOPIC}
          />
        </div>

        <section className="telemetry-panel">
          <div className="telemetry-panel__header">
            <ShieldCheck size={18} />
            <h2>Live Telemetry</h2>
          </div>
          <dl>
            <div>
              <dt>Device</dt>
              <dd>{telemetry.deviceId}</dd>
            </div>
            <div>
              <dt>Source</dt>
              <dd>{telemetry.source}</dd>
            </div>
            <div>
              <dt>Latitude</dt>
              <dd>{telemetry.latitude.toFixed(7)}</dd>
            </div>
            <div>
              <dt>Longitude</dt>
              <dd>{telemetry.longitude.toFixed(7)}</dd>
            </div>
            <div>
              <dt>Geofence Radius</dt>
              <dd>{telemetry.geofenceRadiusM} m</dd>
            </div>
            <div>
              <dt>GPS Fix</dt>
              <dd>{telemetry.gpsFix ? "VALID" : "WAITING"}</dd>
            </div>
          </dl>
        </section>
      </aside>

      <section className="map-shell">
        <MapContainer center={mapCenter} zoom={16} scrollWheelZoom className="map">
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <Circle
            center={geofenceCenter}
            radius={telemetry.geofenceRadiusM}
            pathOptions={{
              color: telemetry.geofenceAlert ? "#f59e0b" : "#0f766e",
              fillColor: telemetry.geofenceAlert ? "#fbbf24" : "#14b8a6",
              fillOpacity: 0.14,
            }}
          />
          <Polyline positions={path} pathOptions={{ color: "#2563eb", weight: 4, opacity: 0.8 }} />
          <Marker position={mapCenter} icon={vehicleIcon}>
            <Popup>
              <strong>{telemetry.vehicleStatus}</strong>
              <br />
              {telemetry.latitude.toFixed(7)}, {telemetry.longitude.toFixed(7)}
            </Popup>
          </Marker>
          <RecenterMap telemetry={telemetry} />
        </MapContainer>
      </section>
    </main>
  );
}
