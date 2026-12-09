import os, time
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

from data_source import LABELS, LOG_DIR, MqttSource, list_days, load_day, simulate
from llm import ask, build_context

load_dotenv()
st.set_page_config(page_title="AURA-Sense", layout="wide")
MODEL_STATUS = os.getenv("MODEL_STATUS", "demo").lower()

# tampilan saja; keputusan dan aktuator fisik dikendalikan firmware ESP32
STATUS_VIEW = {
    "NO_CONTACT": ("⚪", "Jari belum menempel", "Tempelkan ujung jari pada sensor MAX30102. Prediksi ditangguhkan."),
    "WARMING_UP": ("🟡", "Kalibrasi", "Mengumpulkan data awal (sekitar 50 detik sejak kontak stabil). Jaga jari tetap diam."),
    "PENDING_PANIC": ("🟡", "Memvalidasi kandidat panik", "Model menduga panik. Handler mengamati 10 detik sebelum memberi panduan."),
    "CONFIRMED_PANIC": ("🔴", "Panik terkonfirmasi",
                        "Ikuti panduan napas: tarik 4 dtk, tahan 4 dtk, hembuskan 6 dtk. Tetap tempelkan jari."),
    "DOUBTFUL_PANIC": ("🟠", "Meragukan", "Model menduga panik, tetapi BPM datar atau turun. Terus dipantau."),
}
LABEL_VIEW = {"Normal_Active": ("🟢", "Kondisi aktif normal."),
              "Recovery": ("🔵", "Fase pemulihan. Lanjutkan napas pelan.")}


def describe(last):
    s = last["handler_status"]
    if s in STATUS_VIEW:
        return STATUS_VIEW[s]
    if s == "NORMAL":
        lab = last["ai_prediction"]
        icon, text = LABEL_VIEW.get(lab, ("⚪", "Menunggu prediksi model."))
        return icon, lab or "Memantau", text
    return "⚪", "Status tidak dikenal", "Firmware mengirim status yang tidak dikenali dashboard."


@st.cache_resource
def mqtt_source(host, port, topic):
    return MqttSource(host, port, topic)


st.title("AURA-Sense")
st.caption("Prototipe pendamping untuk pola fisiologis yang menyerupai gejala panik. Bukan alat diagnosis medis.")
mode = st.sidebar.radio("Sumber data", ["Simulasi", "MQTT (ESP32)"])
if mode == "Simulasi":
    scenario = st.sidebar.selectbox("Skenario", LABELS)
    st.warning("MODE SIMULASI: data, label, dan status berasal dari skenario, bukan sensor atau model.")
else:
    host = st.sidebar.text_input("Broker", os.getenv("MQTT_HOST", "broker.hivemq.com"))
    port = st.sidebar.number_input("Port", value=int(os.getenv("MQTT_PORT", 1883)))
    topic = st.sidebar.text_input("Topic", os.getenv("MQTT_TOPIC", "aura-sense/ganti-nama-unik/data"))
    if MODEL_STATUS != "real":
        st.warning("Model di ESP32 masih dilatih dari data DEMO/sintetis. Prediksi belum mewakili data asli. "
                   "Ubah MODEL_STATUS=real di .env setelah model dilatih dari data asli.")

# riwayat dipisah per sumber agar data simulasi tidak tercampur dengan data ESP32
src_key = f"sim:{scenario}" if mode == "Simulasi" else "mqtt"
if st.session_state.get("src_key") != src_key:
    st.session_state.update(src_key=src_key, sim=[], i=0, answer="")
if st.sidebar.button("Hapus riwayat simulasi"):
    st.session_state.update(sim=[], i=0)


def rows():
    if mode == "Simulasi":
        return st.session_state.sim
    return mqtt_source(host, int(port), topic).snapshot()


def charts(df, key):
    df = df.assign(bpm=df["bpm"].where(df["bpm"] > 0), spo2=df["spo2"].where(df["spo2"] > 0))  # 0 = tanpa sinyal
    spec = [("Biometrik", ["bpm", "spo2"]), ("Kelembapan napas (%)", ["breath_hum"])]
    for col, (title, ys) in zip(st.columns(2), spec):
        col.plotly_chart(px.line(df, x="waktu", y=ys, title=title), key=f"{key}-{title}")


