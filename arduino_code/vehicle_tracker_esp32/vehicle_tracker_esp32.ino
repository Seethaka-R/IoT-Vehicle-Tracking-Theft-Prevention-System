/*
  IoT Vehicle Tracking & Theft Prevention System
  Board: ESP32 DevKit
  GPS: Neo-6M GPS module

  Required Arduino libraries:
  - TinyGPSPlus by Mikal Hart
  - PubSubClient by Nick O'Leary

  Data flow:
  Neo-6M GPS -> ESP32 geofence/theft logic -> MQTT JSON payload -> React dashboard
*/

#include <WiFi.h>
#include <PubSubClient.h>
#include <TinyGPSPlus.h>

// -------------------- Wi-Fi Configuration --------------------
const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// -------------------- MQTT Configuration --------------------
const char* MQTT_HOST = "broker.hivemq.com";
const uint16_t MQTT_PORT = 1883;
const char* MQTT_CLIENT_ID = "esp32_vehicle_tracker_001";
const char* MQTT_TOPIC_TELEMETRY = "iot/vehicle-tracking/demo/telemetry";
const char* MQTT_TOPIC_COMMANDS = "iot/vehicle-tracking/demo/commands";

// -------------------- Hardware Pins --------------------
// ESP32 RX2 receives from GPS TX. ESP32 TX2 transmits to GPS RX.
const int GPS_RX_PIN = 16;
const int GPS_TX_PIN = 17;
const int BUZZER_PIN = 25;
const int LED_PIN = 26;

// -------------------- Geofence Configuration --------------------
// Replace with your parking/home location after testing.
const double GEOFENCE_CENTER_LAT = 12.9715987;
const double GEOFENCE_CENTER_LON = 77.5945627;
const double GEOFENCE_RADIUS_METERS = 120.0;

// Movement threshold used while vehicle is armed/parked.
const double THEFT_MOVEMENT_THRESHOLD_METERS = 35.0;
const double SPEED_THEFT_THRESHOLD_KMPH = 8.0;

// -------------------- Runtime State --------------------
TinyGPSPlus gps;
HardwareSerial gpsSerial(2);
WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

bool vehicleArmed = true;
bool geofenceAlert = false;
bool theftAlert = false;
bool lastFixValid = false;

double parkedLat = GEOFENCE_CENTER_LAT;
double parkedLon = GEOFENCE_CENTER_LON;
unsigned long lastPublishMs = 0;
const unsigned long PUBLISH_INTERVAL_MS = 3000;

double distanceMeters(double lat1, double lon1, double lat2, double lon2) {
  return TinyGPSPlus::distanceBetween(lat1, lon1, lat2, lon2);
}

void setAlarmOutputs(bool active) {
  digitalWrite(LED_PIN, active ? HIGH : LOW);
  digitalWrite(BUZZER_PIN, active ? HIGH : LOW);
}

void handleCommand(char* topic, byte* payload, unsigned int length) {
  String command;
  for (unsigned int i = 0; i < length; i++) {
    command += (char)payload[i];
  }
  command.trim();
  command.toUpperCase();

  if (command == "ARM") {
    vehicleArmed = true;
    theftAlert = false;
  } else if (command == "DISARM") {
    vehicleArmed = false;
    theftAlert = false;
    geofenceAlert = false;
    setAlarmOutputs(false);
  } else if (command == "RESET") {
    theftAlert = false;
    geofenceAlert = false;
    setAlarmOutputs(false);
  }
}

void connectWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  Serial.print("Connecting to Wi-Fi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  Serial.print("Wi-Fi connected. IP: ");
  Serial.println(WiFi.localIP());
}

void connectMQTT() {
  while (!mqttClient.connected()) {
    Serial.print("Connecting to MQTT...");
    if (mqttClient.connect(MQTT_CLIENT_ID)) {
      Serial.println("connected");
      mqttClient.subscribe(MQTT_TOPIC_COMMANDS);
    } else {
      Serial.print("failed, rc=");
      Serial.print(mqttClient.state());
      Serial.println(" retrying in 2 seconds");
      delay(2000);
    }
  }
}

