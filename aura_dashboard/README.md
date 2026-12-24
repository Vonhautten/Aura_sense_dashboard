# AURA-Sense Dashboard (V3, kontak jari)

Selaras dengan proposal `SIC8_AURA-Sense_Revisi_Kontak_Jari.docx` dan firmware `AURA_Sense_Final.ino`.
Dashboard hanya menampilkan; prediksi, handler 10 detik, dan aktuator dijalankan firmware ESP32.

## Notifikasi Telegram melalui FastAPI

Di **Pengaturan → Notifikasi Telegram**, isi URL FastAPI, ID perangkat, dan token akses yang sama dengan aplikasi mobile. Dashboard memanggil API Trusted Contacts untuk memuat kontak, membuat/mengirim ulang tautan pairing Telegram, mencabut akses, dan mengirim pesan uji setelah konfirmasi eksplisit. Pesan uji hanya meminta backend mengantrekan pengiriman; dashboard tidak mengklaim pesan telah terkirim atau dibaca.

Backend harus menyediakan route Trusted Contacts sesuai kontrak di `../docs/API.md` (`GET/POST /v1/trusted-contacts`, `POST /v1/trusted-contacts/{id}/invitation` dan `/test`, serta `DELETE /v1/trusted-contacts/{id}`) dan mengelola bot Telegram beserta tokennya di sisi server. Respons undangan perlu memuat `invitation_url` atau `invite_url`; `expires_at` ditampilkan bila tersedia. Token akses perangkat hanya disimpan di sesi Streamlit saat sesi browser berlangsung; jangan memasukkannya ke `.env`, log, atau repositori. Gunakan HTTPS untuk backend non-lokal. Pengaturan ini tidak mengaktifkan eskalasi otomatis, SOS, maupun notifikasi latar belakang.

## Jalankan (PowerShell, di folder ini)
    py -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    copy .env.example .env          # isi GEMINI_API_KEY dan MQTT_TOPIC (nama unik!)
    python -m streamlit run app.py

Buka http://localhost:8501. Dashboard menggunakan desain AURA-Sense Mobile dengan menu Home, Monitor, Rebalance, dan Insights. Tema gelap adalah tema awal; tema terang dan sumber data dapat dipilih melalui Pengaturan.

## Perubahan dari v2
- 3 kelas (Normal_Active, Acute_Panic, Recovery); kelas Sleep, ultrasonik, dan suhu/kelembapan kamar dihapus.
- Kontak jari menggantikan gelang. Dashboard menerima `finger_contact` atau `wristband_worn` (yang dikirim firmware saat ini).
- Status handler firmware ditampilkan: NO_CONTACT, WARMING_UP, NORMAL, PENDING_PANIC, CONFIRMED_PANIC, DOUBTFUL_PANIC.
- Panduan visual Rebalance mengikuti PRD mobile: tarik 4 dtk dan embuskan 6 dtk. Panduan dapat dimulai, dijeda, dan dihentikan; fase motor firmware berjalan mandiri.
- Monitor dapat merekam sesi lokal sementara dan mengekspor CSV. Insights juga menampilkan riwayat harian MQTT yang tersimpan.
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
