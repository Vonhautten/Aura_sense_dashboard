# AURA-Sense Dashboard

## Jalankan (PowerShell, di folder ini)
    py -m venv .venv
    .venv\Scripts\Activate.ps1      # jika ditolak: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
    pip install -r requirements.txt
    copy .env.example .env          # isi GEMINI_API_KEY dan MQTT_TOPIC
    streamlit run app.py

## Uji mode MQTT tanpa ESP32 (terminal kedua)
    .venv\Scripts\Activate.ps1
    python fake_esp.py Acute_Panic

## Format payload dari ESP32 (nilai ASLI, belum diskalakan)
    {"bpm":78,"spo2":98,"breath_hum":61.2,"room_temp":26.4,"room_hum":58.0,
     "light_raw":1830,"ai_prediction":"Normal_Active","ai_confidence":0.93}

Penskalaan hanya untuk input model di ESP32.
Broker publik bisa dibaca siapa saja: pakai topic unik, jangan kirim identitas.
Jangan upload file .env.
