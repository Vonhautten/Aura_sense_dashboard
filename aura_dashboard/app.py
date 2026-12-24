import hashlib
import os
import time
from datetime import datetime
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

from backend_api import (
    BackendApiError,
    create_invitation,
    list_trusted_contacts,
    resend_invitation,
    revoke_contact,
    send_test_notification,
)
from data_source import LABELS, MqttSource, list_days, load_day, simulate
from design import METRICS, THEMES, detail_card, icon, metric_card, orb_image, page_title, stylesheet
from llm import ask, build_context
from rebalance import rebalance

load_dotenv()
st.set_page_config(page_title="AURA-Sense", page_icon="🌊", layout="wide", initial_sidebar_state="collapsed")
MODEL_STATUS = os.getenv("MODEL_STATUS", "demo").lower()
PAGES = ("Home", "Monitor", "Rebalance", "Insights")
PAGE_ICONS = ("home", "monitor_heart", "air", "insights")
SCENARIOS = {
    "Normal_Active": "Aktif normal",
    "Acute_Panic": "Pola terdeteksi",
    "Recovery": "Pemulihan",
    "NO_CONTACT": "Tanpa kontak",
    "DOUBTFUL_PANIC": "Hasil meragukan",
    "SILENCE": "Jeda data",
}
DEFAULTS = {
    "page": "Home", "nav": "Home", "theme": "Gelap", "mode": "Simulasi",
    "scenario": "Normal_Active", "sim": [], "i": 0, "sim_tick": 0.0,
    "host": os.getenv("MQTT_HOST", "broker.hivemq.com"),
    "port": int(os.getenv("MQTT_PORT", 1883)),
    "topic": os.getenv("MQTT_TOPIC", "aura-sense/ganti-nama-unik/data"),
    "active_session": None, "sessions": [], "answer": "",
    "backend_url": "", "backend_device_id": "", "backend_token": "",
    "backend_active_config": None, "backend_contacts": [], "backend_invitation": None,
    "backend_notice": None, "backend_action_error": None,
}
for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value
state = st.session_state
theme = state.theme
palette = THEMES[theme]
st.html(stylesheet(theme))


@st.cache_resource
def mqtt_source(host, port, topic):
    return MqttSource(host, port, topic)


def navigate(page):
    state.page = page
    state.nav = page if page in PAGES else None


def select_nav():
    state.page = state.nav


def disconnect_backend():
    state.backend_token = ""
    state.backend_active_config = None
    state.backend_contacts = []
    state.backend_invitation = None


def send_test_notification_for_contact(contact_id, consent_key):
    state.backend_notice = None
    state.backend_action_error = None
    try:
        if not state.get(consent_key):
            raise BackendApiError("Konfirmasi persetujuan sebelum mengirim pesan uji.")
        send_test_notification(*state.backend_active_config, contact_id)
        state.backend_notice = "Backend menerima permintaan uji. Ini bukan bukti pesan telah dibaca."
        try:
            state.backend_contacts = list_trusted_contacts(*state.backend_active_config)
        except BackendApiError as exc:
            state.backend_action_error = f"Permintaan uji diterima, tetapi daftar kontak gagal dimuat: {exc}"
    except BackendApiError as exc:
        state.backend_action_error = str(exc)
    finally:
        state[consent_key] = False


def source():
    if state.mode == "Simulasi":
        return None
    return mqtt_source(state.host, int(state.port), state.topic)


def rows():
    mqtt = source()
    if not mqtt:
        return state.sim
    data = mqtt.snapshot()
    if not data:
        return data
    last = data[-1]
    return [row for row in data if row.get("data_source") == last.get("data_source")
            and row.get("device_id") == last.get("device_id")]


def read_value(row, index):
    if row is None:
        return None
    value = row.get(METRICS[index][0])
    if value is None or pd.isna(value):
        return None
    if index < 2 and (not row.get("finger_contact") or row.get("handler_status") == "NO_CONTACT" or value <= 0):
        return None
    temp = row.get("bme_temp")
    if index == 2 and row.get("data_source") == "hardware" and value == 0 and (pd.isna(temp) or temp == 0):
        return None
    return value


