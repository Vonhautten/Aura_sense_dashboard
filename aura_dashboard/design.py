"""Shared visual language with the AURA-Sense Flutter app."""

import base64
import math
from functools import lru_cache
from html import escape
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw


METRICS = (
    ("bpm", "Detak jantung", "bpm", "heart"),
    ("spo2", "Estimasi SpO₂", "%", "droplet"),
    ("breath_hum", "Kelembapan napas", "%", "air"),
)

THEMES = {
    "Gelap": dict(bg="#101923", card="#192838", slate="#1E2D3D", fg="#EFF5F8",
                  muted="#AABFCE", border="#304050", primary="#9AD6E8",
                  on_primary="#101923", lavender="#B7C3E7", warning="#FFC696",
                  colors=("#FFB8AE", "#9AD6E8", "#B7C3E7")),
    "Terang": dict(bg="#EFF5F8", card="#FFFFFF", slate="#E3EDF3", fg="#101923",
                   muted="#476275", border="#DCE7ED", primary="#225F7E",
                   on_primary="#FFFFFF", lavender="#6556A2", warning="#96531E",
                   colors=("#AA4641", "#216582", "#6556A2")),
}

ICONS = {
    "heart": "favorite",
    "droplet": "water_drop",
    "air": "air",
    "device": "sensors",
    "clock": "schedule",
    "logo": "waves",
}


def icon(name, color="#9AD6E8", size=24):
    return (f'<span class="aura-icon" aria-hidden="true" style="font-size:{size}px;color:{color}">'
            f'{ICONS[name]}</span>')


@lru_cache(maxsize=1)
def font_data():
    path = Path(__file__).resolve().parent / "assets" / "fonts" / "PlusJakartaSans.ttf"
    return base64.b64encode(path.read_bytes()).decode("ascii")


