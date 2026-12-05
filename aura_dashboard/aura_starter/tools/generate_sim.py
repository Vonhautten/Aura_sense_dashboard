"""Data SIMULASI untuk latihan alur Edge Impulse. BUKAN untuk dataset/laporan final."""
import csv, math, random
from pathlib import Path

HZ, MINUTES = 2, 5
COLS = ["timestamp", "bpm", "spo2", "breath_hum", "room_temp", "room_hum", "light_raw"]
LABELS = ["Normal_Active", "Acute_Panic", "Recovery", "Sleep_Optimal", "Sleep_Risk_Env"]

def session(label):
    n = HZ * 60 * MINUTES
    temp, hum = random.uniform(24, 29), random.uniform(50, 65)
    light = random.uniform(1500, 2800)
    if label == "Sleep_Optimal":
        temp, hum, light = random.uniform(22.5, 24.5), random.uniform(48, 62), random.uniform(50, 300)
    if label == "Sleep_Risk_Env":
        light = random.uniform(50, 300)
        risk = random.choice(["dingin_kering", "pengap", "terang"])
        if risk == "dingin_kering":
            temp, hum = random.uniform(17, 20), random.uniform(30, 39)
        elif risk == "pengap":
            temp, hum = random.uniform(29, 32), random.uniform(70, 82)
        else:
            temp, hum, light = random.uniform(23, 25), random.uniform(50, 60), random.uniform(1500, 2800)
    base = random.uniform(-4, 4)
    phase = 0.0
    for i in range(n):
        p = i / n
        bpm = spo2 = 0.0
        breath = hum + random.gauss(0, 0.3)
        if not label.startswith("Sleep"):
            if label == "Normal_Active":
                hr, rate, amp = 78 + base, 14, 3
            elif label == "Acute_Panic":
                hr, rate, amp = 112 + base, 26, 8
            else:  # Recovery: turun bertahap
                hr, rate, amp = 108 - 28 * p + base, 22 - 12 * p, 7 - 3 * p
            phase += 2 * math.pi * rate / 60 / HZ
            bpm = hr + random.gauss(0, 4)
            spo2 = min(100, random.gauss(97.5, 0.8))
            breath = hum + 8 + amp * math.sin(phase) + random.gauss(0, 1)
        yield [i * 1000 // HZ, round(bpm), round(spo2), round(breath, 2),
               round(temp + random.gauss(0, 0.15), 2), round(hum + random.gauss(0, 0.5), 2),
               max(0, round(light + random.gauss(0, 40)))]

if __name__ == "__main__":
    random.seed(42)
    root = Path(__file__).resolve().parent.parent / "data_sim"
    for label in LABELS:
        for k in range(1, 7):
            split = "test" if k == 6 else "train"
            d = root / split / label
            d.mkdir(parents=True, exist_ok=True)
            with open(d / f"SIM_{label}_{split.upper()}_{k:02d}.csv", "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(COLS)
                w.writerows(session(label))
    print("Selesai:", root)
