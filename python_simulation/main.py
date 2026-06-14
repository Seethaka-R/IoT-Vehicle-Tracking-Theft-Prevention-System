import csv
import json
import math
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List

import paho.mqtt.client as mqtt


DEVICE_ID = os.getenv("DEVICE_ID", "python_vehicle_sim_001")
MQTT_HOST = os.getenv("MQTT_HOST", "broker.hivemq.com")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "iot/vehicle-tracking/demo/telemetry")
PUBLISH_INTERVAL_SECONDS = float(os.getenv("PUBLISH_INTERVAL_SECONDS", "2"))

GEOFENCE_CENTER_LAT = float(os.getenv("GEOFENCE_CENTER_LAT", "12.9715987"))
GEOFENCE_CENTER_LON = float(os.getenv("GEOFENCE_CENTER_LON", "77.5945627"))
GEOFENCE_RADIUS_METERS = float(os.getenv("GEOFENCE_RADIUS_METERS", "120"))

THEFT_MOVEMENT_THRESHOLD_METERS = float(os.getenv("THEFT_MOVEMENT_THRESHOLD_METERS", "35"))
SPEED_THEFT_THRESHOLD_KMPH = float(os.getenv("SPEED_THEFT_THRESHOLD_KMPH", "8"))

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = PROJECT_ROOT / "data_logs"
LOG_PATH = LOG_DIR / "vehicle_telemetry.csv"


@dataclass
class Point:
    latitude: float
    longitude: float
    label: str
    armed: bool = True


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_m = 6_371_000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return radius_m * c


def interpolate_route(start: Point, end: Point, steps: int, label: str, armed: bool) -> Iterable[Point]:
    for index in range(steps):
        ratio = index / max(steps - 1, 1)
        yield Point(
            latitude=start.latitude + (end.latitude - start.latitude) * ratio,
            longitude=start.longitude + (end.longitude - start.longitude) * ratio,
            label=label,
            armed=armed,
        )


def build_virtual_route() -> List[Point]:
    parked = Point(GEOFENCE_CENTER_LAT, GEOFENCE_CENTER_LON, "parked_inside_geofence", True)
    inside_move = Point(GEOFENCE_CENTER_LAT + 0.00045, GEOFENCE_CENTER_LON + 0.00035, "authorized_small_movement", False)
    parked_again = Point(GEOFENCE_CENTER_LAT + 0.00008, GEOFENCE_CENTER_LON - 0.00005, "parked_rearmed", True)
    boundary = Point(GEOFENCE_CENTER_LAT + 0.00085, GEOFENCE_CENTER_LON + 0.00075, "near_boundary", True)
    outside = Point(GEOFENCE_CENTER_LAT + 0.00215, GEOFENCE_CENTER_LON + 0.00195, "outside_geofence", True)
    far_outside = Point(GEOFENCE_CENTER_LAT + 0.0032, GEOFENCE_CENTER_LON + 0.0029, "theft_continues", True)

    route: List[Point] = []
    route.extend([parked] * 5)
    route.extend(interpolate_route(parked, inside_move, 8, "normal_trip_disarmed", False))
    route.extend(interpolate_route(inside_move, parked_again, 6, "returning_to_parking", False))
    route.extend([parked_again] * 5)
    route.extend(interpolate_route(parked_again, boundary, 8, "suspicious_movement_armed", True))
    route.extend(interpolate_route(boundary, outside, 8, "geofence_breach", True))
    route.extend(interpolate_route(outside, far_outside, 8, "theft_route", True))
    return route


def estimate_speed_kmph(previous: Point, current: Point, interval_seconds: float) -> float:
    distance_m = haversine_meters(
        previous.latitude,
        previous.longitude,
        current.latitude,
        current.longitude,
    )
    if interval_seconds <= 0:
        return 0.0
    return (distance_m / interval_seconds) * 3.6


