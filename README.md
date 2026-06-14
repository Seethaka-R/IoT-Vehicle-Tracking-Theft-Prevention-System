# IoT Vehicle Tracking & Theft Prevention System

Industry-oriented proof-of-work project using ESP32, Neo-6M GPS, MQTT, Python simulation, and a React map dashboard.

## 1. Project Architecture & Circuit Wiring

### Data Flow

```text
Neo-6M GPS
   |
   | NMEA sentences over UART
   v
ESP32 firmware
   |
   | Parses GPS + evaluates geofence + detects theft + controls buzzer/LED
   v
MQTT broker/cloud
   |
   | JSON telemetry topic: iot/vehicle-tracking/demo/telemetry
   v
React dashboard
   |
   | Live Leaflet map + geofence circle + route trail + alert cards
   v
Placement-ready demo evidence
```

Python simulation follows the same MQTT payload contract:

```text
Virtual GPS route -> Python theft/geofence logic -> MQTT broker -> React dashboard -> CSV logs
```

### Pin-to-Pin Wiring

| Component | Component Pin | ESP32 Pin | Notes |
|---|---:|---:|---|
| Neo-6M GPS | VCC | 3V3 or 5V | Use module-supported voltage. Many Neo-6M breakout boards accept 5V input. |
| Neo-6M GPS | GND | GND | Common ground is required. |
| Neo-6M GPS | TX | GPIO16 / RX2 | GPS transmits NMEA sentences to ESP32 RX2. |
| Neo-6M GPS | RX | GPIO17 / TX2 | ESP32 TX2 to GPS RX. Optional for read-only GPS use. |
| Active Buzzer | + | GPIO25 | Use an active buzzer. For high-current buzzers, drive through a transistor. |
| Active Buzzer | - | GND | Common ground. |
| LED | Anode + | GPIO26 through 220 ohm resistor | Theft/geofence indicator. |
| LED | Cathode - | GND | Common ground. |

## 2. GitHub Folder Structure

```text
IoT-Vehicle-Tracking-Theft-Prevention-System/
├── arduino_code/
│   └── vehicle_tracker_esp32/
│       └── vehicle_tracker_esp32.ino
├── python_simulation/
│   ├── main.py
│   └── requirements.txt
├── react_dashboard/
│   ├── index.html
│   ├── package-lock.json
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── Dashboard.jsx
│       ├── main.jsx
│       └── styles.css
├── data_logs/
│   └── .gitkeep
├── assets/
├── .gitignore
└── README.md
```

## 3. Hardware Implementation

Firmware file:

```text
arduino_code/vehicle_tracker_esp32/vehicle_tracker_esp32.ino
```

Implemented features:

| Feature | Implementation |
|---|---|
| GPS parsing | Reads Neo-6M NMEA sentences on ESP32 UART2 using TinyGPSPlus. |
| Geofence | Hardcoded center latitude/longitude and radius in meters. |
| Theft logic | Triggers when armed vehicle moves beyond threshold, crosses geofence, or exceeds armed speed threshold. |
| Local alarm | GPIO25 buzzer and GPIO26 LED activate on theft/geofence alert. |
| MQTT telemetry | Publishes JSON payload to `iot/vehicle-tracking/demo/telemetry`. |
| MQTT commands | Subscribes to `iot/vehicle-tracking/demo/commands` with `ARM`, `DISARM`, and `RESET`. |

Required Arduino IDE libraries:

```text
TinyGPSPlus by Mikal Hart
PubSubClient by Nick O'Leary
```

Update these constants before flashing:

```cpp
const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* MQTT_HOST = "broker.hivemq.com";
const double GEOFENCE_CENTER_LAT = 12.9715987;
const double GEOFENCE_CENTER_LON = 77.5945627;
```

## 4. Virtual Simulation

Simulation files:

```text
python_simulation/main.py
python_simulation/requirements.txt
```

The simulator:

