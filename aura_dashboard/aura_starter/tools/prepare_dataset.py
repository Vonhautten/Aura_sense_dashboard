"""Ubah CSV mentah ESP32 (15 kolom) menjadi CSV siap upload Edge Impulse.

Pakai:  python tools/prepare_dataset.py <folder_mentah> [folder_keluar]
Aturan:
- Label diambil dari kolom `label` (bukan dari nama folder), dicek terhadap 5 kelas.
- File sintetis (subject SYN_*/scenario SYNTHETIC*) TIDAK dicampur: ditulis ke keluar/demo_sintetis.
- Baris warm-up 30 detik pertama dibuang (bpm_delta butuh riwayat 30 detik).
- Baris gelang dipakai tapi ppg_valid=0 dibuang (BPM kosong).
- bpm_delta = bpm - bpm 30 detik lalu; breath_hum_delta = max-min breath_hum 5 detik terakhir;
  keduanya 0 saat gelang dilepas (contact=0).
- Hasil diskalakan (pembagi sama dengan firmware) dan timestamp dibuat 0,500,1000,...
- Sesi terakhir tiap kelas (jika >=2 sesi asli) jadi Testing; sisanya Training.
- Laporan kualitas ditulis ke keluar/laporan_kualitas.csv (untuk bagian Dataset di laporan)."""
import sys
from pathlib import Path
import pandas as pd

LABELS = ["Normal_Active", "Acute_Panic", "Recovery", "Sleep_Optimal", "Sleep_Risk_Env"]
SCALE = {"bpm": 200, "spo2": 100, "bpm_delta": 50, "breath_hum_delta": 30, "room_temp": 50, "room_hum": 100}
OUT_COLS = ["timestamp", "bpm", "spo2", "bpm_delta", "breath_hum_delta", "room_temp", "room_hum"]
HZ = 2
src = Path(sys.argv[1]); dst = Path(sys.argv[2] if len(sys.argv) > 2 else "data/prepared")
sessions, report = [], []

for p in sorted(src.rglob("*.csv")):
    d = pd.read_csv(p)
    label = str(d["label"].iloc[0])
    synthetic = str(d["subject"].iloc[0]).startswith("SYN") or "SYNTHETIC" in str(d["scenario"].iloc[0])
    if label not in LABELS:
        print(f"LEWATI {p.name}: label '{label}' bukan salah satu dari {LABELS}"); continue
    n0 = len(d)
    gaps = int((d["timestamp"].diff() > 1000).sum())
    worn = d["contact"] == 1
    bad = worn & ((d["ppg_valid"] == 0) | d["bpm"].isna())
    clip = int((d["ir_raw"] >= 262143).sum())
    lowspo2 = int((worn & (d["spo2"] < 90)).sum())
    d["bpm"] = d["bpm"].where(worn, 0).fillna(0); d["spo2"] = d["spo2"].where(worn, 0).fillna(0)
    d["bpm_delta"] = (d["bpm"] - d["bpm"].shift(30 * HZ)).where(worn).fillna(0).round(1)
    d["breath_hum_delta"] = (d["breath_hum"].rolling(5 * HZ, min_periods=1).max()
                             - d["breath_hum"].rolling(5 * HZ, min_periods=1).min()).where(worn, 0).round(2)
    d = d.iloc[30 * HZ:][~bad.iloc[30 * HZ:]].reset_index(drop=True)
    for k, s in SCALE.items():
        d[k] = (d[k] / s).round(5)
    d["timestamp"] = range(0, len(d) * 500, 500)
    sessions.append((p.name, label, synthetic, d[OUT_COLS]))
    report.append(dict(file=p.name, label=label, asli=not synthetic, baris_mentah=n0, baris_dipakai=len(d),
                       ppg_tidak_valid=int(bad.sum()), ir_clipping=clip, spo2_di_bawah_90=lowspo2,
                       gap_waktu_lebih_1s=gaps, suhu_ruang_rata2=round(float(d["room_temp"].mean() * 50), 1),
                       kelembapan_rata2=round(float(d["room_hum"].mean() * 100), 1)))

for sub in ("real", "demo_sintetis"):
    group = [s for s in sessions if s[2] == (sub == "demo_sintetis")]
    for label in LABELS:
        mine = [s for s in group if s[1] == label]
        for i, (name, _, _, df) in enumerate(mine):
            split = "test" if (sub == "real" and len(mine) >= 2 and i == len(mine) - 1) else "train"
            out = dst / sub / split / label / (Path(name).stem.replace("(", "").replace(")", "") + ".csv")
            out.parent.mkdir(parents=True, exist_ok=True); df.to_csv(out, index=False)
dst.mkdir(parents=True, exist_ok=True)
rep = pd.DataFrame(report); rep.to_csv(dst / "laporan_kualitas.csv", index=False)
print(rep.to_string(index=False))
real = rep[rep.asli]
print("\nSESI ASLI per kelas (target 6 sesi x 5 menit):")
for l in LABELS:
    print(f"  {l:15s} {int((real.label == l).sum())}/6 sesi, {int(real[real.label == l].baris_dipakai.sum())} baris")
print("Hasil di:", dst)
