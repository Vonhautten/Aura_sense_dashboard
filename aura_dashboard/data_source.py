"""Sumber data (simulator / MQTT) dan riwayat harian permanen."""
import csv, json, math, random, threading, time
from collections import deque
from datetime import date, datetime
from pathlib import Path

import pandas as pd

SENSORS = ["bpm", "spo2", "breath_hum", "room_temp", "room_hum", "distance_cm"]
LABELS = ["Normal_Active", "Acute_Panic", "Recovery", "Sleep_Optimal", "Sleep_Risk_Env"]
LOG_COLS = ["time", "device_id", "mode", "data_source", "bpm", "spo2", "breath_hum", "room_temp",
            "room_hum", "distance_cm", "distance_status", "wristband_worn", "ai_prediction", "ai_confidence"]
LOG_DIR = Path(__file__).resolve().parent / "logs"
_log_lock = threading.Lock()


def simulate(label, i):
    """Satu pembacaan palsu. Label berasal dari skenario, BUKAN prediksi model."""
    sleep = label.startswith("Sleep")
    d = dict(bpm=0, spo2=0, breath_hum=57.0, room_temp=26.0, room_hum=57.0)
    if label == "Sleep_Optimal":
        d.update(room_temp=23.5, room_hum=55, breath_hum=55)
    elif label == "Sleep_Risk_Env":
        d.update(room_temp=18.2, room_hum=36, breath_hum=36)
    else:
        bpm, amp = {"Normal_Active": (78, 3), "Acute_Panic": (113, 8), "Recovery": (95, 5)}[label]
        d.update(bpm=bpm + random.gauss(0, 3), spo2=min(100, random.gauss(97.5, 0.6)),
                 breath_hum=65 + amp * math.sin(i * 1.7))
    out = {k: (round(v + random.gauss(0, 0.2), 1) if v else 0) for k, v in d.items()}
    out.update(device_id="sim-001", mode="sleep" if sleep else "active", data_source="simulation",
               distance_cm=round(35 + random.gauss(0, 1.5), 1), distance_status="OPTIMAL",
               wristband_worn=not sleep, ai_prediction=label, ai_confidence=None)
    return out


def parse(raw):
    """Validasi payload JSON dari ESP32. Kembalikan None jika tidak lengkap atau salah tipe."""
    try:
        d = json.loads(raw)
        out = {k: float(d[k]) for k in SENSORS}
        if not isinstance(d["wristband_worn"], bool):
            return None
        out["wristband_worn"] = d["wristband_worn"]
        for k in ("device_id", "mode", "data_source", "distance_status"):
            out[k] = str(d.get(k, ""))
        label, conf = d.get("ai_prediction"), d.get("ai_confidence")
        out["ai_prediction"] = label if label in LABELS else None
        out["ai_confidence"] = None if conf is None else float(conf)
        return out
    except (ValueError, KeyError, TypeError):
        return None


def log_row(d):
    """Tambahkan satu baris ke logs/YYYY-MM-DD.csv (file baru otomatis tiap hari)."""
    ts = datetime.fromtimestamp(d["time"])
    path = LOG_DIR / f"{ts:%Y-%m-%d}.csv"
    with _log_lock:
        LOG_DIR.mkdir(exist_ok=True)
        new = not path.exists()
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(LOG_COLS)
            w.writerow([ts.isoformat(timespec="milliseconds")] + [
                int(d[c]) if c == "wristband_worn" else ("" if d.get(c) is None else d[c])
                for c in LOG_COLS[1:]])


def list_days():
    return sorted((date.fromisoformat(p.stem) for p in LOG_DIR.glob("*.csv")), reverse=True) if LOG_DIR.exists() else []


def load_day(day):
    df = pd.read_csv(LOG_DIR / f"{day:%Y-%m-%d}.csv")
    t = pd.to_datetime(df["time"])
    df["waktu"] = t.dt.strftime("%H:%M:%S")
    df["time"] = t.astype("int64") / 1e9
    return df


class MqttSource:
    def __init__(self, host, port, topic):
        import paho.mqtt.client as mqtt
        self.queue, self.lock = deque(maxlen=600), threading.Lock()
        self.connected, self.bad, self.saved, self.log_error = False, 0, 0, None
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

        def on_connect(client, userdata, flags, rc, props):
            self.connected = not rc.is_failure
            client.subscribe(topic)

        def on_disconnect(*args):
            self.connected = False

        def on_message(client, userdata, msg):
            if msg.retain:  # data lama simpanan broker, bukan real-time
                return
            d = parse(msg.payload)
            if d is None:
                self.bad += 1
                return
            d["time"] = time.time()
            with self.lock:
                self.queue.append(d)
            try:
                log_row(d)
                self.saved += 1
            except OSError as e:
                self.log_error = str(e)

        c.on_connect, c.on_disconnect, c.on_message = on_connect, on_disconnect, on_message
        c.connect_async(host, port, 30)
        c.loop_start()

    def snapshot(self):
        with self.lock:
            return list(self.queue)
