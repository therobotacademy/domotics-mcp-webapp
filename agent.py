"""
agent.py — AgentEngine

Runs in a background thread. Each cycle it:
  1. MCP Discovery
  2. World Model (reads sensors)
  3. Policy Engine (guardrails)
  4. Planner (decision logic)
  5. Executor (MCP tool calls → mutates sim state)
  6. Preference Learner

State mutations go directly into the shared `sim` dict, which Streamlit
reads on each auto-refresh rerun.
"""

import threading
import time
from datetime import datetime
from typing import Optional

ROOMS_META = {
    "salon":      "Salón",
    "dormitorio": "Dormitorio",
    "cocina":     "Cocina",
    "pasillo":    "Pasillo",
}

TIME_BUCKETS = {
    "morning":   {"label": "MAÑANA",  "max_brightness": 90},
    "afternoon": {"label": "TARDE",   "max_brightness": 80},
    "night":     {"label": "NOCHE",   "max_brightness": 40},
}


def _ts() -> str:
    return datetime.now().strftime("%H:%M:%S")


class AgentEngine:
    """Encapsulates the agent loop. Thread-safe writes to sim dict."""

    def __init__(self, sim: dict):
        self.sim    = sim
        self.speed  = sim.get("speed", 2.0)
        self._stop  = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # ── lifecycle ──────────────────────────────────────────────────────────────

    def start(self):
        """Start background agent thread if not already running."""
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    # ── main loop ──────────────────────────────────────────────────────────────

    def _loop(self):
        while not self._stop.is_set() and self.sim.get("running", False):
            self.speed = self.sim.get("speed", 2.0)
            try:
                self._cycle()
            except Exception as e:
                self._log("block", f"❌ Error en ciclo: {e}")
            # Wait between cycles, checking stop frequently
            elapsed = 0.0
            interval = 0.1
            while elapsed < self.speed and not self._stop.is_set() and self.sim.get("running", False):
                time.sleep(interval)
                elapsed += interval

    # ── one full agent cycle ───────────────────────────────────────────────────

    def _cycle(self):
        sim  = self.sim
        sp   = self.speed   # use as timing reference (not actual sleep — we're reactive)

        sim["cycle"] += 1
        sim["tool_calls"] = []
        self._reset_pipeline()

        # Small real sleeps to give the UI time to show stage transitions
        step = max(0.08, self.speed * 0.06)

        # ── 1. MCP Discovery ─────────────────────────────────────────────────
        self._set_stage("discover", "active", "Descubriendo tools del servidor MCP...")
        time.sleep(step)
        self._tool_call("list_tools()", "→", "{ read_sensor, get_device_state, set_room_lights, set_scene }", "called")
        self._tool_call("describe_home()", "→", "{ rooms: [salon, dormitorio, cocina, pasillo] }", "called")
        self._set_stage("discover", "done", "4 tools disponibles · 4 habitaciones mapeadas")
        self._log("mcp", "🔍 list_tools() → 4 MCP tools descubiertas")
        time.sleep(step)

        # ── 2. World Model ────────────────────────────────────────────────────
        self._set_stage("world", "active", "Leyendo sensores via MCP read_sensor()...")
        state_lines = []
        for rid in ROOMS_META:
            r = sim["rooms"][rid]
            self._tool_call(f"read_sensor(pir_{rid})", "→",
                            "1 (presencia)" if r["occupied"] else "0 (sin mov.)", "called")
            self._tool_call(f"read_sensor(lux_{rid})", "→", f"{r['lux']} lux", "called")
            state_lines.append(f"{rid}: {'OCUPADO' if r['occupied'] else 'vacío'} · {r['lux']}lux")
        time.sleep(step)
        self._set_stage("world", "done", " | ".join(state_lines))
        self._log("info", f"🌐 World model actualizado · franja: {sim['time_bucket']}")

        # ── 3. Policy Engine ──────────────────────────────────────────────────
        time.sleep(step * 0.5)
        self._set_stage("policy", "active", "Evaluando guardarraíles...")
        time.sleep(step)

        now_ts = time.time()
        blocked_rooms = []
        for rid in ROOMS_META:
            r = sim["rooms"][rid]
            if now_ts < r["override_until"]:
                blocked_rooms.append(rid)
                rem = int(r["override_until"] - now_ts)
                self._log("policy", f"🛡️ POLICY: {rid} bloqueado por override del usuario ({rem}s)")
            elif r["lux"] > 200 and r["occupied"]:
                blocked_rooms.append(rid)

        if blocked_rooms:
            self._set_stage("policy", "blocked",
                            f"⚠ Bloqueado: {', '.join(blocked_rooms)} → override")
        else:
            self._set_stage("policy", "done", "✓ Sin bloqueos · proceder")

        # ── 4. Planner ────────────────────────────────────────────────────────
        time.sleep(step * 0.5)
        self._set_stage("planner", "active", "Razonando sobre habitaciones...")
        time.sleep(step * 1.2)

        plans = []
        max_bri = TIME_BUCKETS[sim["time_bucket"]]["max_brightness"]
        now_ts  = time.time()

        for rid in ROOMS_META:
            if rid in blocked_rooms:
                continue
            r    = sim["rooms"][rid]
            pref = sim["preferences"][rid][sim["time_bucket"]]
            target = min(pref, max_bri)

            if r["occupied"] and r["lux"] < 150 and not r["is_on"]:
                plans.append({"rid": rid, "action": "turn_on", "brightness": target,
                               "reason": f"presencia + lux bajo ({r['lux']})"})
            elif r["occupied"] and r["lux"] < 150 and r["is_on"] and abs(r["brightness"] - target) > 5:
                plans.append({"rid": rid, "action": "adjust", "brightness": target,
                               "reason": f"ajuste de brillo (pref: {pref}%)"})
            elif not r["occupied"] and r["is_on"]:
                if r["pending_off_since"] == 0.0:
                    sim["rooms"][rid]["pending_off_since"] = now_ts
                    plans.append({"rid": rid, "action": "wait_off",
                                  "reason": "sin presencia → esperando histeresis 3s"})
                elif now_ts - r["pending_off_since"] > 3.0:
                    plans.append({"rid": rid, "action": "turn_off",
                                  "reason": "sin presencia sostenida → apagar"})
                    sim["rooms"][rid]["pending_off_since"] = 0.0
            elif r["occupied"] and r["is_on"]:
                plans.append({"rid": rid, "action": "ok",
                               "reason": f"confort OK ({r['brightness']}%)"})
            else:
                sim["rooms"][rid]["pending_off_since"] = 0.0

        plan_summary = ", ".join(f"{p['rid']}→{p['action']}" for p in plans) or "sin cambios"
        self._set_stage("planner", "done", f"Plan: {plan_summary}")
        self._log("info", f"🧠 Planner: {len(plans)} acciones planificadas")

        # ── 5. Executor ───────────────────────────────────────────────────────
        time.sleep(step * 0.5)
        self._set_stage("executor", "active", "Ejecutando via MCP set_room_lights()...")
        actions = 0

        for plan in plans:
            rid  = plan["rid"]
            name = ROOMS_META[rid]
            if plan["action"] == "turn_on":
                self._tool_call(f"set_room_lights({rid})",
                                f"on=true, brightness={plan['brightness']}", "", "calling")
                time.sleep(step * 0.4)
                sim["rooms"][rid]["is_on"]     = True
                sim["rooms"][rid]["brightness"] = plan["brightness"]
                self._mark_last_tool_called()
                self._log("action", f"💡 {name}: ENCENDIDO al {plan['brightness']}% — {plan['reason']}")
                actions += 1
            elif plan["action"] == "adjust":
                self._tool_call(f"set_room_lights({rid})",
                                f"brightness={plan['brightness']}", "", "calling")
                time.sleep(step * 0.35)
                sim["rooms"][rid]["brightness"] = plan["brightness"]
                self._mark_last_tool_called()
                self._log("action", f"🔆 {name}: ajuste → {plan['brightness']}% — {plan['reason']}")
                actions += 1
            elif plan["action"] == "turn_off":
                self._tool_call(f"set_room_lights({rid})", "on=false", "", "calling")
                time.sleep(step * 0.35)
                sim["rooms"][rid]["is_on"]     = False
                sim["rooms"][rid]["brightness"] = 0
                self._mark_last_tool_called()
                self._log("action", f"🌑 {name}: APAGADO — {plan['reason']}")
                actions += 1
            elif plan["action"] == "wait_off":
                self._log("policy", f"⏳ {name}: sin presencia, esperando histeresis...")

        if actions == 0 and any(p["action"] == "ok" for p in plans):
            self._log("info", "✓ Sin cambios necesarios — sistema en estado confort")

        self._set_stage("executor", "done", f"{actions} herramientas MCP ejecutadas")

        # ── 6. Preference Learner ─────────────────────────────────────────────
        time.sleep(step * 0.5)
        self._set_stage("learn", "active", "Comprobando feedback del usuario...")
        time.sleep(step * 0.4)
        self._set_stage("learn", "done", "Preferencias actualizadas en DB")

        self._log("info", f"─── Ciclo {sim['cycle']} completado ─────────────────")

    # ── helpers ────────────────────────────────────────────────────────────────

    def _set_stage(self, stage: str, status: str, text: str):
        self.sim["pipeline"][stage] = {"status": status, "text": text}

    def _reset_pipeline(self):
        for s in ["discover", "world", "policy", "planner", "executor", "learn"]:
            self.sim["pipeline"][s] = {"status": "idle", "text": "—"}
        self.sim["pipeline"]["discover"]["text"] = "Iniciando ciclo..."

    def _tool_call(self, name: str, args: str, result: str, status: str):
        self.sim["tool_calls"].append({
            "name": name, "args": f"{args} {result}".strip(), "status": status
        })

    def _mark_last_tool_called(self):
        tcs = self.sim["tool_calls"]
        if tcs:
            tcs[-1]["status"] = "called"

    def _log(self, log_type: str, msg: str):
        entry = {"type": log_type, "time": _ts(), "msg": msg}
        self.sim["log"].append(entry)
        # Keep at most 100 entries
        if len(self.sim["log"]) > 100:
            self.sim["log"] = self.sim["log"][-100:]