@st.fragment(run_every=1)
def live():
    sim = mode == "Simulasi"
    if sim:
        st.session_state.i += 1
        d = simulate(scenario, st.session_state.i)
        d["time"] = time.time()
        st.session_state.sim = (st.session_state.sim + [d])[-600:]
    else:
        src = mqtt_source(host, int(port), topic)
        st.caption(("Broker terhubung" if src.connected else "Broker belum terhubung")
                   + f" · payload ditolak: {src.bad} · tersimpan ke riwayat: {src.saved}"
                   + (f" · GAGAL MENYIMPAN: {src.log_error}" if src.log_error else ""))
    data = rows()
    if not data:
        st.info("Menunggu data dari ESP32...")
        return
    df = pd.DataFrame(data)
    last = data[-1]
    age = time.time() - last["time"]
    if age > 10:
        st.error(f"Data terakhir {age:.0f} detik lalu. Nilai di bawah bukan kondisi saat ini.")
    if not sim and last["data_source"] != "hardware":
        st.warning(f"Sumber data: {last['data_source'] or 'tidak diketahui'}, bukan hardware.")

    icon, title, text = describe(last)
    st.subheader(f"{icon} {'Skenario' if sim else 'Status'}: {title}")
    st.write(text)

    has_signal = last["bpm"] > 0
    conf = last["ai_confidence"]
    c = st.columns(6)
    c[0].metric("BPM", f"{last['bpm']:.0f}" if has_signal else "-")
    c[1].metric("SpO2 (%)", f"{last['spo2']:.0f}" if has_signal else "-")
    c[2].metric("Kelembapan napas (%)", f"{last['breath_hum']:.1f}")
    c[3].metric("Kontak jari", "Ya" if last["finger_contact"] else "Tidak")
    c[4].metric("Label skenario" if sim else "Prediksi model", last["ai_prediction"] or "-",
                f"{conf:.0%}" if conf is not None else None, delta_color="off")
    c[5].metric("Status handler", last["handler_status"])

    df["waktu"] = [time.strftime("%H:%M:%S", time.localtime(t)) for t in df["time"]]
    charts(df, "live")
    st.download_button("Unduh data sesi ini (CSV)", df.to_csv(index=False), "sesi.csv", key="dl",
                       on_click="ignore")


@st.fragment
def history():
    st.button("Muat ulang riwayat", key="reload")
    days = list_days()
    if not days:
        st.info("Belum ada riwayat. Riwayat tersimpan otomatis di folder logs_v3/ saat data MQTT masuk "
                "(mode Simulasi tidak disimpan).")
        return
    day = st.selectbox("Tanggal", days, format_func=lambda d: d.strftime("%d %B %Y"))
    df = load_day(day)
    c = st.columns(3)
    c[0].metric("Jumlah pembacaan", len(df))
    c[1].metric("Pertama", df["waktu"].iloc[0])
    c[2].metric("Terakhir", df["waktu"].iloc[-1])
    st.caption("Pembacaan per status handler: " + ", ".join(f"{k} {v}" for k, v in df["handler_status"].value_counts().items()))
    step = max(1, len(df) // 3000)  # batasi titik grafik, data tetap lengkap di file
    charts(df.iloc[::step], "hist")
    if step > 1:
        st.caption(f"Grafik menampilkan 1 dari tiap {step} pembacaan; unduhan berisi semua data.")
    st.dataframe(df.drop(columns=["time"]).tail(200), width="stretch")
    st.download_button("Unduh hari ini (CSV)", (LOG_DIR / f"{day:%Y-%m-%d}.csv").read_bytes(),
                       f"{day:%Y-%m-%d}.csv", key="dlh", on_click="ignore")


tab_live, tab_hist = st.tabs(["Live", "Riwayat harian"])
with tab_live:
    live()
with tab_hist:
    history()

st.divider()
st.header("Asisten AI (Gemini)")
presets = {
    "Grounding Coach": "Ringkas episode panik pada data ini (jika ada) dan pandu latihan grounding.",
    "Ringkasan Sesi": "Ringkas sesi ini: lama tiap status, rentang BPM dan SpO2, dan hal yang perlu diperhatikan.",
}
cols = st.columns(2)
question = None
for col, (name, q) in zip(cols, presets.items()):
    if col.button(name, width="stretch"):
        question = q
ai_src = st.radio("Data untuk AI", ["Live (sesi ini)", "Riwayat harian"], horizontal=True)
ai_day = st.selectbox("Tanggal riwayat", list_days() or [None], key="aiday") if ai_src == "Riwayat harian" else None
typed = st.chat_input("Tanya tentang kondisi saat ini")
question = typed or question
if question:
    if ai_day:
        ctx_df, source = load_day(ai_day), f"riwayat tersimpan {ai_day:%Y-%m-%d}"
    else:
        ctx_df, source = pd.DataFrame(rows()), "SIMULASI" if mode == "Simulasi" else "sensor ESP32 via MQTT"
    with st.spinner("Menyusun jawaban..."):
        st.session_state.answer = f"**{question}**\n\n" + ask(question, build_context(ctx_df, source, MODEL_STATUS))
if st.session_state.get("answer"):
    st.markdown(st.session_state.answer)