def stylesheet(theme):
    t = THEMES[theme]
    return f"""<style>
@font-face {{
  font-family: 'Plus Jakarta Sans';
  src: url(data:font/ttf;base64,{font_data()}) format('truetype');
  font-weight: 200 800; font-style: normal; font-display: swap;
}}
:root {{
  --aura-bg: {t['bg']}; --aura-card: {t['card']}; --aura-slate: {t['slate']};
  --aura-fg: {t['fg']}; --aura-muted: {t['muted']}; --aura-border: {t['border']};
  --aura-primary: {t['primary']}; --aura-on-primary: {t['on_primary']};
  --aura-lavender: {t['lavender']};
  color-scheme: {'dark' if theme == 'Gelap' else 'light'};
}}
.stApp, [data-testid="stAppViewContainer"] {{
  background: var(--aura-bg); color: var(--aura-fg);
  font-family: 'Plus Jakarta Sans', sans-serif;
}}
.stApp p, .stApp label, .stApp button, .stApp input, .stApp textarea,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, [data-baseweb="select"] {{
  font-family: 'Plus Jakarta Sans', sans-serif;
}}
[data-testid="stMainBlockContainer"] {{
  max-width: 1180px; padding: 2rem 2.4rem 3rem;
}}
[data-testid="stHeader"] {{ background: transparent; height: 0; }}
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer {{ display: none; }}
[data-testid="stVerticalBlock"] {{ gap: 1rem; }}
.stApp h1, .stApp h2, .stApp h3 {{ color: var(--aura-fg); letter-spacing: -.035em; }}
.stApp h2 {{ font-size: 1.48rem; font-weight: 700; padding: .15rem 0 .2rem; }}
.stApp h3 {{ font-size: 1.12rem; font-weight: 700; }}
[data-testid="stCaptionContainer"] p, .aura-muted {{ color: var(--aura-muted); }}
.aura-brand {{ display: flex; gap: 13px; align-items: center; }}
.aura-brand-mark {{
  display: grid; place-items: center; width: 48px; height: 48px; flex: 0 0 48px;
  color: var(--aura-primary); border: 1px solid var(--aura-border);
  background: var(--aura-card); border-radius: 16px;
}}
.aura-brand-name {{ font-size: 23px; font-weight: 800; letter-spacing: -.8px; line-height: 1.3; }}
.aura-brand-tagline {{ color: var(--aura-muted); font-size: 12px; margin-top: 3px; }}
.aura-icon {{
  display: inline-block; font-family: 'Material Symbols Rounded', sans-serif;
  font-feature-settings: 'liga'; font-variation-settings: 'FILL' 0, 'wght' 400;
  font-weight: 400; line-height: 1; letter-spacing: normal; white-space: nowrap;
}}
.aura-rule {{ height: 1px; background: var(--aura-border); margin: 1px 0; }}
[data-testid="stRadioGroup"] {{
  display: flex; gap: 5px; padding: 5px; background: var(--aura-card);
  border: 1px solid var(--aura-border); border-radius: 19px; flex-wrap: wrap;
}}
[data-testid="stRadioGroup"] > div {{ flex: 1 1 0; min-width: 0; }}
[data-testid="stRadioOption"] {{
  display: flex; justify-content: center; align-items: center;
  min-height: 42px; margin: 0; padding: 4px 12px; border-radius: 14px;
  color: var(--aura-muted); font-weight: 600;
}}
[data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
[data-testid="stRadioOption"][data-selected="true"] {{
  background: color-mix(in srgb, var(--aura-primary) 16%, var(--aura-card));
  color: var(--aura-primary);
}}
[data-testid="stRadioOption"]:focus-within {{
  outline: 2px solid var(--aura-primary); outline-offset: 2px;
}}
[data-testid="stRadioOption"] p {{ color: inherit; font-weight: 700; font-size: 14px; white-space: nowrap; }}
.stButton button, .stDownloadButton button, .stFormSubmitButton button {{
  border-radius: 14px; min-height: 47px; border: 1px solid var(--aura-border);
  background: var(--aura-card); color: var(--aura-fg); font-weight: 700;
}}
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {{
  background: var(--aura-primary); border-color: var(--aura-primary); color: var(--aura-on-primary);
}}
.stButton button:hover, .stDownloadButton button:hover, .stFormSubmitButton button:hover {{
  border-color: var(--aura-primary); filter: brightness(1.05);
}}
.stButton button:focus-visible, .stDownloadButton button:focus-visible {{
  outline: 2px solid var(--aura-primary); outline-offset: 3px;
}}
.stButton button:disabled {{ opacity: .5; }}
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stForm"] {{
  background: var(--aura-card); border: 1px solid var(--aura-border); border-radius: 23px;
}}
[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="textarea"],
[data-testid="stNumberInputContainer"], [data-baseweb="menu"] {{
  background: var(--aura-card); color: var(--aura-fg);
  border-color: var(--aura-border); border-radius: 13px;
}}
.stApp input, .stApp textarea {{ color: var(--aura-fg); }}
[data-testid="stWidgetLabel"] p {{ color: var(--aura-fg); }}
.aura-flags {{ display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }}
.aura-flag {{
  padding: 7px 12px; border-radius: 99px; font-size: 11px; letter-spacing: .045em;
  font-weight: 800; line-height: 1.35; background: color-mix(in srgb, currentColor 11%, transparent);
}}
.aura-connection {{ display: inline-flex; align-items: center; gap: 7px; font-size: 12px; font-weight: 600; }}
.aura-dot {{ width: 7px; height: 7px; border-radius: 50%; background: currentColor; }}
.aura-updated {{ margin-left: auto; color: var(--aura-muted); font-size: 12px; white-space: nowrap; }}
.aura-page-title {{ font-weight: 800; font-size: 32px; letter-spacing: -1.2px; margin: 0 0 4px; }}
.aura-page-desc {{ color: var(--aura-muted); font-size: 14px; line-height: 1.6; margin: 0; }}
.aura-panel {{ background: var(--aura-card); border: 1px solid var(--aura-border); border-radius: 23px; }}
.aura-hero {{
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  min-height: 370px; padding: 22px 25px 28px; text-align: center; position: relative;
  overflow: hidden;
  background: radial-gradient(ellipse at 50% 42%, color-mix(in srgb, var(--aura-primary) 5%, var(--aura-card)), var(--aura-card) 66%);
}}
.aura-hero-top {{ color: var(--aura-muted); font-size: 12px; font-weight: 600; display: flex; align-items: center; gap: 7px; }}
.aura-orb {{ width: min(100%, 270px); aspect-ratio: 1; object-fit: contain; animation: aura-float 12s ease-in-out infinite; }}
@keyframes aura-float {{ 0%,100% {{ transform: scale(.98) rotate(-2deg); }} 50% {{ transform: scale(1.025) rotate(2deg); }} }}
@media (prefers-reduced-motion: reduce) {{ .aura-orb {{ animation: none; }} }}
.aura-hero h2 {{ font-size: 29px; margin: 0; letter-spacing: -1px; line-height: 1.25; }}
.aura-hero p {{ color: var(--aura-muted); max-width: 470px; font-size: 13px; line-height: 1.7; margin: 9px 0 0; }}
.aura-status-note {{ margin-top: 10px; font-size: 12px; line-height: 1.5; color: var(--aura-muted); }}
.aura-card {{
  padding: 17px 20px; min-height: 107px; display: flex; align-items: center; gap: 15px;
}}
.aura-card-icon {{
  flex: 0 0 45px; width: 45px; height: 45px; display: grid; place-items: center;
  border-radius: 15px; background: color-mix(in srgb, currentColor 12%, transparent);
}}
.aura-metric-name {{ color: var(--aura-muted); font-size: 12px; font-weight: 600; margin-bottom: 4px; }}
.aura-metric-value {{ color: var(--aura-fg); font-size: 27px; font-weight: 800; letter-spacing: -.8px; line-height: 1.2; }}
.aura-unit {{ color: var(--aura-muted); font-size: 13px; font-weight: 600; letter-spacing: 0; margin-left: 5px; }}
.aura-metric-caption {{ color: var(--aura-muted); font-size: 11px; margin-top: 4px; }}
.aura-detail {{ padding: 20px; }}
.aura-detail-title {{ font-size: 15px; font-weight: 750; letter-spacing: -.2px; margin-bottom: 10px; }}
.aura-pair {{ display: flex; align-items: baseline; justify-content: space-between; gap: 12px; padding: 11px 0; border-bottom: 1px solid var(--aura-border); font-size: 12px; }}
.aura-pair:last-child {{ border-bottom: none; padding-bottom: 0; }}
.aura-pair span {{ color: var(--aura-muted); }}
.aura-pair strong {{ font-weight: 700; text-align: right; overflow-wrap: anywhere; }}
.aura-section-title {{ font-weight: 750; font-size: 17px; letter-spacing: -.35px; margin: 0; }}
.aura-empty {{ text-align: center; padding: 40px 20px; color: var(--aura-muted); line-height: 1.7; }}
.aura-empty .aura-icon {{ margin-bottom: 10px; }}
.aura-empty strong {{ display: block; color: var(--aura-fg); font-size: 17px; }}
.aura-chart-head {{ display: flex; align-items: center; gap: 9px; color: var(--aura-muted); font-size: 13px; font-weight: 650; }}
.aura-chart-value {{ font-size: 25px; font-weight: 800; letter-spacing: -.7px; margin-top: 6px; }}
.aura-foot {{ color: var(--aura-muted); font-size: 11px; text-align: center; line-height: 1.6; padding: 10px 0; }}
@media (max-width: 700px) {{
  [data-testid="stMainBlockContainer"] {{ padding: 1.1rem 1rem 2rem; }}
  .aura-page-title {{ font-size: 27px; }}
  .aura-updated {{ margin-left: 0; width: 100%; }}
  .aura-hero {{ min-height: 330px; padding: 20px 16px; }}
  .aura-hero h2 {{ font-size: 25px; }}
  .aura-orb {{ width: 220px; }}
  .st-key-app_header [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 8px; }}
  .st-key-app_header [data-testid="stColumn"]:first-child {{ flex: 1 1 0 !important; width: auto !important; min-width: 0 !important; }}
  .st-key-app_header [data-testid="stColumn"]:not(:first-child) {{ flex: 0 0 46px !important; width: 46px !important; min-width: 46px !important; }}
  .st-key-app_header .stButton button {{ padding: 0; }}
  .st-key-app_header .stButton button p {{ font-size: 0; }}
  .st-key-app_header .stButton button p span {{ font-size: 20px; }}
  .aura-brand-mark {{ width: 40px; height: 40px; flex-basis: 40px; border-radius: 13px; }}
  .aura-brand {{ gap: 8px; }}
  .aura-brand-name {{ font-size: 20px; }}
  .aura-brand-tagline {{ display: none; }}
  [data-testid="stRadioOption"] {{ padding: 4px 5px; }}
  [data-testid="stRadioOption"] p {{ font-size: 12px; }}
  .st-key-nav [data-testid="stRadioOption"] p {{ display: flex; align-items: center; flex-direction: column; gap: 3px; }}
}}
</style>"""


