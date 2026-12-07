"""Berpura-pura jadi ESP32: kirim data simulasi ke MQTT untuk menguji dashboard."""
import json, os, sys, time
import paho.mqtt.client as mqtt
from dotenv import load_dotenv
from data_source import LABELS, simulate

load_dotenv()
label = sys.argv[1] if len(sys.argv) > 1 else "Normal_Active"
if label not in LABELS:
    sys.exit(f"Label harus salah satu dari {LABELS}")
topic = os.getenv("MQTT_TOPIC", "aura-sense/ganti-nama-unik/data")
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.connect(os.getenv("MQTT_HOST", "broker.hivemq.com"), int(os.getenv("MQTT_PORT", 1883)))
c.loop_start()
i = 0
while True:
    i += 1
    d = simulate(label, i)
    c.publish(topic, json.dumps(d), retain=False)
    print(topic, d)
    time.sleep(1)
