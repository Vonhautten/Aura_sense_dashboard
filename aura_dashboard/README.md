# AURA-Sense Dashboard (v2)

## Jalankan (PowerShell, di folder ini)
    py -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    copy .env.example .env          # isi GEMINI_API_KEY dan MQTT_TOPIC
    python -m streamlit run app.py

## Riwayat harian permanen
Setiap payload MQTT yang valid disimpan ke `logs/YYYY-MM-DD.csv` (file baru otomatis tiap hari,
tergantung jam komputer). Data tetap ada setelah dashboard ditutup. Tab "Riwayat harian" membaca
file itu. Mode Simulasi tidak disimpan. Dashboard harus menyala agar data tercatat.
Folder logs/ berisi data pribadi: jangan di-commit atau dibagikan (cadangkan sendiri).

## Payload dari ESP32 (nilai ASLI, publish tanpa retain)
    {"device_id":"aura-001","mode":"active","data_source":"hardware","bpm":78,"spo2":98,
     "breath_hum":61.2,"room_temp":26.4,"room_hum":58.0,"distance_cm":35.2,
     "distance_status":"OPTIMAL","wristband_worn":true,
     "ai_prediction":"Normal_Active","ai_confidence":0.93}
Wajib: bpm, spo2, breath_hum, room_temp, room_hum, distance_cm, wristband_worn (true/false, bukan teks).
Ultrasonik hanya ke dashboard, tidak masuk input model.

## Uji tanpa ESP32 (terminal kedua)
    python fake_esp.py Acute_Panic