def format_value(value, index):
    return "—" if value is None else f"{value:.0f}" if index == 0 else f"{value:.1f}"


def fresh(last):
    return last is not None and time.time() - last["time"] <= 10


def model_status(last):
    if state.mode == "Simulasi" or not last or last.get("data_source") != "hardware":
        return "demo"
    return "real" if MODEL_STATUS == "real" else "demo"


def describe(last, mqtt):
    """Match the mobile mood labels, signal quality and freshness rules."""
    neutral, primary, warning = palette["muted"], palette["primary"], palette["warning"]
    if last is not None and not fresh(last):
        return "Data tertunda", "Belum ada pembacaan baru selama lebih dari 10 detik.", neutral
    if mqtt is not None and not mqtt.connected:
        return "Koneksi terputus", "Menunggu koneksi ke broker perangkat.", neutral
    if last is None:
        return "Menunggu data", "Hasil akan muncul setelah perangkat mengirim data.", neutral
    handler = last["handler_status"]
    if not last["finger_contact"] or handler == "NO_CONTACT":
        return "Tempelkan jari", "Letakkan ujung jari di atas sensor, lalu jaga agar tetap diam.", neutral
    if handler == "WARMING_UP":
        estimate = "Simulasi sekitar 3 detik." if state.mode == "Simulasi" else "Sekitar 50 detik sejak kontak stabil."
        return "Kalibrasi sensor", f"Pertahankan posisi jari. Perangkat mengumpulkan data awal. {estimate}", primary
    if any(read_value(last, i) is None for i in range(3)):
        return "Sinyal belum lengkap", "Periksa kembali posisi jari dan pembacaan sensor.", neutral
    if handler == "PENDING_PANIC":
        return "Memeriksa pola", "Perangkat sedang memeriksa perubahan sinyal.", warning
    if handler == "CONFIRMED_PANIC":
        return "Panduan tersedia", "Prototipe mengenali perubahan pola. Kamu bisa mencoba panduan napas.", warning
    if handler == "DOUBTFUL_PANIC":
        return "Masih memantau", "Hasil sementara belum meyakinkan. Pengukuran berlanjut.", warning
    if handler == "NORMAL" and last["ai_prediction"] == "Normal_Active":
        return "Pemantauan aktif", "Perangkat membaca pola aktif normal.", primary
    if handler == "NORMAL" and last["ai_prediction"] == "Recovery":
        return "Fase pemulihan", "Model mengenali pola pemulihan.", palette["lavender"]
    return "Belum ada hasil", "Status atau prediksi belum dikenali.", neutral


def collect():
    if state.mode == "Simulasi" and time.time() - state.sim_tick >= .85:
        state.sim_tick = time.time()
        if state.scenario != "SILENCE":
            state.i += 1
            reading = simulate(state.scenario, state.i)
            reading["time"] = time.time()
            state.sim = (state.sim + [reading])[-600:]
    mqtt = source()
    data = mqtt.snapshot() if mqtt else state.sim
    session = state.active_session
    if session:
        for row in data:
            if (row["time"] > session["last_time"] and row.get("data_source") == session["source"]
                    and row.get("device_id") == session["device"]):
                session["readings"].append(row)
                session["last_time"] = row["time"]
        if len(session["readings"]) >= 3600:
            session["readings"] = session["readings"][:3600]
            finish_session()
    return rows() if mqtt else data


def start_session(last):
    state.active_session = {
        "started": time.time(), "ended": None, "last_time": time.time(),
        "source": last["data_source"], "device": last["device_id"], "readings": [],
        "model": model_status(last),
    }


def finish_session():
    session = state.active_session
    if session:
        session["ended"] = time.time()
        state.sessions = ([session] + state.sessions)[:12]
        state.active_session = None


def clock(timestamp):
    return time.strftime("%H:%M:%S", time.localtime(timestamp))


def duration(seconds):
    minutes, seconds = divmod(max(0, int(seconds)), 60)
    return f"{minutes:02d}:{seconds:02d}"


