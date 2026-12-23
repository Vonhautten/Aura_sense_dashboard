"""Gemini: Grounding Coach dan ringkasan sesi. Dashboard tetap jalan tanpa modul ini."""
import os
import pandas as pd

SYSTEM = """Kamu asisten wellness AURA-Sense. Jawab dalam Bahasa Indonesia, singkat dan tenang.
Gunakan HANYA angka dan label pada KONTEKS. Jangan mengarang nilai sensor atau confidence.
Jika data tidak ada, katakan tidak tersedia. Jika sumber data simulasi, sebutkan itu.
Perangkat dipantau lewat kontak ujung jari pada sensor MAX30102. bpm dan spo2 bernilai 0 berarti
tidak ada sinyal valid (jari belum menempel atau sedang kalibrasi), bukan nilai tubuh yang sebenarnya.
Label model hanya Normal_Active, Acute_Panic, Recovery. Status handler: NO_CONTACT, WARMING_UP, NORMAL,
PENDING_PANIC (validasi 10 detik), CONFIRMED_PANIC (panduan napas aktif), DOUBTFUL_PANIC (model menduga
panik tetapi BPM datar atau turun). Panduan visual Rebalance: tarik 4 detik dan embuskan 6 detik.
Panduan visual berjalan mandiri dan belum tersinkronisasi dengan fase motor perangkat.
Jika KONTEKS menyebut model masih DEMO, katakan bahwa prediksi belum mewakili data asli.
Kamu bukan alat medis dan tidak mendiagnosis. Aktivitas fisik juga menaikkan BPM, jadi jangan menyimpulkan
panik hanya dari angka. Jika ada sesak berat, nyeri dada, atau pingsan, sarankan segera mencari bantuan medis."""

COLS = ["bpm", "spo2", "breath_hum"]


def build_context(df, source, model_status="demo"):
    if df.empty:
        return "Tidak ada data sensor."
    last = df.iloc[-1]
    secs = last["time"] - df.iloc[0]["time"]
    lab = last["ai_prediction"] if not pd.isna(last["ai_prediction"]) else None
    conf = last["ai_confidence"]
    conf = "tidak tersedia" if pd.isna(conf) else round(float(conf), 2)
    st_ = df["handler_status"]
    episodes = int(((st_ == "CONFIRMED_PANIC") & (st_.shift() != "CONFIRMED_PANIC")).sum())
    valid = df[df["bpm"] > 0]
    stats = (valid[COLS].agg(["min", "mean", "max"]).round(1).to_string()
             if not valid.empty else "tidak ada pembacaan dengan sinyal valid")
    return "\n".join([
        f"Sumber data: {source}",
        f"Model di perangkat: {'DEMO (dilatih dari data sintetis)' if model_status != 'real' else 'dilatih dari data asli'}",
        f"Rentang data: {secs:.0f} detik, {len(df)} pembacaan (sekitar 1 per detik)",
        f"Pembacaan terakhir: { {c: round(float(last[c]), 1) for c in COLS} }",
        f"Kontak jari: {bool(last['finger_contact'])}, status handler terakhir: {last['handler_status']}",
        f"Label model terakhir: {lab or 'tidak tersedia'}, confidence terakhir: {conf}",
        "Statistik pembacaan bersinyal valid (min/rata-rata/max):",
        stats,
        f"Jumlah pembacaan per status handler: {st_.value_counts().to_dict()}",
        f"Jumlah pembacaan per label model: {df['ai_prediction'].value_counts().to_dict()}",
        f"Episode panik terkonfirmasi: {episodes}",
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