| Capability | Details |
|---|---|
| Virtual GPS route | Generates parked, normal movement, re-parked, suspicious movement, geofence breach, and theft continuation stages. |
| Theft logic | Uses the same geofence, movement, speed, and armed-state concepts as the ESP32 firmware. |
| MQTT publish | Publishes browser-compatible dashboard payloads to the same telemetry topic. |
| Console alerts | Prints geofence and theft alerts as the route crosses thresholds. |
| CSV logging | Writes telemetry to `data_logs/vehicle_telemetry.csv`. |

Run it:

```bash
cd IoT-Vehicle-Tracking-Theft-Prevention-System/python_simulation
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Optional environment variables:

```bash
set MQTT_HOST=broker.hivemq.com
set MQTT_PORT=1883
set MQTT_TOPIC=iot/vehicle-tracking/demo/telemetry
set GEOFENCE_RADIUS_METERS=120
set PUBLISH_INTERVAL_SECONDS=2
python main.py
```

## 5. Cloud Dashboard

Dashboard files:

```text
react_dashboard/src/Dashboard.jsx
react_dashboard/src/styles.css
```

Implemented UI:

| UI Area | Details |
|---|---|
| Live map | Leaflet/OpenStreetMap map centered on current vehicle coordinates. |
| Vehicle marker | Updates from MQTT telemetry. |
| Route trail | Maintains the latest vehicle path points. |
| Geofence circle | Draws configured center and radius from MQTT payload. |
| Vehicle Status card | Shows `PARKED_ARMED`, `MOVING`, `GEOFENCE_BREACH`, `THEFT_ALERT`, etc. |
| Geofence Alert card | Shows `INSIDE` or `BREACHED`. |
| Theft Alert card | Shows `CLEAR` or `ACTIVE`. |
| MQTT Link card | Shows connection status and last message time. |

Run it:

```bash
cd IoT-Vehicle-Tracking-Theft-Prevention-System/react_dashboard
npm install
npm run dev
```

Open:

```text
http://localhost:5173
```

Optional dashboard MQTT configuration:

```bash
set VITE_MQTT_URL=wss://broker.hivemq.com:8884/mqtt
set VITE_MQTT_TOPIC=iot/vehicle-tracking/demo/telemetry
npm run dev
```

Public brokers are useful for demos, but production deployments should use authenticated MQTT over TLS with per-device credentials.

## MQTT Payload Contract

Both ESP32 firmware and Python simulation publish JSON like this:

```json
{
  "deviceId": "python_vehicle_sim_001",
  "source": "python_simulation",
  "latitude": 12.9715987,
  "longitude": 77.5945627,
  "speedKmph": 0.0,
  "altitudeM": 920.0,
  "satellites": 9,
  "armed": true,
  "geofenceCenter": {
    "lat": 12.9715987,
    "lon": 77.5945627
  },
  "geofenceRadiusM": 120,
  "distanceFromCenterM": 0.0,
  "vehicleStatus": "PARKED_ARMED",
  "geofenceAlert": false,
  "theftAlert": false,
  "gpsFix": true,
  "timestamp": "2026-06-14T12:00:00Z"
}
```

## Local Setup and Execution

### Hardware Mode

1. Wire the ESP32, Neo-6M GPS, buzzer, and LED using the table above.
2. Install ESP32 board support in Arduino IDE.
3. Install `TinyGPSPlus` and `PubSubClient`.
4. Open `arduino_code/vehicle_tracker_esp32/vehicle_tracker_esp32.ino`.
5. Update Wi-Fi credentials and geofence coordinates.
6. Select your ESP32 board and port.
7. Upload the sketch.
8. Open Serial Monitor at `115200` baud.
9. Start the React dashboard.
10. Wait for GPS fix and verify live MQTT updates on the map.

### Simulation Mode

1. Start the React dashboard:

```bash
cd IoT-Vehicle-Tracking-Theft-Prevention-System/react_dashboard
npm install
npm run dev
```

2. In another terminal, start the Python simulator:

```bash
cd IoT-Vehicle-Tracking-Theft-Prevention-System/python_simulation
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

