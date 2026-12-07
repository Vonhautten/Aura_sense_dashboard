import os, time
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

from data_source import LABELS, LOG_DIR, MqttSource, list_days, load_day, simulate
from llm import ask, build_context

load_dotenv()
st.set_page_config(page_title="AURA-Sense", layout="wide")

ACTION = {  # tampilan saja; aktuator fisik dikendalikan ESP32
    "Normal_Active": ("🟢", "Kondisi aktif normal."),
    "Acute_Panic": ("🔴", "Panduan napas 4-7-8: tarik 4 dtk, tahan 7 dtk, hembuskan 8 dtk."),
    "Recovery": ("🟡", "Fase pemulihan. Lanjutkan napas pelan."),
    "Sleep_Optimal": ("🔵", "Lingkungan tidur nyaman."),
    "Sleep_Risk_Env": ("🟠", "Periksa suhu, kelembapan, dan cahaya kamar."),
}


@st.cache_resource
def mqtt_source(host, port, topic):
    return MqttSource(host, port, topic)


st.title("AURA-Sense")
mode = st.sidebar.radio("Sumber data", ["Simulasi", "MQTT (ESP32)"])
if mode == "Simulasi":
    scenario = st.sidebar.selectbox("Skenario", LABELS)
    st.warning("MODE SIMULASI: data dan label berasal dari skenario, bukan sensor atau model.")
else:
    host = st.sidebar.text_input("Broker", os.getenv("MQTT_HOST", "broker.hivemq.com"))
    port = st.sidebar.number_input("Port", value=int(os.getenv("MQTT_PORT", 1883)))
    topic = st.sidebar.text_input("Topic", os.getenv("MQTT_TOPIC", "aura-sense/ganti-nama-unik/data"))

# riwayat dipisah per mode agar data simulasi tidak tercampur dengan data ESP32
if st.session_state.get("mode") != mode:
    st.session_state.update(mode=mode, sim=[], i=0, answer="")
if st.sidebar.button("Hapus riwayat simulasi"):
    st.session_state.sim = []


def rows():
    if mode == "Simulasi":
        return st.session_state.sim
    return mqtt_source(host, int(port), topic).snapshot()


@st.fragment(run_every=1)
def live():
    if mode == "Simulasi":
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
    if last["data_source"] != "hardware":
        st.warning(f"Sumber data: {last['data_source'] or 'tidak diketahui'}, bukan hardware.")

    label = last["ai_prediction"]
    icon, text = ACTION.get(label, ("⚪", "Prediksi tidak tersedia."))
    conf = last["ai_confidence"]
    head = "Skenario" if mode == "Simulasi" else "Prediksi model"
    st.subheader(f"{icon} {head}: {label or '-'}" + (f" ({conf:.0%})" if conf is not None else ""))
    st.write(text)

    worn = last["wristband_worn"]
    c = st.columns(7)
    c[0].metric("BPM", f"{last['bpm']:.0f}" if worn else "-")
    c[1].metric("SpO2 (%)", f"{last['spo2']:.0f}" if worn else "-")
    c[2].metric("Kelembapan napas (%)", f"{last['breath_hum']:.1f}")
    c[3].metric("Suhu kamar (°C)", f"{last['room_temp']:.1f}")
    c[4].metric("Kelembapan kamar (%)", f"{last['room_hum']:.1f}")
    c[5].metric("Jarak (cm)", f"{last['distance_cm']:.1f}", last["distance_status"] or None, delta_color="off")
    c[6].metric("Gelang", "Dipakai" if worn else "Dilepas", last["mode"] or None, delta_color="off")

    df["waktu"] = [time.strftime("%H:%M:%S", time.localtime(t)) for t in df["time"]]
    charts(df, "live")
    st.download_button("Unduh data sesi ini (CSV)", df.to_csv(index=False), "sesi.csv", key="dl",
                       on_click="ignore")


def charts(df, key):
    spec = [("Biometrik", ["bpm", "spo2"]), ("Napas dan kamar", ["breath_hum", "room_temp", "room_hum"]),
            ("Jarak pengguna (cm)", ["distance_cm"])]
    for col, (title, ys) in zip(st.columns(3), spec):
        col.plotly_chart(px.line(df, x="waktu", y=ys, title=title), key=f"{key}-{title}")


@st.fragment
def history():
    st.button("Muat ulang riwayat", key="reload")
    days = list_days()
    if not days:
        st.info("Belum ada riwayat. Riwayat tersimpan otomatis di folder logs/ saat data MQTT masuk "
                "(mode Simulasi tidak disimpan).")
        return
    day = st.selectbox("Tanggal", days, format_func=lambda d: d.strftime("%d %B %Y"))
    df = load_day(day)
    c = st.columns(3)
    c[0].metric("Jumlah pembacaan", len(df))
    c[1].metric("Pertama", df["waktu"].iloc[0])
    c[2].metric("Terakhir", df["waktu"].iloc[-1])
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
    "Sleep Advisor": "Evaluasi lingkungan tidur dari data ini dan beri saran tindakan.",
    "Grounding Coach": "Ringkas episode panik pada data ini (jika ada) dan pandu latihan grounding.",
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
        st.session_state.answer = f"**{question}**\n\n" + ask(question, build_context(ctx_df, source))
if st.session_state.get("answer"):
    st.markdown(st.session_state.answer)
