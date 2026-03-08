"""
AGENT·HOME — Simulador MCP
Streamlit version — fiel al simulador HTML original
"""

import streamlit as st
import threading
import time
from datetime import datetime
import copy

from agent import AgentEngine
from state import init_state, get_state, apply_scenario

# ── PAGE CONFIG ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="AGENT·HOME — Simulador MCP",
    page_icon="⌬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── SESSION STATE BOOTSTRAP ───────────────────────────────────────────────────

if "sim" not in st.session_state:
    st.session_state.sim = init_state()
if "agent_thread" not in st.session_state:
    st.session_state.agent_thread = None
if "engine" not in st.session_state:
    st.session_state.engine = AgentEngine(st.session_state.sim)

sim = st.session_state.sim
engine = st.session_state.engine

# Keep engine in sync with session state reference
engine.sim = sim

# ── AUTO-REFRESH when running ─────────────────────────────────────────────────

from streamlit_autorefresh import st_autorefresh

refresh_interval = 600  # ms — fast enough to feel live
if sim["running"]:
    st_autorefresh(interval=refresh_interval, key="autorefresh")

# ── GLOBAL CSS ────────────────────────────────────────────────────────────────

st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;600;700&family=Syne:wght@400;700;800&display=swap" rel="stylesheet">
<style>
/* ── reset & base ── */
*, *::before, *::after { box-sizing: border-box; }

:root {
  --bg:      #0a0c0f;
  --surface: #111418;
  --surf2:   #161b22;
  --border:  #1e2633;
  --bord2:   #2a3441;
  --cyan:    #00d4ff;
  --cyan2:   #0891b2;
  --violet:  #7c3aed;
  --green:   #22c55e;
  --yellow:  #f59e0b;
  --red:     #ef4444;
  --orange:  #f97316;
  --text:    #e2e8f0;
  --text2:   #8899aa;
  --text3:   #4a5568;
  --mono: 'JetBrains Mono', monospace;
  --sans: 'Syne', sans-serif;
}

/* hide streamlit chrome */
#MainMenu, footer, header { visibility: hidden; }
.stApp { background: var(--bg) !important; }
.block-container { padding: 0 !important; max-width: 100% !important; }
section[data-testid="stSidebar"] { display: none; }

/* scanlines */
.stApp::before {
  content: '';
  position: fixed;
  inset: 0;
  background: repeating-linear-gradient(
    0deg,
    transparent, transparent 2px,
    rgba(0,212,255,0.012) 2px,
    rgba(0,212,255,0.012) 4px
  );
  pointer-events: none;
  z-index: 9998;
}

/* ── streamlit widget overrides ── */
.stButton > button {
  font-family: var(--mono) !important;
  font-size: 11px !important;
  border-radius: 5px !important;
  padding: 6px 14px !important;
  transition: all 0.2s !important;
}
.stButton > button[kind="primary"] {
  background: var(--cyan) !important;
  color: #000 !important;
  border: none !important;
  font-weight: 700 !important;
}
.stButton > button[kind="secondary"] {
  background: transparent !important;
  border: 1px solid var(--bord2) !important;
  color: var(--text2) !important;
}
.stButton > button:hover { opacity: 0.85 !important; }

div[data-testid="stSelectbox"] > div > div {
  background: var(--surf2) !important;
  border: 1px solid var(--bord2) !important;
  color: var(--text) !important;
  font-family: var(--mono) !important;
  font-size: 11px !important;
}
div[data-testid="stSlider"] { padding: 0 !important; }
div[data-testid="stSlider"] label { display: none !important; }
.stSlider [data-baseweb="slider"] { padding: 4px 0 !important; }