def flags(last, mqtt):
    actual = "simulation" if state.mode == "Simulasi" else last.get("data_source") if last else None
    label = "SIMULASI" if actual == "simulation" else "PERANGKAT" if actual == "hardware" or not last else "SUMBER TIDAK DIKENAL"
    color = palette["lavender"] if actual == "simulation" else palette["primary"]
    model = "MODEL TERVERIFIKASI" if model_status(last) == "real" else "MODEL DEMO"
    if last and not fresh(last):
        connection = "Data tertunda"
    elif mqtt and not mqtt.connected:
        connection = "Broker terputus"
    elif fresh(last):
        connection = "Terkini"
    else:
        connection = "Menunggu data"
    tone = palette["primary"] if connection == "Terkini" else palette["muted"]
    updated = f"{'Diperbarui' if fresh(last) else 'Terakhir diterima'} {clock(last['time'])}" if last else "Menunggu pembacaan pertama"
    st.html(f'<div class="aura-flags"><span class="aura-flag" style="color:{color}">{label}</span>'
            f'<span class="aura-flag" style="color:{palette["muted"]}">{model}</span>'
            f'<span class="aura-connection" style="color:{tone}"><span class="aura-dot"></span>{connection}</span>'
            f'<span class="aura-updated">{updated}</span></div>')


def status_details(last, mqtt):
    if last:
        contact = "Terhubung" if last["finger_contact"] and last["handler_status"] != "NO_CONTACT" else "Tanpa kontak"
        conf = last["ai_confidence"]
        confidence = f"{conf:.0%}" if conf is not None and pd.notna(conf) and 0 <= conf <= 1 else "—"
        prediction = last["ai_prediction"] if last["ai_prediction"] in LABELS else "—"
        handler = last["handler_status"]
    else:
        contact = prediction = confidence = handler = "—"
    pairs = [("Kontak jari", contact), ("Prediksi model", prediction),
             ("Confidence", confidence), ("Handler", handler)]
    if mqtt:
        pairs.extend([("Broker MQTT", "Terhubung" if mqtt.connected else "Terputus"),
                      ("Payload ditolak", str(mqtt.bad)), ("Tersimpan", str(mqtt.saved))])
    st.html(detail_card("Status pemantauan", pairs))
    if mqtt and mqtt.log_error:
        st.error(f"Gagal menyimpan riwayat: {mqtt.log_error}")


def home(last, mqtt):
    title, hint, tone = describe(last, mqtt)
    st.html(page_title("Home", "Ruang untuk memahami kondisi dan mengambil jeda."))
    hero, summary = st.columns([1.65, 1], gap="medium")
    with hero:
        device = SCENARIOS[state.scenario] if state.mode == "Simulasi" else (last.get("device_id") or "ESP32") if last else "ESP32"
        orb = orb_image(tone, theme == "Gelap")
        note = ""
        if last and last["handler_status"] == "CONFIRMED_PANIC" and title != "Panduan tersedia":
            note = '<div class="aura-status-note">Handler terakhir: CONFIRMED_PANIC. Status motor belum dapat dipastikan.</div>'
        st.html(f'<div class="aura-panel aura-hero"><div class="aura-hero-top">{icon("device", palette["muted"], size=16)}{escape(device)}</div>'
                f'<img class="aura-orb" src="{orb}" alt="AURA Orb"><h2>{escape(title)}</h2>'
                f'<p>{escape(hint)}</p>{note}</div>')
        first, second = st.columns(2)
        first.button("Buka Rebalance", icon=":material/air:", type="primary", width="stretch",
                     on_click=navigate, args=("Rebalance",))
        second.button("Lihat monitor", icon=":material/show_chart:", width="stretch",
                      on_click=navigate, args=("Monitor",))
    with summary:
        st.html('<div class="aura-section-title">Ringkasan sensor</div>')
        for i in range(3):
            value = read_value(last, i) if fresh(last) else None
            st.html(metric_card(i, format_value(value, i), theme, "Belum ada sinyal valid" if value is None else ""))
        st.caption("Estimasi SpO₂ dan kelembapan napas berasal dari sensor prototipe.")


def dataframe(data):
    df = pd.DataFrame(data)
    if not df.empty:
        df["waktu"] = df["time"].map(clock)
    return df


