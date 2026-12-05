"""Sumber data: simulator lokal atau MQTT (ESP32)."""
import json, math, random, threading, time
from collections import deque

SENSORS = ["bpm", "spo2", "breath_hum", "room_temp", "room_hum", "light_raw"]
LABELS = ["Normal_Active", "Acute_Panic", "Recovery", "Sleep_Optimal", "Sleep_Risk_Env"]


def simulate(label, i):
    """Satu pembacaan palsu. Label berasal dari skenario, BUKAN prediksi model."""
    d = dict(bpm=0, spo2=0, breath_hum=57.0, room_temp=26.0, room_hum=57.0, light_raw=2000)
    if label == "Sleep_Optimal":
        d.update(room_temp=23.5, room_hum=55, breath_hum=55, light_raw=150)
    elif label == "Sleep_Risk_Env":
        d.update(room_temp=18.2, room_hum=36, breath_hum=36, light_raw=150)
    else:
        bpm, amp = {"Normal_Active": (78, 3), "Acute_Panic": (113, 8), "Recovery": (95, 5)}[label]
        d.update(bpm=bpm + random.gauss(0, 3), spo2=min(100, random.gauss(97.5, 0.6)),
                 breath_hum=65 + amp * math.sin(i * 1.7))
    out = {k: (round(v + random.gauss(0, 0.2), 1) if v else 0) for k, v in d.items()}
    out.update(ai_prediction=label, ai_confidence=None)
    return out


def parse(raw):
    """Validasi payload JSON dari ESP32. Kembalikan None jika tidak lengkap."""
    try:
        d = json.loads(raw)
        out = {k: float(d[k]) for k in SENSORS}
        label = d.get("ai_prediction")
        conf = d.get("ai_confidence")
        out["ai_prediction"] = label if label in LABELS else None
        out["ai_confidence"] = None if conf is None else float(conf)
        return out
    except (ValueError, KeyError, TypeError):
        return None


class MqttSource:
    def __init__(self, host, port, topic):
        import paho.mqtt.client as mqtt
        self.queue, self.lock = deque(maxlen=600), threading.Lock()
        self.connected, self.bad = False, 0
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

        def on_connect(client, userdata, flags, rc, props):
            self.connected = not rc.is_failure
            client.subscribe(topic)

        def on_disconnect(*args):
            self.connected = False

        def on_message(client, userdata, msg):
            if msg.retain:  # data lama yang disimpan broker, jangan dianggap real-time
                return
            d = parse(msg.payload)
            if d is None:
                self.bad += 1
                return
            d["time"] = time.time()
            with self.lock:
                self.queue.append(d)

        c.on_connect, c.on_disconnect, c.on_message = on_connect, on_disconnect, on_message
        c.connect_async(host, port, 30)
        c.loop_start()

    def snapshot(self):
        with self.lock:
            return list(self.queue)