/* checkbox toggle style */
div[data-testid="stCheckbox"] label {
  font-family: var(--mono) !important;
  font-size: 10px !important;
  color: var(--text2) !important;
}
</style>
""", unsafe_allow_html=True)

# ── HEADER ────────────────────────────────────────────────────────────────────

tb = sim["time_bucket"]
tb_info = {"morning": ("MAÑANA", "08:15"), "afternoon": ("TARDE", "17:30"), "night": ("NOCHE", "21:30")}
tb_label, tb_time = tb_info[tb]

status_color = "#22c55e" if sim["running"] else "#4a5568"
status_label = "ACTIVO" if sim["running"] else "DETENIDO"
status_anim  = "animation: pulse 2s infinite;" if sim["running"] else ""

st.markdown(f"""
<style>
@keyframes pulse {{
  0%, 100% {{ opacity:1; transform:scale(1); }}
  50%       {{ opacity:0.5; transform:scale(0.85); }}
}}
</style>
<div style="
  display:flex; align-items:center; justify-content:space-between;
  padding:12px 24px; border-bottom:1px solid var(--border);
  background:linear-gradient(180deg,#0d1117 0%,var(--bg) 100%);
  position:sticky; top:0; z-index:100;
">
  <div style="display:flex;align-items:center;gap:10px;">
    <div style="width:28px;height:28px;border:2px solid var(--cyan);border-radius:6px;
                display:flex;align-items:center;justify-content:center;font-size:14px;">⌬</div>
    <span style="font-family:var(--sans);font-size:16px;font-weight:800;
                 letter-spacing:-0.02em;color:var(--cyan);">AGENT·HOME — Simulador MCP</span>
  </div>
  <div style="display:flex;align-items:center;gap:20px;font-family:var(--mono);font-size:11px;color:var(--text2);">
    <span style="font-size:10px;color:var(--text3);letter-spacing:.08em;">{tb_label}</span>
    <span style="font-family:var(--sans);font-size:22px;font-weight:800;
                 color:var(--text);letter-spacing:-0.03em;">{tb_time}</span>
    <div style="display:flex;align-items:center;gap:6px;">
      <div style="width:8px;height:8px;border-radius:50%;
                  background:{status_color};box-shadow:0 0 8px {status_color};
                  {status_anim}"></div>
      <span>{status_label}</span>
    </div>
    <span style="color:var(--text3);">Ciclo: <strong style="color:var(--text2);">{sim['cycle']}</strong></span>
  </div>
</div>
""", unsafe_allow_html=True)

# ── LAYOUT: 3 columns ─────────────────────────────────────────────────────────

col_rooms, col_center, col_log = st.columns([5, 4, 3], gap="small")

# ═══════════════════════════════════════════════════════════════════════════════
# COLUMN 1 — ROOMS
# ═══════════════════════════════════════════════════════════════════════════════

ROOMS_META = {
    "salon":      {"label": "Salón",      "emoji": "🛋️"},
    "dormitorio": {"label": "Dormitorio", "emoji": "🛏️"},
    "cocina":     {"label": "Cocina",     "emoji": "🍳"},
    "pasillo":    {"label": "Pasillo",    "emoji": "🚪"},
}

with col_rooms:
    # Panel header
    st.markdown("""
    <div style="padding:10px 16px;border-bottom:1px solid var(--border);border-top:1px solid var(--border);
                background:var(--surface);display:flex;align-items:center;justify-content:space-between;">
      <div style="display:flex;align-items:center;gap:8px;font-family:var(--sans);
                  font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--text2);">
        <div style="width:6px;height:6px;border-radius:50%;background:var(--cyan);"></div>
        Habitaciones — Digital Twin
      </div>
      <span style="font-size:9px;color:var(--text3);font-family:var(--mono);">MQTT → MCP → Agente</span>
    </div>
    """, unsafe_allow_html=True)

    # Rooms in 2x2 grid
    room_ids = list(ROOMS_META.keys())
    for row_i in range(2):
        rc1, rc2 = st.columns(2, gap="small")
        for col_i, rc in enumerate([ rc1, rc2 ]):
            rid = room_ids[row_i * 2 + col_i]
            r   = sim["rooms"][rid]
            meta = ROOMS_META[rid]
            now_ts = time.time()
            is_override = now_ts < r["override_until"]
            is_lit = r["is_on"]

            # Card glow
            card_border = "rgba(0,212,255,0.35)" if is_lit else "#2a3441"
            card_glow   = "box-shadow:0 0 20px rgba(0,212,255,0.07),inset 0 0 30px rgba(255,220,80,0.04);" if is_lit else ""
            inner_glow  = "background:radial-gradient(ellipse at 50% 0%,rgba(255,220,80,0.09) 0%,transparent 70%);" if is_lit else ""
            bulb_style  = "filter:drop-shadow(0 0 8px #ffd740) drop-shadow(0 0 16px #ffd740);font-size:28px;" if is_lit else "filter:grayscale(1) brightness(0.3);opacity:.5;font-size:28px;"
            bfill_w     = r["brightness"]
            pir_color   = "#22c55e" if r["occupied"] else "#4a5568"
            pir_sym     = "●" if r["occupied"] else "○"
            override_badge = f'<div style="position:absolute;top:8px;right:8px;font-size:9px;background:rgba(249,115,22,.15);border:1px solid #f97316;color:#f97316;border-radius:3px;padding:2px 5px;letter-spacing:.05em;font-family:var(--mono);">OVERRIDE</div>' if is_override else ""

            with rc:
                st.markdown(f"""
                <div style="background:var(--surf2);border:1px solid {card_border};
                            border-radius:8px;padding:14px;position:relative;overflow:hidden;
                            {card_glow}margin-bottom:6px;">
                  <div style="{inner_glow}position:absolute;inset:0;pointer-events:none;"></div>
                  {override_badge}
                  <div style="font-family:var(--sans);font-size:13px;font-weight:700;
                              color:var(--text);margin-bottom:10px;
                              display:flex;align-items:center;justify-content:space-between;">
                    {meta['label']}
                    <span style="font-size:16px;">{meta['emoji']}</span>
                  </div>
                  <div style="text-align:center;margin-bottom:10px;{bulb_style}">💡</div>
                  <div style="height:4px;background:var(--border);border-radius:2px;margin-bottom:10px;overflow:hidden;">
                    <div style="height:100%;width:{bfill_w}%;border-radius:2px;
                                background:linear-gradient(90deg,#f59e0b,#ffd740);
                                box-shadow:0 0 6px #ffd740;transition:width .6s ease;"></div>
                  </div>
                  <div style="display:flex;gap:6px;margin-bottom:8px;">
                    <div style="flex:1;background:var(--border);border-radius:4px;padding:5px 6px;text-align:center;">
                      <div style="font-size:9px;color:var(--text3);text-transform:uppercase;letter-spacing:.05em;margin-bottom:2px;">PIR</div>
                      <div style="font-size:12px;font-weight:600;color:{pir_color};font-family:var(--mono);">{pir_sym}</div>
                    </div>
                    <div style="flex:1;background:var(--border);border-radius:4px;padding:5px 6px;text-align:center;">
                      <div style="font-size:9px;color:var(--text3);text-transform:uppercase;letter-spacing:.05em;margin-bottom:2px;">LUX</div>
                      <div style="font-size:12px;font-weight:600;color:var(--cyan);font-family:var(--mono);">{r['lux']}</div>
                    </div>
                    <div style="flex:1;background:var(--border);border-radius:4px;padding:5px 6px;text-align:center;">
                      <div style="font-size:9px;color:var(--text3);text-transform:uppercase;letter-spacing:.05em;margin-bottom:2px;">BRILL</div>
                      <div style="font-size:12px;font-weight:600;color:var(--cyan);font-family:var(--mono);">{r['brightness']}%</div>
                    </div>
                  </div>
                </div>
                """, unsafe_allow_html=True)

                # Controls
                btn_col1, btn_col2 = st.columns(2, gap="small")
                with btn_col1:
                    pir_label = "🟢 Presencia" if r["occupied"] else "⚫ Sin pres."
                    if st.button(pir_label, key=f"pir_{rid}", use_container_width=True):
                        sim["rooms"][rid]["occupied"] = not r["occupied"]
                        occupied_now = sim["rooms"][rid]["occupied"]
                        sim["log"].append({
                            "type": "info",
                            "time": datetime.now().strftime("%H:%M:%S"),
                            "msg": f"👤 {meta['label']}: presencia → {'DETECTADA' if occupied_now else 'SIN PRESENCIA'}"
                        })
                        st.rerun()
                with btn_col2:
                    if st.button("✋ Override", key=f"ovr_{rid}", use_container_width=True):
                        sim["rooms"][rid]["override_until"] = time.time() + 10.0
                        new_state = not r["is_on"]
                        sim["rooms"][rid]["is_on"]     = new_state
                        sim["rooms"][rid]["brightness"] = 50 if new_state else 0
                        sim["log"].append({
                            "type": "policy",
                            "time": datetime.now().strftime("%H:%M:%S"),
                            "msg": f"✋ OVERRIDE en {meta['label']}: usuario {'encendió' if new_state else 'apagó'} manualmente (bloqueado 10s)"
                        })
                        st.rerun()

                # Brightness slider
                new_bri = st.slider(
                    "brillo", 0, 100, r["brightness"],
                    key=f"bri_{rid}",
                    help="Ajusta manualmente → el agente aprende"
                )
                if new_bri != r["brightness"]:
                    old_pref = sim["preferences"][rid][sim["time_bucket"]]
                    alpha    = 0.3
                    new_pref = round((1 - alpha) * old_pref + alpha * new_bri)
                    sim["rooms"][rid]["brightness"]   = new_bri
                    sim["rooms"][rid]["is_on"]        = new_bri > 0
                    sim["rooms"][rid]["override_until"] = time.time() + 8.0
                    sim["preferences"][rid][sim["time_bucket"]] = new_pref
                    sim["log"].append({
                        "type": "learn",
                        "time": datetime.now().strftime("%H:%M:%S"),
                        "msg": f"📚 APRENDIZAJE: {meta['label']} {sim['time_bucket']} · {old_pref}% → {new_pref}% (corrección: {new_bri}%)"
                    })
                    st.rerun()

# ═══════════════════════════════════════════════════════════════════════════════
# COLUMN 2 — PIPELINE + MCP TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

STAGE_META = {
    "discover": {"n": "1", "label": "MCP Discovery",               "icon": "🔍", "color": "var(--cyan)"},
    "world":    {"n": "2", "label": "World Model / State Builder",  "icon": "🌐", "color": "var(--cyan)"},
    "policy":   {"n": "3", "label": "Policy Engine (guardarraíles)","icon": "🛡️", "color": "var(--yellow)"},
    "planner":  {"n": "4", "label": "Planner (razonamiento)",       "icon": "🧠", "color": "var(--violet)"},
    "executor": {"n": "5", "label": "Executor → MCP tools",         "icon": "⚡", "color": "var(--green)"},
    "learn":    {"n": "6", "label": "Preference Learner",           "icon": "📚", "color": "var(--violet)"},
}

STATUS_STYLE = {
    "idle":    ("var(--bord2)",  "var(--text3)"),
    "active":  ("var(--cyan)",   "var(--cyan)"),
    "done":    ("var(--green)",  "var(--green)"),
    "blocked": ("var(--red)",    "var(--red)"),
}

with col_center:
    # ── Pipeline panel ──
    st.markdown("""
    <div style="padding:10px 16px;border-bottom:1px solid var(--border);border-top:1px solid var(--border);
                background:var(--surface);display:flex;align-items:center;gap:8px;">
      <div style="width:6px;height:6px;border-radius:50%;background:var(--violet);"></div>
      <span style="font-family:var(--sans);font-size:11px;font-weight:700;
                   letter-spacing:.1em;text-transform:uppercase;color:var(--text2);">Pipeline del Agente</span>
    </div>
    """, unsafe_allow_html=True)

    pipeline_html = '<div style="padding:12px;display:flex;flex-direction:column;gap:8px;">'
    for sid, smeta in STAGE_META.items():
        stage_state = sim["pipeline"].get(sid, {"status": "idle", "text": "—"})
        border_c, text_c = STATUS_STYLE.get(stage_state["status"], STATUS_STYLE["idle"])
        glow = f"box-shadow:0 0 12px rgba(0,212,255,.15);" if stage_state["status"] == "active" else ""
        pipeline_html += f"""
        <div style="background:var(--surf2);border:1px solid {border_c};border-radius:6px;
                    padding:10px 12px;position:relative;{glow}">
          <div style="font-size:9px;text-transform:uppercase;letter-spacing:.1em;
                      color:var(--text3);margin-bottom:4px;">{smeta['n']} · {smeta['label']}</div>
          <div style="font-size:11px;color:{text_c};font-family:var(--mono);line-height:1.5;min-height:16px;">
            {stage_state['text']}
          </div>
          <div style="position:absolute;right:10px;top:50%;transform:translateY(-50%);
                      font-size:14px;opacity:.5;">{smeta['icon']}</div>
        </div>
        """
        if sid != "learn":
            pipeline_html += '<div style="text-align:center;color:var(--text3);font-size:10px;line-height:1;">↓</div>'
    pipeline_html += "</div>"
    st.markdown(pipeline_html, unsafe_allow_html=True)

    # ── MCP Tools panel ──
    st.markdown("""
    <div style="padding:10px 16px;border-bottom:1px solid var(--border);border-top:1px solid var(--border);
                background:var(--surface);display:flex;align-items:center;justify-content:space-between;margin-top:4px;">
      <div style="display:flex;align-items:center;gap:8px;">
        <div style="width:6px;height:6px;border-radius:50%;background:var(--violet);"></div>
        <span style="font-family:var(--sans);font-size:11px;font-weight:700;
                     letter-spacing:.1em;text-transform:uppercase;color:var(--text2);">MCP Tool Calls</span>
      </div>
      <span style="font-size:9px;color:var(--text3);font-family:var(--mono);">Llamadas en tiempo real</span>
    </div>
    """, unsafe_allow_html=True)

    tool_calls = sim.get("tool_calls", [])
    if not tool_calls:
        st.markdown('<div style="padding:12px;color:var(--text3);font-size:10px;font-family:var(--mono);">Esperando ciclo del agente...</div>', unsafe_allow_html=True)
    else:
        tools_html = '<div style="padding:8px 12px;display:flex;flex-direction:column;gap:5px;max-height:220px;overflow-y:auto;">'
        for tc in tool_calls[-20:]:
            if tc["status"] == "called":
                bc, nc, sym = "var(--green)", "var(--green)", "✓"
            elif tc["status"] == "calling":
                bc, nc, sym = "var(--violet)", "var(--cyan)", "⟳"
            else:
                bc, nc, sym = "var(--bord2)", "var(--text2)", "·"
            tools_html += f"""
            <div style="background:var(--surf2);border:1px solid {bc};border-radius:5px;
                        padding:6px 10px;display:flex;align-items:center;gap:8px;">
              <span style="font-size:10px;font-weight:600;color:{nc};font-family:var(--mono);flex:1;">{tc['name']}</span>
              <span style="font-size:9px;color:var(--text3);font-family:var(--mono);flex:2;
                           white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{tc['args']}</span>
              <span style="font-size:14px;width:20px;text-align:center;">{sym}</span>
            </div>"""
        tools_html += "</div>"
        st.markdown(tools_html, unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# COLUMN 3 — LOG + PREFERENCES
# ═══════════════════════════════════════════════════════════════════════════════

LOG_STYLE = {
    "info":   ("#e2e8f0", "rgba(0,212,255,0.03)"),
    "action": ("#22c55e", "rgba(34,197,94,0.06)"),
    "policy": ("#f59e0b", "rgba(245,158,11,0.06)"),
    "learn":  ("#a78bfa", "rgba(124,58,237,0.07)"),
    "block":  ("#ef4444", "rgba(239,68,68,0.06)"),
    "mcp":    ("#00d4ff", "rgba(0,212,255,0.06)"),
}

with col_log:
    # Header
    lcol1, lcol2 = st.columns([3,1])
    with lcol1:
        st.markdown("""
        <div style="padding:10px 16px;border-bottom:1px solid var(--border);border-top:1px solid var(--border);
                    background:var(--surface);display:flex;align-items:center;gap:8px;">
          <div style="width:6px;height:6px;border-radius:50%;background:var(--green);"></div>
          <span style="font-family:var(--sans);font-size:11px;font-weight:700;
                       letter-spacing:.1em;text-transform:uppercase;color:var(--text2);">Log del Agente</span>
        </div>
        """, unsafe_allow_html=True)
    with lcol2:
        if st.button("🗑 Limpiar", key="clear_log"):
            sim["log"] = []
            st.rerun()

    # Log entries
    log_entries = sim.get("log", [])[-60:]
    log_html = '<div style="max-height:340px;overflow-y:auto;padding:8px;">'
    for entry in reversed(log_entries):
        color, bg = LOG_STYLE.get(entry["type"], LOG_STYLE["info"])
        log_html += f"""
        <div style="background:{bg};border-radius:4px;padding:4px 8px;margin-bottom:3px;
                    display:grid;grid-template-columns:auto 1fr;gap:6px;
                    animation:logIn .3s ease;font-family:var(--mono);font-size:10.5px;line-height:1.5;">
          <span style="color:var(--text3);white-space:nowrap;">{entry['time']}</span>
          <span style="color:{color};">{entry['msg']}</span>
        </div>"""
    log_html += "</div>"
    st.markdown(log_html, unsafe_allow_html=True)

    # Preferences table
    st.markdown("""
    <div style="border-top:1px solid var(--border);padding:10px 12px 4px;">
      <div style="font-size:9px;text-transform:uppercase;letter-spacing:.08em;
                  color:var(--text3);margin-bottom:8px;font-family:var(--mono);">
        Preferencias aprendidas (brillo %)
      </div>
    </div>
    """, unsafe_allow_html=True)

    buckets = ["morning", "afternoon", "night"]
    bucket_labels = {"morning": "Mañ", "afternoon": "Tar", "night": "Noc"}
    prefs = sim["preferences"]

    pref_html = '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:5px;padding:0 12px 12px;">'
    for rid, rmeta in ROOMS_META.items():
        for b in buckets:
            val = prefs[rid][b]
            pref_html += f"""
            <div style="background:var(--surf2);border:1px solid var(--bord2);border-radius:5px;
                        padding:6px;text-align:center;">
              <div style="font-size:8px;color:var(--text3);text-transform:uppercase;
                          letter-spacing:.06em;font-family:var(--mono);">{rmeta['label'][:3]}</div>
              <div style="font-size:8px;color:var(--text3);font-family:var(--mono);">{bucket_labels[b]}</div>
              <div style="font-size:16px;font-weight:700;font-family:var(--sans);
                          color:var(--cyan);line-height:1.1;">{val}%</div>
            </div>"""
    pref_html += "</div>"
    st.markdown(pref_html, unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# BOTTOM CONTROLS BAR
# ═══════════════════════════════════════════════════════════════════════════════

st.markdown('<div style="border-top:1px solid var(--border);background:var(--surface);padding:10px 20px;">', unsafe_allow_html=True)

bc1, bc2, bc3, bc4, bc5, bc6 = st.columns([2, 2, 2, 2, 2, 2], gap="small")

with bc1:
    if not sim["running"]:
        if st.button("▶ Iniciar Agente", key="btn_start", type="primary", use_container_width=True):
            sim["running"] = True
            engine.start()
            st.rerun()
    else:
        if st.button("■ Detener", key="btn_stop", use_container_width=True):
            sim["running"] = False
            engine.stop()
            st.rerun()

with bc2:
    speed_map = {"Lenta (4s)": 4.0, "Normal (2s)": 2.0, "Rápida (0.8s)": 0.8}
    speed_keys = list(speed_map.keys())
    cur_speed_label = next((k for k, v in speed_map.items() if abs(v - sim["speed"]) < 0.1), "Normal (2s)")
    chosen = st.selectbox("Velocidad", speed_keys, index=speed_keys.index(cur_speed_label), key="speed_sel", label_visibility="collapsed")
    if speed_map[chosen] != sim["speed"]:
        sim["speed"] = speed_map[chosen]
        engine.speed = sim["speed"]

with bc3:
    time_map = {"Mañana": "morning", "Tarde": "afternoon", "Noche": "night"}
    time_keys = list(time_map.keys())
    rev_map = {v: k for k, v in time_map.items()}
    cur_t = rev_map.get(sim["time_bucket"], "Noche")
    chosen_t = st.selectbox("Hora", time_keys, index=time_keys.index(cur_t), key="time_sel", label_visibility="collapsed")
    if time_map[chosen_t] != sim["time_bucket"]:
        sim["time_bucket"] = time_map[chosen_t]
        sim["log"].append({"type": "info", "time": datetime.now().strftime("%H:%M:%S"),
                           "msg": f"⏱ Hora cambiada → franja: {sim['time_bucket'].upper()}"})
        st.rerun()

with bc4:
    if st.button("① Auto-encendido", key="sc1", use_container_width=True):
        apply_scenario("auto_on", sim)
        if not sim["running"]:
            sim["running"] = True
            engine.start()
        st.rerun()

with bc5:
    if st.button("② Override usuario", key="sc2", use_container_width=True):
        apply_scenario("override", sim)
        if not sim["running"]:
            sim["running"] = True
            engine.start()
        st.rerun()

with bc6:
    sc_c1, sc_c2 = st.columns(2, gap="small")
    with sc_c1:
        if st.button("③ Auto-apagado", key="sc3", use_container_width=True):
            apply_scenario("auto_off", sim)
            if not sim["running"]:
                sim["running"] = True
                engine.start()
            st.rerun()
    with sc_c2:
        if st.button("④ Aprendizaje", key="sc4", use_container_width=True):
            apply_scenario("learn", sim)
            if not sim["running"]:
                sim["running"] = True
                engine.start()
            st.rerun()

st.markdown('</div>', unsafe_allow_html=True)