def charts(df, key, summary=False):
    cols = st.columns(3, gap="small")
    for i, (_, name, unit, symbol) in enumerate(METRICS):
        color = palette["colors"][i]
        with cols[i], st.container(border=True):
            values = [read_value(row, i) for row in df.to_dict("records")]
            valid = [v for v in values if v is not None]
            value = None
            if valid:
                value = sum(valid) / len(valid) if summary else values[-1] if fresh(df.iloc[-1].to_dict()) else None
            st.html(f'<div class="aura-chart-head">{icon(symbol, color, 20)}{name}</div>'
                    f'<div class="aura-chart-value" style="color:{color}">{format_value(value, i)}'
                    f'<span class="aura-unit">{unit}{" · rata-rata" if summary else ""}</span></div>')
            if not valid:
                st.html('<div class="aura-empty">Belum ada sinyal valid</div>')
                continue
            xs, ys = [], []
            previous = None
            for stamp, value in zip(df["time"], values):
                if previous is not None and stamp - previous > 10:
                    xs.append(datetime.fromtimestamp(previous))
                    ys.append(None)
                xs.append(datetime.fromtimestamp(stamp))
                ys.append(value)
                previous = stamp
            figure = go.Figure(go.Scatter(x=xs, y=ys, mode="lines+markers" if len(valid) < 4 else "lines",
                                          line=dict(color=color, width=2.4), marker=dict(size=4),
                                          connectgaps=False, hovertemplate=f"%{{y:.1f}} {unit}<extra></extra>"))
            figure.update_layout(height=183, margin=dict(l=34, r=10, t=8, b=28),
                                 paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                 font=dict(color=palette["muted"], size=11, family="Plus Jakarta Sans"),
                                 showlegend=False, hovermode="x")
            figure.update_xaxes(tickformat="%H:%M:%S", nticks=3, showgrid=False, fixedrange=True)
            pad = 1 if i == 1 else 3
            figure.update_yaxes(range=[max(0, min(valid)-pad), max(valid)+pad], nticks=4,
                                gridcolor=palette["border"], zeroline=False, fixedrange=True)
            st.plotly_chart(figure, key=f"{key}-{i}", config={"displayModeBar": False}, theme=None, width="stretch")
            st.caption(f"Min {min(valid):.1f} · Maks {max(valid):.1f} · {len(valid)} valid")


def monitor(data, last, mqtt):
    st.html(page_title("Monitor", "Pantau sinyal sensor dan hasil model secara langsung."))
    title, hint, tone = describe(last, mqtt)
    info, session_col = st.columns([1.6, 1])
    with info:
        st.html(f'<div class="aura-panel aura-detail"><div class="aura-connection" style="color:{tone}">'
                f'<span class="aura-dot"></span>{escape(title)}</div><p class="aura-page-desc" style="margin-top:7px">{escape(hint)}</p></div>')
    with session_col:
        active = state.active_session
        if active:
            st.caption(f"Sesi berjalan · {duration(time.time()-active['started'])} · {len(active['readings'])} pembacaan")
            st.button("Akhiri sesi", icon=":material/stop_circle:", type="primary", width="stretch", on_click=finish_session)
        else:
            can_start = fresh(last) and last.get("data_source") in ("hardware", "simulation")
            st.caption("Rekam pembacaan sebagai sesi lokal web.")
            st.button("Mulai sesi", icon=":material/play_circle:", type="primary", width="stretch",
                      disabled=not can_start, on_click=start_session, args=(last,))
    if title == "Panduan tersedia":
        st.button("Buka Rebalance", icon=":material/air:", on_click=navigate, args=("Rebalance",))
    df = dataframe(data)
    st.html('<div class="aura-section-title">Tren sensor</div>')
    charts(df, "live")
    status_details(last, mqtt)
    if not df.empty:
        st.download_button("Ekspor pembacaan live (CSV)", df.to_csv(index=False), "sesi.csv",
                           icon=":material/download:", on_click="ignore")


@st.fragment(run_every=1)
def live(rendered_page):
    if state.page != rendered_page:
        st.rerun()
    data = collect()
    mqtt = source()
    last = data[-1] if data else None
    flags(last, mqtt)
    if state.page == "Home":
        home(last, mqtt)
    elif state.page == "Monitor":
        monitor(data, last, mqtt)