3. Watch the dashboard update as the simulated vehicle parks, moves, returns, exits the geofence, and triggers theft alerts.
4. Open `data_logs/vehicle_telemetry.csv` to verify telemetry logs.

## Proof of Work Checklist

Capture and add these screenshots or files to the `assets/` folder before publishing on GitHub:

| Evidence | What to Capture |
|---|---|
| Circuit wiring | Clear ESP32 + Neo-6M + buzzer + LED wiring photo or circuit diagram. |
| Arduino IDE | Screenshot showing successful ESP32 sketch compilation or upload. |
| Serial Monitor | GPS/MQTT JSON payloads printed at `115200` baud. |
| Python simulation console | Console showing normal state, geofence breach, and theft alert lines. |
| React dashboard normal state | Map with vehicle inside geofence and alert cards clear. |
| React dashboard breach state | Map showing vehicle outside geofence and warning/theft cards active. |
| CSV logs | Screenshot or committed sample export showing `vehicle_telemetry.csv` rows. |
| MQTT proof | MQTT Explorer or broker console showing messages on `iot/vehicle-tracking/demo/telemetry`. |
| Repository structure | GitHub screenshot showing the clean folder layout. |

Recommended asset names:

```text
assets/circuit_wiring.png
assets/arduino_upload_success.png
assets/serial_monitor_payloads.png
assets/python_simulation_alerts.png
assets/dashboard_inside_geofence.png
assets/dashboard_theft_alert.png
assets/csv_logs.png
assets/mqtt_topic_messages.png
```

## Deployment Notes

### Frontend

Build production assets:

```bash
cd IoT-Vehicle-Tracking-Theft-Prevention-System/react_dashboard
npm install
npm run build
```

Deploy `react_dashboard/dist` to Vercel, Netlify, GitHub Pages, or any static hosting provider.

### MQTT/Cloud

For placement demos, the default broker is:

```text
broker.hivemq.com
```

For production, replace the public broker with:

| Option | Recommendation |
|---|---|
| HiveMQ Cloud | Managed MQTT with TLS and credentials. |
| EMQX Cloud | Managed MQTT with dashboard and authentication. |
| AWS IoT Core | Production-grade certificates, policies, and device registry. |
| Mosquitto VPS | Self-hosted broker for controlled demos. |

Use unique topics per student or device to avoid cross-talk on public brokers:

```text
iot/vehicle-tracking/<your-name-or-device-id>/telemetry
```

## Future Improvements

| Improvement | Engineering Value |
|---|---|
| SIM800L or LTE module | Track vehicles without Wi-Fi dependency. |
| Ignition relay control | Add remote immobilization after authenticated theft alert. |
| Secure MQTT | Use TLS, username/password, device certificates, and ACLs. |
| Backend API | Persist trips, alerts, and device metadata in PostgreSQL or MongoDB. |
| Alert notifications | Send SMS, email, Telegram, or push notifications on theft alert. |
| Battery backup | Continue tracking after main vehicle battery disconnection. |
| Accelerometer | Detect towing, vibration, crash, or tampering even without GPS movement. |
| OTA updates | Remotely update ESP32 firmware. |
| Multi-vehicle dashboard | Support fleet view, filters, trip history, and driver assignments. |
| Analytics | Generate route summaries, idle time, overspeeding events, and heatmaps. |

## GitHub Mentor Notes

Before sharing this as a placement project:

1. Replace default geofence coordinates with your city or college parking location.
2. Use a unique MQTT topic and update it in ESP32, Python, and React.
3. Add proof screenshots to `assets/`.
4. Record a short demo video showing Python simulation and React dashboard side by side.
5. Keep commit history clean:

```bash
git add .
git commit -m "Build IoT vehicle tracking and theft prevention system"
git status
```

This repository demonstrates embedded development, IoT communication, real-time simulation, frontend engineering, telemetry logging, and deployment readiness in one end-to-end project.
