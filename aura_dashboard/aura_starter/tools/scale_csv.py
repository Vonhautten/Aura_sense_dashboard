"""Skala CSV ke kisaran sekitar 0-1 sebelum upload ke Edge Impulse.
Pakai: python tools/scale_csv.py [folder_asal] [folder_tujuan]
Contoh data asli: python tools/scale_csv.py data/raw data/scaled
Pembagi HARUS sama dengan yang dipakai firmware ESP32 sebelum inferensi."""
import csv, sys
from pathlib import Path

SCALE = {"bpm": 200, "spo2": 100, "bpm_delta": 50, "breath_hum_delta": 30, "room_temp": 50, "room_hum": 100}
src = Path(sys.argv[1] if len(sys.argv) > 1 else "data_sim")
dst = Path(sys.argv[2] if len(sys.argv) > 2 else "data_sim_scaled")
for p in src.rglob("*.csv"):
    out = dst / p.relative_to(src); out.parent.mkdir(parents=True, exist_ok=True)
    with open(p, newline="") as f, open(out, "w", newline="") as g:
        r = csv.DictReader(f); w = csv.DictWriter(g, r.fieldnames); w.writeheader()
        for row in r:
            for k, s in SCALE.items():
                row[k] = round(float(row[k]) / s, 5)
            w.writerow(row)
print("Selesai:", dst)