def scenario_changed():
    state.scenario = state.scenario_picker
    state.i = 0
    state.sim_tick = 0.0
    state.answer = ""


def history_daily():
    st.button("Muat ulang riwayat", icon=":material/refresh:")
    days = list_days()
    if not days:
        st.html(f'<div class="aura-panel aura-empty">{icon("clock", palette["primary"], size=40)}<strong>Belum ada riwayat perangkat</strong>'
                'Pembacaan MQTT akan tersimpan otomatis dan muncul di sini.</div>')
        return
    day = st.selectbox("Tanggal", days, format_func=lambda d: d.strftime("%d %B %Y"))
    df = load_day(day)
    if df.empty:
        st.info("Belum ada pembacaan pada tanggal ini.")
        return
    origins = df["data_source"].fillna("unknown").replace("", "unknown")
    selected = st.selectbox("Sumber riwayat", origins.unique().tolist(), format_func=lambda value: {
        "hardware": "Perangkat", "simulation": "Simulasi MQTT"}.get(value, "Sumber tidak diketahui"))
    df = df[origins == selected]
    a, b, c = st.columns(3)
    a.html(detail_card("Pembacaan", [("Jumlah", len(df))]))
    b.html(detail_card("Waktu", [("Pertama", clock(df["time"].iloc[0]))]))
    c.html(detail_card("Waktu", [("Terakhir", clock(df["time"].iloc[-1]))]))
    step = max(1, len(df) // 3000)
    charts(df.iloc[::step], "daily", summary=True)
    st.caption("Status handler · " + " · ".join(f"{k} {v}" for k, v in df["handler_status"].value_counts().items()))
    if step > 1:
        st.caption(f"Grafik menampilkan 1 dari {step} pembacaan. CSV memuat seluruh data.")
    st.dataframe(df.drop(columns=["time"]).tail(200), width="stretch")
    st.download_button("Ekspor riwayat (CSV)", df.to_csv(index=False), f"{day:%Y-%m-%d}-{selected}.csv",
                       icon=":material/download:", on_click="ignore")


def insights():
    st.html(page_title("Insights", "Lihat kembali sesi pemantauan dan riwayat pembacaan."))
    local, daily = st.tabs(["Sesi lokal web", "Riwayat perangkat"])
    with local:
        sessions = state.sessions
        if not sessions:
            st.html(f'<div class="aura-panel aura-empty">{icon("clock", palette["primary"], size=42)}<strong>Belum ada sesi selesai</strong>'
                    'Mulai sesi dari Monitor untuk melihat ringkasan di sini.</div>')
            st.button("Buka Monitor", icon=":material/monitor_heart:", type="primary", on_click=navigate, args=("Monitor",))
        else:
            st.caption("Sesi lokal tersedia selama dashboard ini terbuka. Maksimum 12 sesi selesai.")
            for idx, session in enumerate(sessions):
                origin = "SIMULASI" if session["source"] == "simulation" else "PERANGKAT"
                title = time.strftime("%d %b %Y · %H:%M", time.localtime(session["started"]))
                with st.expander(f"{title}  •  {origin}  •  {len(session['readings'])} pembacaan"):
                    st.html(detail_card("Detail sesi", [("Durasi", duration(session["ended"]-session["started"])),
                                                        ("Perangkat", session["device"]), ("Model", session["model"].upper())]))
                    df = dataframe(session["readings"])
                    if not df.empty:
                        charts(df, f"session-{idx}", summary=True)
                        st.download_button("Ekspor CSV", df.to_csv(index=False), f"sesi-{int(session['started'])}.csv",
                                           key=f"export-{idx}", icon=":material/download:", on_click="ignore")
                    if st.button("Hapus sesi lokal", key=f"delete-{idx}", icon=":material/delete_outline:"):
                        state.sessions = [item for item in sessions if item is not session]
                        st.rerun()
    with daily:
        history_daily()


def settings():
    st.html(page_title("Pengaturan", "Atur sumber data, tampilan, dan notifikasi Telegram AURA-Sense."))
    locked = state.active_session is not None
    if locked:
        st.info("Akhiri sesi aktif sebelum mengganti sumber atau perangkat.")
    with st.form("settings"):
        st.subheader("Sumber data")
        mode = st.radio("Mode sumber", ["Simulasi", "MQTT (ESP32)"], index=0 if state.mode == "Simulasi" else 1,
                        horizontal=True, disabled=locked)
        st.caption("Simulasi berjalan secara lokal. Dashboard web dapat menerima perangkat langsung melalui MQTT.")
        host = st.text_input("Broker MQTT", value=state.host, disabled=locked)
        port = st.number_input("Port", min_value=1, max_value=65535, value=state.port, step=1, disabled=locked)
        topic = st.text_input("Topic", value=state.topic, disabled=locked)
        st.subheader("Tampilan")
        choice = st.radio("Tema", list(THEMES), index=list(THEMES).index(theme), horizontal=True)
        if st.form_submit_button("Simpan pengaturan", type="primary", width="stretch"):
            if not locked and mode == "MQTT (ESP32)" and (not host.strip() or not topic.strip()):
                st.error("Isi broker dan topic MQTT.")
            else:
                changed = (state.mode, state.host, state.port, state.topic) != (mode, host, port, topic)
                if not locked:
                    state.mode, state.host, state.port, state.topic = mode, host.strip(), port, topic.strip()
                    if changed:
                        state.sim, state.i, state.sim_tick, state.answer = [], 0, 0.0, ""
                state.theme = choice
                st.rerun()
    telegram_settings()
    st.subheader("Privasi dan data")
    st.caption("Riwayat MQTT tersimpan di logs_v3. Sesi lokal dan simulasi tersimpan sementara dalam dashboard ini.")
    if st.button("Hapus riwayat simulasi", icon=":material/delete_sweep:", disabled=locked):
        state.sim, state.i, state.sim_tick = [], 0, 0.0
        state.sessions = [item for item in state.sessions if item["source"] != "simulation"]
        st.rerun()
    st.caption("AURA-Sense · Made in STM · SIC 8")


def telegram_settings():
    st.subheader("Notifikasi Telegram")
    st.caption(
        "Hubungkan dashboard ke FastAPI menggunakan URL backend, ID perangkat, dan token akses. "
        "MQTT tetap hanya untuk telemetri; undangan Telegram dikelola oleh backend."
    )
    with st.form("backend_connection"):
        st.text_input("URL FastAPI", key="backend_url", placeholder="https://api.example.com")
        st.text_input("ID perangkat", key="backend_device_id", placeholder="aura-001")
        st.text_input("Token akses", type="password", key="backend_token")
        st.caption("Token hanya disimpan di sesi dashboard ini dan tidak ditulis ke file.")
        connect = st.form_submit_button("Hubungkan dan muat kontak", type="primary", width="stretch")

    if connect:
        try:
            state.backend_contacts = list_trusted_contacts(
                state.backend_url, state.backend_device_id, state.backend_token
            )
            state.backend_active_config = (
                state.backend_url.strip(), state.backend_device_id.strip(), state.backend_token.strip()
            )
            state.backend_invitation = None
            state.backend_notice = None
            state.backend_action_error = None
            st.rerun()
        except BackendApiError as exc:
            state.backend_active_config = None
            state.backend_contacts = []
            st.error(str(exc))

    current_config = (
        state.backend_url.strip(), state.backend_device_id.strip(), state.backend_token.strip()
    )
    connected = state.backend_active_config == current_config
    if not connected:
        st.info("Hubungkan ke backend untuk mengelola kontak Telegram.")
        return
    st.success(f"Terhubung ke backend untuk perangkat {state.backend_device_id}.")
    if state.backend_notice:
        st.success(state.backend_notice)
    if state.backend_action_error:
        st.error(state.backend_action_error)

    refresh_col, disconnect_col = st.columns(2)
    if refresh_col.button("Muat ulang kontak", icon=":material/refresh:", width="stretch"):
        try:
            state.backend_contacts = list_trusted_contacts(*current_config)
            st.rerun()
        except BackendApiError as exc:
            st.error(str(exc))
    disconnect_col.button(
        "Hapus token dan putuskan", icon=":material/link_off:", width="stretch",
        on_click=disconnect_backend,
    )

    st.markdown("#### Undang kontak Telegram")
    with st.form("telegram_invitation"):
        display_name = st.text_input("Nama kontak")
        inviter_name = st.text_input("Nama kamu")
        phone = st.text_input("Nomor telepon (opsional)")
        invite = st.form_submit_button("Buat tautan undangan", width="stretch")
    if invite:
        if not display_name.strip() or not inviter_name.strip():
            st.error("Isi nama kontak dan nama kamu untuk membuat undangan.")
        else:
            try:
                result = create_invitation(
                    *current_config, display_name, inviter_name, phone or None
                )
                if not isinstance(result, dict):
                    raise BackendApiError("Respons undangan dari backend tidak valid.")
                state.backend_invitation = result
                state.backend_contacts = list_trusted_contacts(*current_config)
                st.rerun()
            except BackendApiError as exc:
                st.error(str(exc))

    invitation = state.backend_invitation
    if isinstance(invitation, dict):
        invitation_url = invitation.get("invitation_url") or invitation.get("invite_url")
        if invitation_url:
            st.success("Undangan Telegram siap dibagikan.")
            st.code(str(invitation_url), language=None)
            if str(invitation_url).startswith(("https://t.me/", "https://telegram.me/")):
                st.link_button("Buka undangan Telegram", str(invitation_url), icon=":material/open_in_new:")
            if invitation.get("expires_at"):
                st.caption(f"Berlaku sampai: {invitation['expires_at']}")
        else:
            st.warning("Backend membuat undangan, tetapi tidak mengembalikan URL undangan.")

    st.markdown("#### Kontak terpercaya")
    contacts = state.backend_contacts
    if not contacts:
        st.info("Belum ada kontak. Buat tautan undangan untuk memulai pairing Telegram.")
        return

    for index, contact in enumerate(contacts):
        if not isinstance(contact, dict):
            continue
        contact_id = str(contact.get("id") or "")
        name = str(contact.get("display_name") or contact.get("name") or f"Kontak {index + 1}")
        status = str(contact.get("status") or "unknown").lower()
        status_label = {
            "pending": "Menunggu persetujuan Telegram",
            "verified": "Terhubung",
            "revoked": "Dicabut",
        }.get(status, status.replace("_", " ").capitalize())
        with st.container(border=True):
            info_col, action_col = st.columns([3, 2], vertical_alignment="center")
            info_col.write(name)
            info_col.caption(
                f"{status_label}{' · Kontak utama' if contact.get('is_primary') else ''}"
            )
            if not contact_id:
                action_col.caption("ID kontak tidak tersedia.")
                continue
            contact_key = hashlib.sha256(contact_id.encode("utf-8")).hexdigest()[:16]
            key = f"telegram-contact-{contact_key}"
            if status == "pending":
                if action_col.button("Kirim ulang undangan", key=f"{key}-resend", width="stretch"):
                    try:
                        state.backend_invitation = None
                        result = resend_invitation(*current_config, contact_id)
                        if isinstance(result, dict):
                            state.backend_invitation = result
                        state.backend_contacts = list_trusted_contacts(*current_config)
                        st.rerun()
                    except BackendApiError as exc:
                        st.error(str(exc))
            if status == "verified":
                consent_key = f"{key}-test-consent"
                consent = st.checkbox(
                    "Saya menyetujui pengiriman pesan uji ke kontak ini.",
                    key=consent_key,
                )
                st.button(
                    "Kirim notifikasi uji", key=f"{key}-test", disabled=not consent,
                    width="stretch", on_click=send_test_notification_for_contact,
                    args=(contact_id, consent_key),
                )
            if status in {"pending", "verified"}:
                with st.form(f"{key}-revoke-form", clear_on_submit=True):
                    confirmed = st.checkbox(f"Saya yakin ingin mencabut akses {name}.")
                    revoke = st.form_submit_button(
                        "Cabut kontak", width="stretch"
                    )
                if revoke:
                    if not confirmed:
                        st.error("Konfirmasi pencabutan sebelum melanjutkan.")
                    else:
                        try:
                            revoke_contact(*current_config, contact_id)
                            state.backend_contacts = list_trusted_contacts(*current_config)
                            st.rerun()
                        except BackendApiError as exc:
                            st.error(str(exc))


def assistant():
    st.html(page_title("Asisten Gemini", "Dapatkan ringkasan sesi atau panduan grounding dari konteks pemantauan."))
    with st.form("assistant", clear_on_submit=True):
        context = st.radio("Konteks", ["Live (sesi ini)", "Riwayat harian"], horizontal=True)
        day = st.selectbox("Tanggal riwayat", list_days() or [None], format_func=lambda d: d.strftime("%d %B %Y") if d else "Belum ada riwayat")
        intent = st.selectbox("Bantuan", ["Ringkasan sesi", "Panduan grounding", "Pertanyaan sendiri"])
        typed = st.text_area("Pertanyaan sendiri (opsional)", max_chars=500, placeholder="Apa yang bisa saya pahami dari sesi ini?")
        consent = st.checkbox("Saya setuju mengirim ringkasan data yang dipilih kepada Gemini.")
        submitted = st.form_submit_button("Kirim permintaan", icon=":material/auto_awesome:", type="primary", width="stretch")
    if submitted:
        if not consent:
            st.warning("Berikan persetujuan sebelum mengirim permintaan.")
        elif context == "Riwayat harian" and day is None:
            st.info("Belum ada riwayat untuk konteks ini.")
        else:
            presets = {
                "Ringkasan sesi": "Ringkas sesi ini: lama tiap status, rentang BPM dan SpO2, dan hal yang perlu diperhatikan.",
                "Panduan grounding": "Ringkas pola terdeteksi pada data ini dan pandu latihan grounding.",
            }
            question = typed.strip() if intent == "Pertanyaan sendiri" else presets[intent]
            if not question:
                st.info("Tulis pertanyaan terlebih dahulu.")
            else:
                if context == "Riwayat harian":
                    df, origin = load_day(day), f"riwayat tersimpan {day:%Y-%m-%d}"
                else:
                    data = rows()
                    df = dataframe(data)
                    origin = "SIMULASI" if state.mode == "Simulasi" else "sensor ESP32 via MQTT"
                if not df.empty:
                    last_origin = df.iloc[-1]["data_source"]
                    df = df[df["data_source"] == last_origin]
                    if last_origin == "simulation":
                        origin = "SIMULASI"
                with st.spinner("Menyusun jawaban..."):
                    state.answer = f"**{question}**\n\n" + ask(question, build_context(df, origin, "demo" if origin == "SIMULASI" else MODEL_STATUS))
    if state.answer:
        with st.container(border=True):
            st.markdown(state.answer)


with st.container(key="app_header"):
    brand, gemini, settings_button = st.columns([4, 1.05, 1.05], vertical_alignment="center")
    brand.html(f'<div class="aura-brand"><div class="aura-brand-mark">{icon("logo", palette["primary"], size=28)}</div>'
               '<div><div class="aura-brand-name">AURA-Sense</div><div class="aura-brand-tagline">Breathe. Pause. Rebalance.</div></div></div>')
    gemini.button("Gemini", icon=":material/auto_awesome:", width="stretch", on_click=navigate, args=("Gemini",))
    settings_button.button("Pengaturan", icon=":material/tune:", width="stretch", on_click=navigate, args=("Settings",))
st.radio("Navigasi", PAGES, key="nav", horizontal=True, width="stretch", label_visibility="collapsed", on_change=select_nav,
         format_func=lambda p: f":material/{PAGE_ICONS[PAGES.index(p)]}: {p}")

if state.page == "Monitor" and state.mode == "Simulasi":
    st.selectbox("Skenario simulasi", list(SCENARIOS), index=list(SCENARIOS).index(state.scenario),
                 key="scenario_picker", format_func=SCENARIOS.get, on_change=scenario_changed)

live(state.page)
if state.page == "Rebalance":
    rebalance(theme)
elif state.page == "Insights":
    insights()
elif state.page == "Settings":
    settings()
elif state.page == "Gemini":
    assistant()

st.html('<div class="aura-foot">AURA-Sense adalah prototipe pendamping wellness. Hasil model tidak menetapkan diagnosis medis.</div>')
