# AURA-Sense Dashboard (V3, kontak jari)

Selaras dengan proposal `SIC8_AURA-Sense_Revisi_Kontak_Jari.docx` dan firmware `AURA_Sense_Final.ino`.
Dashboard hanya menampilkan; prediksi, handler 10 detik, dan aktuator dijalankan firmware ESP32.

## Jalankan (PowerShell, di folder ini)
    py -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    copy .env.example .env          # isi GEMINI_API_KEY dan MQTT_TOPIC (nama unik!)
    python -m streamlit run app.py

## Perubahan dari v2
- 3 kelas (Normal_Active, Acute_Panic, Recovery); kelas Sleep, ultrasonik, dan suhu/kelembapan kamar dihapus.
- Kontak jari menggantikan gelang. Dashboard menerima `finger_contact` atau `wristband_worn` (yang dikirim firmware saat ini).
- Status handler firmware ditampilkan: NO_CONTACT, WARMING_UP, NORMAL, PENDING_PANIC, CONFIRMED_PANIC, DOUBTFUL_PANIC.
- Panduan napas mengikuti firmware: tarik 4 dtk, tahan 4 dtk, hembuskan 6 dtk.
- Riwayat disimpan di `logs_v3/` (skema baru; folder `logs/` lama tidak disentuh). Keduanya jangan di-commit.
- Banner peringatan selama `MODEL_STATUS=demo` di `.env`. Ubah ke `real` hanya setelah model dilatih dari data asli.

## Payload dari ESP32 (publish tanpa retain)
Wajib: `bpm`, `spo2`, `breath_hum`, `finger_contact` (atau `wristband_worn`), keduanya boolean `true/false`.
Opsional: `handler_status`, `ai_prediction`, `ai_confidence`, `device_id`, `data_source`, `room_temp` (disimpan sebagai `bme_temp`).
Kunci lain dari firmware (`mode`, `room_hum`, `distance_cm`, `distance_status`) diabaikan.
`bpm`/`spo2` bernilai 0 berarti tanpa sinyal valid dan ditampilkan sebagai "-".

## Uji tanpa ESP32 (terminal kedua)
    python fake_esp.py Acute_Panic      # atau Normal_Active, Recovery, NO_CONTACT
Format payload sama persis dengan firmware. Ditandai `data_source=simulation` agar tidak tertukar dengan hardware.

## Privasi
Data BPM dan SpO2 adalah data biometrik. Broker publik HiveMQ bisa dibaca siapa pun yang tahu topic-nya.
Pakai topic yang unik dan sulit ditebak, atau Mosquitto lokal.