@lru_cache(maxsize=24)
def orb_image(hue, dark=True):
    """Render the same folded halo contours used by Flutter's Orb painter."""
    size = 620
    radius = size / 2
    angle = 0.7
    scale = 0.87
    rgb = ImageColor.getrgb(hue)
    violet = ImageColor.getrgb("#A9A8FF" if dark else "#674FC2")
    result = Image.new("RGBA", (size, size))
    glow = Image.radial_gradient("L").resize((size, size))
    glow = glow.point(lambda x: int(max(0, 1 - x / 190) * (42 if dark else 28)))
    layer = Image.new("RGBA", result.size, rgb)
    layer.putalpha(glow)
    result = Image.alpha_composite(result, layer)
    center = radius
    rings = Image.new("RGBA", result.size)
    ring_draw = ImageDraw.Draw(rings)
    for i in range(3):
        r = radius * scale * (0.87 + .07 * i)
        ring_draw.ellipse((center-r, center-r, center+r, center+r), outline=(*rgb, 40-i*10), width=2)
    result = Image.alpha_composite(result, rings)
    for i in range(54):
        f = i / 53
        shift = f * math.tau
        mix = .45 + .4 * math.cos(shift + angle)
        color = tuple(int(a + (b-a)*mix) for a, b in zip(rgb, violet))
        color += (int(255 * (.28 + .23 * math.sin(math.pi*f))),)
        points = []
        for k in range(121):
            t = math.pi*k/60
            wave = .083*math.sin(3*t+angle+shift) + .05*math.cos(2*t-angle+shift)
            rad = radius*scale*(.62 + .107*math.cos(shift+t) + wave + .07*math.sin(shift))
            points.append((center+rad*math.cos(t), center+rad*math.sin(t)))
        layer = Image.new("RGBA", result.size)
        ImageDraw.Draw(layer).line(points, fill=color, width=2, joint="curve")
        result = Image.alpha_composite(result, layer)
    mark = Image.new("RGBA", result.size)
    d = ImageDraw.Draw(mark)
    r = radius * scale / 100
    def at(x, y):
        return center + x*r, center + y*r
    # The center mark is the same two soft wave strokes as the mobile orb.
    ink = "#E0FAFF" if dark else hue
    for points in [
        [at(x, 6 - 23*math.cos(math.pi*x/44)**4) for x in range(-22, 23)],
        [at(x, 10 + 5*(x/12)**2) for x in range(-12, 13)],
    ]:
        d.line(points, fill=ink, width=6, joint="curve")
    dot_x, dot_y = at(87*math.cos(angle), 87*math.sin(angle))
    d.ellipse((dot_x-5,dot_y-5,dot_x+5,dot_y+5), fill=hue)
    result = Image.alpha_composite(result, mark)
    output = BytesIO()
    result.resize((440, 440), Image.Resampling.LANCZOS).save(output, format="PNG")
    return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def metric_card(index, value, theme, caption=""):
    _, name, unit, symbol = METRICS[index]
    color = THEMES[theme]["colors"][index]
    extra = f'<div class="aura-metric-caption">{escape(caption)}</div>' if caption else ""
    return (f'<div class="aura-panel aura-card"><div class="aura-card-icon" style="color:{color}">'
            f'{icon(symbol, color, 23)}</div><div><div class="aura-metric-name">{name}</div>'
            f'<div class="aura-metric-value">{escape(value)}<span class="aura-unit">{unit}</span></div>'
            f'{extra}</div></div>')


def detail_card(title, pairs):
    rows = "".join(f'<div class="aura-pair"><span>{escape(name)}</span><strong>{escape(str(value))}</strong></div>'
                   for name, value in pairs)
    return f'<div class="aura-panel aura-detail"><div class="aura-detail-title">{escape(title)}</div>{rows}</div>'


def page_title(title, description):
    return (f'<div><h1 class="aura-page-title">{escape(title)}</h1>'
            f'<p class="aura-page-desc">{escape(description)}</p></div>')
