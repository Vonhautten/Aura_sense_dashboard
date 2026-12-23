"""Browser-side 4/6 breathing guide, independent of the sensor stream."""

import streamlit as st

from design import THEMES, font_data, orb_image, page_title


def rebalance(theme):
    palette = THEMES[theme]
    st.html(page_title("Rebalance", "Panduan visual mandiri. Kamu bisa berhenti kapan saja."))
    orb = orb_image(palette["lavender"], theme == "Gelap")
    # Keep the animation and stopwatch independent from telemetry updates.
    st.iframe(f"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<style>
@font-face {{font-family:Jakarta;src:url(data:font/ttf;base64,{font_data()});font-weight:200 800;}}
* {{box-sizing:border-box;}}
body {{margin:0;color:{palette["fg"]};font-family:Jakarta,sans-serif;}}
.panel {{border:1px solid {palette["border"]};border-radius:23px;background:{palette["card"]};
display:flex;align-items:center;flex-direction:column;text-align:center;padding:22px 16px 25px;}}
.breath {{width:min(280px,75vw);height:min(280px,75vw);display:grid;place-items:center;}}
img {{width:100%;transform:scale(.85);will-change:transform;}}
h2 {{font-size:27px;letter-spacing:-.9px;margin:0 0 6px;}}
p {{margin:5px 0;font-size:13px;color:{palette["muted"]};line-height:1.6;}}
#count {{font-weight:700;color:{palette["primary"]};}}
.track {{height:5px;width:min(240px,80%);background:{palette["border"]};border-radius:9px;margin:16px auto;overflow:hidden;}}
#progress {{width:0;height:100%;background:{palette["lavender"]};border-radius:9px;}}
.buttons {{width:min(370px,100%);display:flex;gap:9px;margin-top:16px;}}
button {{flex:1;min-height:48px;border-radius:14px;cursor:pointer;font:700 14px Jakarta,sans-serif;}}
#toggle {{background:{palette["primary"]};color:{palette["on_primary"]};border:0;}}
#stop {{background:transparent;color:{palette["fg"]};border:1px solid {palette["border"]};}}
button:disabled {{opacity:.5;cursor:default;}}
button:focus-visible {{outline:2px solid {palette["primary"]};outline-offset:3px;}}
</style></head><body><main class="panel">
<div class="breath"><img id="orb" src="{orb}" alt="Orb panduan napas"></div>
<h2 id="phase" aria-live="polite">Mulai saat siap</h2>
<p id="count">Tarik 4 dtk &nbsp;/&nbsp; Embuskan 6 dtk</p>
<div class="track" aria-hidden="true"><div id="progress"></div></div>
<p id="elapsed">Durasi 00:00 &nbsp; • &nbsp; 0 siklus selesai</p>
<div class="buttons"><button id="toggle">Mulai panduan</button><button id="stop" disabled>Berhenti</button></div>
<p style="max-width:520px;margin-top:16px">Animasi panduan tidak tersinkron dengan fase motor. Jika perangkat sedang memandu, ikuti satu panduan saja.</p>
</main>
<script>
const orb = document.getElementById('orb');
const phase = document.getElementById('phase');
const count = document.getElementById('count');
const elapsed = document.getElementById('elapsed');
const progress = document.getElementById('progress');
const toggle = document.getElementById('toggle');
const stop = document.getElementById('stop');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
let running = false, started = false, saved = 0, began = 0, frame = 0;
const total = () => saved + (running ? (performance.now() - began) / 1000 : 0);

function render() {{
    const seconds = total();
    const cycle = seconds % 10;
    const inhale = cycle < 4;
    const scale = inhale ? .65 + .35 * cycle / 4 : 1 - .35 * (cycle - 4) / 6;
    const label = running ? (inhale ? 'Tarik napas' : 'Embuskan napas') : started ? 'Dijeda' : 'Mulai saat siap';
    if (phase.textContent !== label) phase.textContent = label;
    count.textContent = started ? Math.ceil(inhale ? 4 - cycle : 10 - cycle) + ' detik' : 'Tarik 4 dtk  /  Embuskan 6 dtk';
    orb.style.transform = 'scale(' + (reduced.matches ? .85 : started ? scale : .85) + ')';
    progress.style.width = (started ? cycle * 10 : 0) + '%';
    elapsed.textContent = 'Durasi ' + String(Math.floor(seconds / 60)).padStart(2, '0') + ':' +
        String(Math.floor(seconds % 60)).padStart(2, '0') + '  •  ' + Math.floor(seconds / 10) + ' siklus selesai';
    if (running) frame = requestAnimationFrame(render);
}}
function pause() {{
    saved = total();
    running = false;
    cancelAnimationFrame(frame);
    toggle.textContent = 'Lanjutkan';
    render();
}}
toggle.addEventListener('click', () => {{
    if (running) {{ pause(); return; }}
    started = true;
    running = true;
    began = performance.now();
    toggle.textContent = 'Jeda';
    stop.disabled = false;
    render();
}});
stop.addEventListener('click', () => {{
    running = false;
    started = false;
    saved = 0;
    cancelAnimationFrame(frame);
    toggle.textContent = 'Mulai panduan';
    stop.disabled = true;
    render();
}});
document.addEventListener('visibilitychange', () => {{
    if (document.hidden && running) pause();
}});
</script></body></html>""", height="content", alt="Panduan visual Rebalance")
