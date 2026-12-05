"""Rekam data ASLI dari ESP32 lewat Serial.
ESP32 harus mencetak satu baris tiap 500 ms (baud 115200):
bpm,spo2,breath_hum,room_temp,room_hum,light_raw
"""
import argparse, csv, time
from datetime import datetime
from pathlib import Path
import serial  # pip install pyserial

COLS = ["timestamp", "bpm", "spo2", "breath_hum", "room_temp", "room_hum", "light_raw"]
LABELS = ["Normal_Active", "Acute_Panic", "Recovery", "Sleep_Optimal", "Sleep_Risk_Env"]

ap = argparse.ArgumentParser()
ap.add_argument("--port", required=True)
ap.add_argument("--label", required=True, choices=LABELS)
ap.add_argument("--minutes", type=float, default=5)
a = ap.parse_args()

out = Path("data/raw")
out.mkdir(parents=True, exist_ok=True)
path = out / f"{a.label}_{datetime.now():%Y%m%d_%H%M%S}.csv"
rows = 0
with serial.serial_for_url(a.port, 115200, timeout=2) as ser, open(path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(COLS)
    time.sleep(2)
    ser.reset_input_buffer()
    ser.readline()  # buang baris yang mungkin terpotong
    start = time.monotonic()
    try:
        while time.monotonic() - start < a.minutes * 60:
            parts = ser.readline().decode(errors="ignore").strip().split(",")
            if len(parts) != 6:
                continue
            try:
                vals = [float(x) for x in parts]
            except ValueError:
                continue
            w.writerow([int((time.monotonic() - start) * 1000)] + vals)
            f.flush()
            rows += 1
            print(rows, vals)
    except KeyboardInterrupt:
        pass
print(f"{rows} baris disimpan di {path}")
