"""Berpura-pura jadi ESP32: kirim payload dengan format PERSIS firmware AURA_Sense_Final.ino.
Pemakaian: python fake_esp.py [Normal_Active|Acute_Panic|Recovery|NO_CONTACT]"""
import json, os, random, sys, time
import paho.mqtt.client as mqtt
from dotenv import load_dotenv
from data_source import LABELS, simulate

load_dotenv()
label = sys.argv[1] if len(sys.argv) > 1 else "Normal_Active"
if label not in LABELS + ["NO_CONTACT"]:
    sys.exit(f"Argumen harus salah satu dari {LABELS + ['NO_CONTACT']}")


def firmware_payload(i):
    if label == "NO_CONTACT":  # jari diangkat: firmware kirim bpm/spo2 0 dan prediksi null
        d = dict(handler_status="NO_CONTACT", finger_contact=False, bpm=0.0, spo2=0.0, breath_hum=60.0,
                 bme_temp=30.5, ai_prediction=None, ai_confidence=None)
    else:
        d = simulate(label, i)
        if d["ai_prediction"]:
            d["ai_confidence"] = round(random.uniform(0.8, 0.97), 2)
    return {"device_id": "aura-001", "mode": "active", "data_source": "simulation",
            "bpm": d["bpm"], "spo2": d["spo2"], "breath_hum": d["breath_hum"], "room_temp": d["bme_temp"],
            "room_hum": d["breath_hum"], "distance_cm": 0.0,
            "distance_status": "CONTACT" if d["finger_contact"] else "NO_CONTACT",
            "wristband_worn": d["finger_contact"], "ai_prediction": d["ai_prediction"],
            "ai_confidence": d["ai_confidence"], "handler_status": d["handler_status"]}


topic = os.getenv("MQTT_TOPIC", "aura-sense/ganti-nama-unik/data")
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.connect(os.getenv("MQTT_HOST", "broker.hivemq.com"), int(os.getenv("MQTT_PORT", 1883)))
c.loop_start()
i = 0
while True:
    i += 1
    p = firmware_payload(i)
    c.publish(topic, json.dumps(p), retain=False)
    print(topic, p)
    time.sleep(1)
