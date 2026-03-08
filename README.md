# AGENT·HOME — Simulador MCP (Streamlit)

Simulador interactivo de un agente domótico inteligente que gestiona
iluminación por habitaciones usando MCP Tools.

## Requisitos

```bash
pip install streamlit streamlit-autorefresh
```

## Arrancar

```bash
streamlit run app.py
```

Se abre en http://localhost:8501

## Estructura

```
simulator/
├── app.py          # UI Streamlit (layout, controles, rendering)
├── agent.py        # Motor del agente (hilo de fondo, ciclo de 6 etapas)
├── state.py        # Estado compartido + lógica de escenarios
├── requirements.txt
└── README.md
```

## Funcionalidad

- **4 habitaciones** con Digital Twin: PIR, LUX, brillo, estado encendido
- **Pipeline del agente** con 6 etapas animadas en tiempo real:
  1. MCP Discovery
  2. World Model / State Builder
  3. Policy Engine (guardarraíles)
  4. Planner (razonamiento)
  5. Executor → MCP tool calls
  6. Preference Learner
- **MCP Tool Calls** visibles en tiempo real (calling → called)
- **Log estructurado** con código de colores por tipo
- **Preferencias aprendidas** (tabla brillo % que converge con EWMA α=0.3)
- **Controles de usuario**: presencia, override manual, slider de brillo
- **4 escenarios de demo**: auto-encendido, override, auto-apagado, aprendizaje
- **Velocidad ajustable**: 0.8s / 2s / 4s por ciclo
- **Franja horaria**: mañana / tarde / noche (afecta brillo máximo y preferencias)
