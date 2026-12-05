# AURA-Sense Starter

1. `python tools/generate_sim.py` (data simulasi sudah disertakan di data_sim/)
2. Edge Impulse > Data acquisition > Upload data, per folder label.
   data_sim/train/* -> Training, data_sim/test/* -> Testing. Pilih "Enter label".
3. Create impulse: Time series, 2 Hz, window 20000 ms, increase 10000 ms, Flatten + Classification.
4. Saat ESP32 siap: `pip install pyserial`, lalu
   `python tools/capture_serial.py --port COM5 --label Normal_Active --minutes 5`

Data simulasi hanya untuk latihan. Buat project Edge Impulse baru untuk data asli.
