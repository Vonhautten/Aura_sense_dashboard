"""Sumber data (simulator / MQTT), validasi payload, dan riwayat harian. Mengikuti proposal V3 (kontak jari)."""
import csv, json, math, random, threading, time
from collections import deque
from datetime import date, datetime
from pathlib import Path

import pandas as pd

LABELS = ["Normal_Active", "Acute_Panic", "Recovery"]
# status handler yang dikirim firmware (handlerStatusStr di AURA_Sense_Final.ino)
HANDLER_STATES = ["NO_CONTACT", "WARMING_UP", "NORMAL", "PENDING_PANIC", "CONFIRMED_PANIC", "DOUBTFUL_PANIC"]
LOG_COLS = ["time", "device_id", "data_source", "handler_status", "finger_contact", "bpm", "spo2",
            "breath_hum", "bme_temp", "ai_prediction", "ai_confidence"]
LOG_DIR = Path(__file__).resolve().parent / "logs_v3"  # terpisah dari logs/ format lama (skema berbeda)
_log_lock = threading.Lock()


def simulate(label, i):
    """Satu pembacaan palsu. Label dan status berasal dari skenario, BUKAN dari model."""
    if label == "NO_CONTACT":
        return dict(device_id="sim-001", data_source="simulation", handler_status="NO_CONTACT",
                    finger_contact=False, bpm=0.0, spo2=0.0, breath_hum=60.0,
                    bme_temp=30.5, ai_prediction=None, ai_confidence=None)
    warm = i <= 3  # firmware asli butuh sekitar 50 detik; dipersingkat agar demo cepat
    doubtful = label == "DOUBTFUL_PANIC"
    if doubtful:
        label = "Acute_Panic"
    bpm, amp = {"Normal_Active": (78, 3), "Acute_Panic": (113, 8), "Recovery": (95, 5)}[label]
    if warm:
        status = "WARMING_UP"
    elif label == "Acute_Panic":
        status = "PENDING_PANIC" if i <= 13 else "DOUBTFUL_PANIC" if doubtful else "CONFIRMED_PANIC"
    else:
        status = "NORMAL"
    return dict(device_id="sim-001", data_source="simulation", handler_status=status, finger_contact=True,
                bpm=round(bpm + random.gauss(0, 3), 1), spo2=round(min(100, random.gauss(97.5, 0.6)), 1),
                breath_hum=round(65 + amp * math.sin(i * 1.7) + random.gauss(0, 0.2), 1),
                bme_temp=round(30.5 + random.gauss(0, 0.1), 1),
                ai_prediction=None if warm else label, ai_confidence=None)


def parse(raw):
    """Validasi payload JSON dari ESP32. Kembalikan None jika tidak lengkap atau salah tipe.
    Kunci lama (wristband_worn, room_temp, distance_cm, room_hum, mode) diterima dan diabaikan/dipetakan."""
    try:
        d = json.loads(raw)
        contact = d["finger_contact"] if "finger_contact" in d else d["wristband_worn"]
        if not isinstance(contact, bool):
            return None
        out = {k: float(d[k]) for k in ("bpm", "spo2", "breath_hum")}
        if not all(math.isfinite(v) for v in out.values()):
            return None
        out["finger_contact"] = contact
        temp = d.get("bme_temp", d.get("room_temp"))
        out["bme_temp"] = None if temp is None else float(temp)
        for k in ("device_id", "data_source"):
            out[k] = str(d.get(k, ""))
        status = d.get("handler_status")
        out["handler_status"] = status if status in HANDLER_STATES else "UNKNOWN"
        label, conf = d.get("ai_prediction"), d.get("ai_confidence")
        out["ai_prediction"] = label if label in LABELS else None
        out["ai_confidence"] = None if conf is None else float(conf)
        return out
    except (ValueError, KeyError, TypeError):
        return None


def log_row(d):
    """Tambahkan satu baris ke logs_v3/YYYY-MM-DD.csv (file baru otomatis tiap hari)."""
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
                int(d[c]) if c == "finger_contact" else ("" if d.get(c) is None else d[c])
                for c in LOG_COLS[1:]])


def list_days():
    return sorted((date.fromisoformat(p.stem) for p in LOG_DIR.glob("*.csv")), reverse=True) if LOG_DIR.exists() else []


def load_day(day):
    df = pd.read_csv(LOG_DIR / f"{day:%Y-%m-%d}.csv")
    t = pd.to_datetime(df["time"])
    df["waktu"] = t.dt.strftime("%H:%M:%S")
    df["time"] = t.map(lambda value: value.to_pydatetime().timestamp())
    df["finger_contact"] = df["finger_contact"].astype(bool)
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
