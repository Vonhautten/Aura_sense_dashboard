"""Gemini: Sleep Advisor dan Grounding Coach. Dashboard tetap jalan tanpa modul ini."""
import os
import pandas as pd

SYSTEM = """Kamu asisten wellness AURA-Sense. Jawab dalam Bahasa Indonesia, singkat dan tenang.
Gunakan HANYA angka dan label pada KONTEKS. Jangan mengarang nilai sensor atau confidence.
Jika data tidak ada, katakan tidak tersedia. Jika sumber data simulasi, sebutkan itu.
bpm dan spo2 bernilai 0 berarti gelang dilepas. distance_cm adalah jarak pengguna dari sensor
ultrasonik dan distance_status berasal dari firmware; keduanya tidak dipakai model prediksi, jangan
menafsirkan artinya di luar yang tertulis. Kamu bukan alat medis dan tidak mendiagnosis.
Jika ada sesak berat, nyeri dada, atau pingsan, sarankan segera mencari bantuan medis."""

COLS = ["bpm", "spo2", "breath_hum", "room_temp", "room_hum", "distance_cm"]


def build_context(df, source):
    if df.empty:
        return "Tidak ada data sensor."
    last = df.iloc[-1]
    secs = last["time"] - df.iloc[0]["time"]
    lab = last["ai_prediction"] if not pd.isna(last["ai_prediction"]) else None
    conf = last["ai_confidence"]
    conf = "tidak tersedia" if pd.isna(conf) else round(float(conf), 2)
    return "\n".join([
        f"Sumber data: {source}",
        f"Rentang data: {secs:.0f} detik, {len(df)} pembacaan",
        f"Pembacaan terakhir: { {c: round(float(last[c]), 1) for c in COLS} }",
        f"Mode: {last.get('mode', 'tidak tersedia')}, gelang dipakai: {bool(last['wristband_worn'])}, "
        f"status jarak: {last.get('distance_status', 'tidak tersedia')}",
        f"Label terakhir: {lab or 'tidak tersedia'}",
        f"Confidence terakhir: {conf}",
        "Statistik (min/rata-rata/max):",
        df[COLS].agg(["min", "mean", "max"]).round(1).to_string(),
        f"Jumlah pembacaan per label: {df['ai_prediction'].value_counts().to_dict()}",
    ])


def ask(question, context):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return "GEMINI_API_KEY belum diisi di file .env."
    try:
        from google import genai
        client = genai.Client(api_key=key)
        r = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-flash-latest"),
            contents=f"KONTEKS:\n{context}\n\nPERTANYAAN:\n{question}",
            config={"system_instruction": SYSTEM},
        )
        return r.text or "Model tidak memberikan jawaban."
    except Exception as e:
        return f"Gemini tidak tersedia: {e}"
