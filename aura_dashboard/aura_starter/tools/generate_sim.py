"""Data SIMULASI untuk latihan alur Edge Impulse. BUKAN untuk dataset/laporan final.
Kolom: timestamp,bpm,spo2,bpm_delta,breath_hum_delta,room_temp,room_hum
bpm_delta        = bpm sekarang - bpm 30 detik lalu (0 selama 30 detik pertama)
breath_hum_delta = max - min breath_hum dalam 5 detik terakhir
Keduanya 0 saat gelang dilepas."""
import csv, math, random
from pathlib import Path

HZ, MINUTES = 2, 5
COLS = ["timestamp", "bpm", "spo2", "bpm_delta", "breath_hum_delta", "room_temp", "room_hum"]
LABELS = ["Normal_Active", "Acute_Panic", "Recovery", "Sleep_Optimal", "Sleep_Risk_Env"]
LAG_BPM, WIN_BR = 30 * HZ, 5 * HZ

def session(label):
    n = HZ * 60 * MINUTES
    sleep = label.startswith("Sleep")
    temp, hum = random.uniform(24, 29), random.uniform(50, 65)
    if label == "Sleep_Optimal":
        temp, hum = random.uniform(22.5, 24.5), random.uniform(48, 62)
    if label == "Sleep_Risk_Env":
        if random.choice(["dingin_kering", "pengap"]) == "dingin_kering":
            temp, hum = random.uniform(17, 20), random.uniform(30, 39)
        else:
            temp, hum = random.uniform(29, 32), random.uniform(70, 82)
    base, phase = random.uniform(-4, 4), 0.0
    bpm, spo2, br = [], [], []
    for i in range(n):
        p = i / n
        if sleep:
            bpm.append(0); spo2.append(0); br.append(hum + random.gauss(0, 0.3)); continue
        if label == "Normal_Active":
            hr, rate, amp = 78 + base, 14, 3
        elif label == "Acute_Panic":
            hr, rate, amp = 112 + base, 26, 8
        else:  # Recovery: turun bertahap
            hr, rate, amp = 108 - 28 * p + base, 22 - 12 * p, 7 - 3 * p
        phase += 2 * math.pi * rate / 60 / HZ
        bpm.append(round(hr + random.gauss(0, 4)))
        spo2.append(round(min(100, random.gauss(97.5, 0.8))))
        br.append(hum + 8 + amp * math.sin(phase) + random.gauss(0, 1))
    for i in range(n):
        bd = round(bpm[i] - bpm[i - LAG_BPM], 1) if (not sleep and i >= LAG_BPM) else 0
        w = br[max(0, i - WIN_BR + 1): i + 1]
        bh = 0 if sleep else round(max(w) - min(w), 2)
        yield [i * 1000 // HZ, bpm[i], spo2[i], bd, bh,
               round(temp + random.gauss(0, 0.15), 2), round(hum + random.gauss(0, 0.5), 2)]

if __name__ == "__main__":
    random.seed(42)
    root = Path(__file__).resolve().parent.parent / "data_sim"
    for label in LABELS:
        for k in range(1, 7):
            split = "test" if k == 6 else "train"
            d = root / split / label
            d.mkdir(parents=True, exist_ok=True)
            with open(d / f"SIM_{label}_{split.upper()}_{k:02d}.csv", "w", newline="") as f:
                w = csv.writer(f); w.writerow(COLS); w.writerows(session(label))
    print("Selesai:", root)
