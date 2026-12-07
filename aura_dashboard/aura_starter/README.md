# AURA-Sense Starter (v2, tanpa LDR)

CSV: timestamp,bpm,spo2,bpm_delta,breath_hum_delta,room_temp,room_hum
- bpm_delta = bpm sekarang - bpm 30 detik lalu (0 selama 30 detik pertama)
- breath_hum_delta = max - min breath_hum dalam 5 detik terakhir
- keduanya 0 saat gelang dilepas. Jarak ultrasonik TIDAK masuk model.

1. `python tools/generate_sim.py`  (data simulasi di data_sim/)
2. `python tools/scale_csv.py`     (hasil di data_sim_scaled/)
3. Edge Impulse: project BARU, upload data_sim_scaled (train -> Training, test -> Testing, Enter label).
4. Impulse: Time series, 6 axes, 2 Hz, window 20000 ms, increase 10000 ms, Flatten + Classification.
5. Training: 100 cycles, learning rate 0.005, layer 20 dan 10.
6. Data asli: `python tools/capture_serial.py --port COM5 --label Normal_Active --minutes 5`
   lalu `python tools/scale_csv.py data/raw data/scaled`.
Data simulasi hanya untuk latihan; jangan dicampur dengan data asli.
