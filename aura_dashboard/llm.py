"""Gemini: Sleep Advisor dan Grounding Coach. Dashboard tetap jalan tanpa modul ini."""
import os
import re
import time

SYSTEM = """Kamu asisten wellness AURA-Sense. Jawab dalam Bahasa Indonesia, singkat dan tenang.
Gunakan HANYA angka dan label pada KONTEKS. Jangan mengarang nilai sensor atau confidence.
Jika data tidak ada, katakan tidak tersedia. Jika sumber data simulasi, sebutkan itu.
light_raw adalah nilai ADC mentah, bukan lux. bpm dan spo2 bernilai 0 berarti gelang dilepas.
Batasi jawaban maksimal 5 kalimat. Kamu bukan alat medis dan tidak mendiagnosis.
Jika ada sesak berat, nyeri dada, atau pingsan, sarankan segera mencari bantuan medis."""

MAX_ATTEMPTS = 2
OUT_OF_SCOPE = (
    "Pertanyaan di luar cakupan AURA-Sense. Saya hanya dapat membantu tentang "
    "tidur, kondisi lingkungan kamar, data sensor, napas, atau panduan grounding."
)
SCOPE_TERMS = (
    "tidur", "sleep", "istirahat", "kamar", "suhu", "kelembap", "kelembab",
    "cahaya", "light", "sensor", "simulasi", "esp32", "mqtt", "bpm", "spo2",
    "oksigen", "jantung", "denyut", "napas", "pernapasan", "breath", "panik",
    "panic", "grounding", "cemas", "kecemasan", "anxiety", "relaks", "tenang",
    "stres", "stress", "wellness", "meditasi",
)


def is_in_scope(question):
    normalized = question.casefold()
    return any(re.search(rf"\b{re.escape(term)}", normalized) for term in SCOPE_TERMS)


def build_context(df, source):
    if df.empty:
        return "Tidak ada data sensor."
    last = df.iloc[-1]
    cols = ["bpm", "spo2", "breath_hum", "room_temp", "room_hum", "light_raw"]
    secs = last["time"] - df.iloc[0]["time"]
    return "\n".join([
        f"Sumber data: {source}",
        f"Rentang data: {secs:.0f} detik, {len(df)} pembacaan",
        f"Pembacaan terakhir: { {c: round(float(last[c]), 1) for c in cols} }",
        f"Label terakhir: {last['ai_prediction'] or 'tidak tersedia'}",
        f"Confidence terakhir: {'tidak tersedia' if last['ai_confidence'] != last['ai_confidence'] or last['ai_confidence'] is None else round(float(last['ai_confidence']), 2)}",
        "Statistik (min/rata-rata/max):",
        df[cols].agg(["min", "mean", "max"]).round(1).to_string(),
        f"Jumlah pembacaan per label: {df['ai_prediction'].value_counts().to_dict()}",
    ])


def ask(question, context):
    if not is_in_scope(question):
        return OUT_OF_SCOPE

    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return "GEMINI_API_KEY belum diisi di file .env."
    try:
        from google import genai
        from google.genai import errors

        client = genai.Client(api_key=key)
        for attempt in range(MAX_ATTEMPTS):
            try:
                r = client.models.generate_content(
                    model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
                    contents=f"KONTEKS:\n{context}\n\nPERTANYAAN:\n{question}",
                    config={"system_instruction": SYSTEM, "max_output_tokens": 220},
                )
                return r.text or "Model tidak memberikan jawaban."
            except errors.APIError as e:
                if e.code != 503 or attempt == MAX_ATTEMPTS - 1:
                    if e.code == 503:
                        return f"Gemini masih sibuk. Coba lagi sebentar lagi. ({e})"
                    return f"Gemini tidak tersedia: {e}"
                time.sleep(2 ** attempt)
    except Exception as e:
        return f"Gemini tidak tersedia: {e}"