String vehicleStatus(double speedKmph) {
  if (!lastFixValid) return "NO_GPS_FIX";
  if (theftAlert) return "THEFT_ALERT";
  if (geofenceAlert) return "GEOFENCE_BREACH";
  if (speedKmph > 3.0) return "MOVING";
  if (vehicleArmed) return "PARKED_ARMED";
  return "PARKED_DISARMED";
}

void evaluateSecurity(double lat, double lon, double speedKmph) {
  double distanceFromCenter = distanceMeters(lat, lon, GEOFENCE_CENTER_LAT, GEOFENCE_CENTER_LON);
  double distanceFromParked = distanceMeters(lat, lon, parkedLat, parkedLon);

  geofenceAlert = distanceFromCenter > GEOFENCE_RADIUS_METERS;

  if (vehicleArmed) {
    bool movedWhileParked = distanceFromParked > THEFT_MOVEMENT_THRESHOLD_METERS;
    bool speedWhileArmed = speedKmph > SPEED_THEFT_THRESHOLD_KMPH;
    theftAlert = geofenceAlert || movedWhileParked || speedWhileArmed;
  }

  setAlarmOutputs(theftAlert || geofenceAlert);
}

void publishTelemetry() {
  if (millis() - lastPublishMs < PUBLISH_INTERVAL_MS) return;
  lastPublishMs = millis();

  double lat = gps.location.isValid() ? gps.location.lat() : 0.0;
  double lon = gps.location.isValid() ? gps.location.lng() : 0.0;
  double speedKmph = gps.speed.isValid() ? gps.speed.kmph() : 0.0;
  double altitudeM = gps.altitude.isValid() ? gps.altitude.meters() : 0.0;
  int satellites = gps.satellites.isValid() ? gps.satellites.value() : 0;

  lastFixValid = gps.location.isValid() && gps.location.age() < 5000;

  if (lastFixValid) {
    evaluateSecurity(lat, lon, speedKmph);
  } else {
    setAlarmOutputs(false);
  }

  double distanceFromCenter = lastFixValid
    ? distanceMeters(lat, lon, GEOFENCE_CENTER_LAT, GEOFENCE_CENTER_LON)
    : 0.0;

  char payload[512];
  snprintf(
    payload,
    sizeof(payload),
    "{\"deviceId\":\"%s\",\"source\":\"hardware\",\"latitude\":%.7f,\"longitude\":%.7f,"
    "\"speedKmph\":%.2f,\"altitudeM\":%.2f,\"satellites\":%d,\"armed\":%s,"
    "\"geofenceCenter\":{\"lat\":%.7f,\"lon\":%.7f},\"geofenceRadiusM\":%.2f,"
    "\"distanceFromCenterM\":%.2f,\"vehicleStatus\":\"%s\",\"geofenceAlert\":%s,"
    "\"theftAlert\":%s,\"gpsFix\":%s,\"timestampMs\":%lu}",
    MQTT_CLIENT_ID,
    lat,
    lon,
    speedKmph,
    altitudeM,
    satellites,
    vehicleArmed ? "true" : "false",
    GEOFENCE_CENTER_LAT,
    GEOFENCE_CENTER_LON,
    GEOFENCE_RADIUS_METERS,
    distanceFromCenter,
    vehicleStatus(speedKmph).c_str(),
    geofenceAlert ? "true" : "false",
    theftAlert ? "true" : "false",
    lastFixValid ? "true" : "false",
    millis()
  );

  mqttClient.publish(MQTT_TOPIC_TELEMETRY, payload, true);
  Serial.println(payload);
}

void setup() {
  Serial.begin(115200);
  gpsSerial.begin(9600, SERIAL_8N1, GPS_RX_PIN, GPS_TX_PIN);

  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LED_PIN, OUTPUT);
  setAlarmOutputs(false);

  connectWiFi();
  mqttClient.setServer(MQTT_HOST, MQTT_PORT);
  mqttClient.setCallback(handleCommand);
  connectMQTT();

  Serial.println("Vehicle tracker started. Waiting for GPS fix...");
}

void loop() {
  while (gpsSerial.available() > 0) {
    gps.encode(gpsSerial.read());
  }

  if (WiFi.status() != WL_CONNECTED) {
    connectWiFi();
  }
  if (!mqttClient.connected()) {
    connectMQTT();
  }

  mqttClient.loop();
  publishTelemetry();
}
