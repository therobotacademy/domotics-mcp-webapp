"""
state.py — Shared simulation state and scenario logic
"""

import time
from datetime import datetime


def init_state() -> dict:
    """Return a fresh simulation state dict."""
    return {
        "running": False,
        "cycle": 0,
        "speed": 2.0,
        "time_bucket": "night",

        "rooms": {
            "salon": {
                "occupied": True,
                "lux": 38,
                "is_on": False,
                "brightness": 0,
                "override_until": 0.0,
                "pending_off_since": 0.0,
            },
            "dormitorio": {
                "occupied": False,
                "lux": 12,
                "is_on": False,
                "brightness": 0,
                "override_until": 0.0,
                "pending_off_since": 0.0,
            },
            "cocina": {
                "occupied": False,
                "lux": 55,
                "is_on": True,
                "brightness": 70,
                "override_until": 0.0,
                "pending_off_since": 0.0,
            },
            "pasillo": {
                "occupied": False,
                "lux": 8,
                "is_on": False,
                "brightness": 0,
                "override_until": 0.0,
                "pending_off_since": 0.0,
            },
        },

        "preferences": {
            "salon":      {"morning": 70, "afternoon": 80, "night": 30},
            "dormitorio": {"morning": 55, "afternoon": 65, "night": 20},
            "cocina":     {"morning": 85, "afternoon": 85, "night": 50},
            "pasillo":    {"morning": 60, "afternoon": 60, "night": 25},
        },

        # Pipeline: stage_id -> {status, text}
        "pipeline": {
            "discover": {"status": "idle", "text": "Esperando ciclo..."},
            "world":    {"status": "idle", "text": "—"},
            "policy":   {"status": "idle", "text": "—"},
            "planner":  {"status": "idle", "text": "—"},
            "executor": {"status": "idle", "text": "—"},
            "learn":    {"status": "idle", "text": "—"},
        },

        # MCP tool call log for current cycle
        "tool_calls": [],

        # Agent log entries
        "log": [
            {"type": "info",  "time": _ts(), "msg": "═══════════════════════════════════════"},
            {"type": "info",  "time": _ts(), "msg": "  AGENT·HOME — Simulador MCP v1.0"},
            {"type": "info",  "time": _ts(), "msg": "═══════════════════════════════════════"},
            {"type": "info",  "time": _ts(), "msg": "→ Pulsa ▶ Iniciar Agente para comenzar"},
            {"type": "info",  "time": _ts(), "msg": "→ Usa los botones de escenario para demo rápida"},
            {"type": "info",  "time": _ts(), "msg": "→ El slider de brillo simula corrección humana"},
            {"type": "mcp",   "time": _ts(), "msg": "→ MCP Tools: read_sensor · get_device_state · set_room_lights · set_scene"},
        ],
    }


def get_state(sim: dict) -> dict:
    """Return a shallow snapshot (rooms are dicts, safe to read)."""
    return sim


def apply_scenario(name: str, sim: dict) -> None:
    """Apply a demo scenario to the shared sim state in-place."""
    ts = _ts()
    rooms = sim["rooms"]

    sim["log"].append({"type": "info", "time": ts,
                       "msg": f"══════ ESCENARIO: {name.upper()} ══════"})

    if name == "auto_on":
        rooms["salon"].update({
            "occupied": True, "lux": 38,
            "is_on": False, "brightness": 0, "override_until": 0.0,
        })
        sim["time_bucket"] = "night"
        sim["log"].append({"type": "info", "time": ts,
                           "msg": "→ Salón: presencia + lux bajo + noche. El agente DEBE encender."})

    elif name == "override":
        rooms["salon"].update({
            "occupied": True, "is_on": False,
            "override_until": time.time() + 15.0,
        })
        sim["log"].append({"type": "policy", "time": ts,
                           "msg": "→ Override activo en salón. El agente NO debe tocar la luz durante 15s."})

    elif name == "auto_off":
        rooms["dormitorio"].update({
            "occupied": False, "is_on": True, "brightness": 30,
            "pending_off_since": 0.0, "override_until": 0.0,
        })
        sim["log"].append({"type": "info", "time": ts,
                           "msg": "→ Dormitorio encendido sin presencia. El agente apagará con histeresis."})

    elif name == "learn":
        rooms["dormitorio"].update({
            "occupied": True, "is_on": True, "brightness": 20,
        })
        sim["time_bucket"] = "night"
        sim["log"].append({"type": "learn", "time": ts,
                           "msg": "→ Ajusta el slider del dormitorio varias veces. La preferencia aprende."})


def _ts() -> str:
    return datetime.now().strftime("%H:%M:%S")
