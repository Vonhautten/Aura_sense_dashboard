"""Skalakan CSV ke kisaran 0-1. Jalankan dari folder aura_starter."""
import csv
from pathlib import Path

SCALE = {"bpm": 200, "spo2": 100, "breath_hum": 100, "room_temp": 50, "room_hum": 100, "light_raw": 4095}

src, dst = Path("data_sim"), Path("data_sim_scaled")
for p in src.rglob("*.csv"):
    out = dst / p.relative_to(src)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(p, newline="") as f, open(out, "w", newline="") as g:
        r = csv.DictReader(f)
        w = csv.DictWriter(g, r.fieldnames)
        w.writeheader()
        for row in r:
            for k, s in SCALE.items():
                row[k] = round(float(row[k]) / s, 5)
            w.writerow(row)
print("Selesai: data_sim_scaled")