def evaluate_vehicle_state(point: Point, speed_kmph: float, parked_reference: Point) -> dict:
    distance_from_center_m = haversine_meters(
        point.latitude,
        point.longitude,
        GEOFENCE_CENTER_LAT,
        GEOFENCE_CENTER_LON,
    )
    distance_from_parked_m = haversine_meters(
        point.latitude,
        point.longitude,
        parked_reference.latitude,
        parked_reference.longitude,
    )

    geofence_alert = distance_from_center_m > GEOFENCE_RADIUS_METERS
    moved_while_armed = point.armed and distance_from_parked_m > THEFT_MOVEMENT_THRESHOLD_METERS
    speed_while_armed = point.armed and speed_kmph > SPEED_THEFT_THRESHOLD_KMPH
    theft_alert = bool(point.armed and (geofence_alert or moved_while_armed or speed_while_armed))

    if theft_alert:
        vehicle_status = "THEFT_ALERT"
    elif geofence_alert:
        vehicle_status = "GEOFENCE_BREACH"
    elif speed_kmph > 3:
        vehicle_status = "MOVING"
    elif point.armed:
        vehicle_status = "PARKED_ARMED"
    else:
        vehicle_status = "PARKED_DISARMED"

    return {
        "distanceFromCenterM": round(distance_from_center_m, 2),
        "distanceFromParkedM": round(distance_from_parked_m, 2),
        "vehicleStatus": vehicle_status,
        "geofenceAlert": geofence_alert,
        "theftAlert": theft_alert,
    }


def create_mqtt_client() -> mqtt.Client:
    client = mqtt.Client(client_id=DEVICE_ID, protocol=mqtt.MQTTv311)
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_start()
    return client


def ensure_log_file() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if LOG_PATH.exists():
        return

    with LOG_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=csv_columns())
        writer.writeheader()


def csv_columns() -> List[str]:
    return [
        "timestamp",
        "deviceId",
        "source",
        "latitude",
        "longitude",
        "speedKmph",
        "armed",
        "vehicleStatus",
        "geofenceAlert",
        "theftAlert",
        "distanceFromCenterM",
        "distanceFromParkedM",
        "routeLabel",
    ]


def log_payload(payload: dict) -> None:
    with LOG_PATH.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=csv_columns())
        writer.writerow({column: payload.get(column) for column in csv_columns()})


def build_payload(point: Point, speed_kmph: float, state: dict) -> dict:
    timestamp = datetime.now(timezone.utc).isoformat()
    return {
        "timestamp": timestamp,
        "deviceId": DEVICE_ID,
        "source": "python_simulation",
        "latitude": round(point.latitude, 7),
        "longitude": round(point.longitude, 7),
        "speedKmph": round(speed_kmph, 2),
        "altitudeM": 920.0,
        "satellites": 9,
        "armed": point.armed,
        "geofenceCenter": {
            "lat": GEOFENCE_CENTER_LAT,
            "lon": GEOFENCE_CENTER_LON,
        },
        "geofenceRadiusM": GEOFENCE_RADIUS_METERS,
        "gpsFix": True,
        "routeLabel": point.label,
        **state,
    }


def print_alerts(payload: dict) -> None:
    status_line = (
        f"[{payload['timestamp']}] {payload['vehicleStatus']} | "
        f"lat={payload['latitude']} lon={payload['longitude']} "
        f"speed={payload['speedKmph']} km/h "
        f"distance={payload['distanceFromCenterM']} m"
    )
    print(status_line)

    if payload["geofenceAlert"]:
        print("  GEOFENCE ALERT: vehicle crossed the configured safe radius.")
    if payload["theftAlert"]:
        print("  THEFT ALERT: buzzer/LED would be activated on ESP32.")


def run_simulation() -> None:
    ensure_log_file()
    route = build_virtual_route()
    parked_reference = route[0]
    mqtt_client = create_mqtt_client()

    print(f"Publishing telemetry to mqtt://{MQTT_HOST}:{MQTT_PORT}/{MQTT_TOPIC}")
    print(f"CSV log file: {LOG_PATH}")

    try:
        previous = route[0]
        for point in route:
            speed_kmph = estimate_speed_kmph(previous, point, PUBLISH_INTERVAL_SECONDS)
            state = evaluate_vehicle_state(point, speed_kmph, parked_reference)
            payload = build_payload(point, speed_kmph, state)
            message = json.dumps(payload)

            mqtt_client.publish(MQTT_TOPIC, message, qos=0, retain=True)
            log_payload(payload)
            print_alerts(payload)

            previous = point
            time.sleep(PUBLISH_INTERVAL_SECONDS)
    finally:
        mqtt_client.loop_stop()
        mqtt_client.disconnect()


if __name__ == "__main__":
    run_simulation()
