# -*- coding: utf-8 -*-
import os
import json
import requests
from typing import Any, Dict, Tuple
from flask import Flask, request, jsonify, Request

# ============================================================
# ⚙️ CONFIGURACIÓN BASE DESDE .env
# ============================================================
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL   = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
OPENAI_BASE    = os.getenv("OPENAI_BASE", "https://api.openai.com/v1").strip()
ZOHO_FLOW_WEBHOOK = os.getenv("ZOHO_FLOW_WEBHOOK", "").strip()
WRITER_DOC_ID  = os.getenv("WRITER_DOC_ID", "").strip()

# ============================================================
# 🔧 FUNCIONES AUXILIARES
# ============================================================
def _coerce_json_like(req: Request) -> Dict[str, Any]:
    """Permite aceptar JSON o form-urlencoded desde SalesIQ o tests"""
    data = req.get_json(silent=True)
    if isinstance(data, dict):
        return data
    try:
        form = req.form
        if form:
            return {k: v for k, v in form.items()}
    except Exception:
        pass
    try:
        raw = (req.get_data(as_text=True) or "").strip()
        if raw:
            return json.loads(raw)
    except Exception:
        pass
    return {}

def _json_extract(s: str):
    """Intenta decodificar JSON limpio del texto del modelo."""
    if not s:
        return None
    try:
        return json.loads(s)
    except Exception:
        a = s.find("{"); b = s.rfind("}")
        if a != -1 and b != -1 and b > a:
            try:
                return json.loads(s[a:b+1])
            except Exception:
                return None
    return None

# ============================================================
# 🧠 PROMPTS IA
# ============================================================
def _compose_system() -> str:
    return (
        "Eres un asistente corporativo de Evolución i3. "
        "Redacta propuestas ejecutivas en español con tono profesional, "
        "incluyendo Objetivo, Alcance, Entregables, Plan, Costos, Beneficios y Cierre. "
        "Usa formato claro y con viñetas si aplica."
    )

def _compose_user(data: Dict[str, Any]) -> str:
    return f"""
Devuelve SOLO un JSON válido (sin texto adicional). Llena todos los campos.

Campos requeridos:
OBJETIVO, INTRO_BREVE, ALCANCE_TEXTO_GENERAL, ALCANCE, BENEFICIOS,
ENTREGABLES (lista de 10 objetos con NOMBRE y CRITERIOS_ACEPTACION),
PLAN_IMPL_FASES (lista de 7 objetos con NOMBRE, SEMANAS, ACTIVIDADES, ENTREGABLES_FASE),
CONDICIONES, CIERRE.

Contexto del Lead:
- Cliente: {data.get("Name")}
- Empresa: {data.get("Company")}
- Solución: {data.get("Solucion a implementar")}
- Duración: {data.get("Duracion")} semanas
- Piloto: {data.get("Semanas piloto")}
- Precio: {data.get("Moneda")} {data.get("Precio")}
- Pagos: {data.get("Porcentaje de inicio")}% inicial / {data.get("Porcentaje al cierre")}% final
- Licencia: {data.get("Licencia a utilizar")} ({data.get("Versión")})
- Precio usuario: {data.get("Precio mensual por Usuario")}/mes o {data.get("Precio Anual por usuario")}/año
"""

# ============================================================
# 🤖 GENERADOR DE CAMPOS VIA OPENAI
# ============================================================
def _build_fields_from_request(data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    if not (OPENAI_API_KEY and OPENAI_API_KEY.startswith("sk-")):
        return {"ok": False, "error": "OPENAI_API_KEY inválida"}, 500

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json"
    }
    body = {
        "model": OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": _compose_system()},
            {"role": "user", "content": _compose_user(data)}
        ],
        "temperature": 0.3,
        "max_tokens": 1800
    }

    try:
        r = requests.post(f"{OPENAI_BASE}/chat/completions", headers=headers, json=body, timeout=120)
    except requests.exceptions.RequestException as e:
        return {"ok": False, "error": "Error conexión OpenAI", "details": str(e)}, 502

    if r.status_code != 200:
        return {"ok": False, "error": "OpenAI no respondió 200", "body": r.text[:800]}, 502

    out = r.json()
    ai_raw = out["choices"][0]["message"]["content"]
    ai = _json_extract(ai_raw) or {}
    return {"ok": True, "fields": ai, "model_used": out.get("model")}, 200

# ============================================================
# 🌐 ENVÍO A ZOHO FLOW
# ============================================================
def _send_to_flow(fields: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Envía el payload al Webhook de Zoho Flow (maneja merge, correo y CRM)."""
    if not ZOHO_FLOW_WEBHOOK:
        return {"ok": False, "error": "Falta ZOHO_FLOW_WEBHOOK"}, 500
    payload = {"data": fields, "writer_doc_id": WRITER_DOC_ID}
    try:
        resp = requests.post(ZOHO_FLOW_WEBHOOK, json=payload, timeout=60)
    except requests.exceptions.RequestException as e:
        return {"ok": False, "error": "Error al enviar a Flow", "details": str(e)}, 502

    if resp.status_code != 200:
        return {"ok": False, "error": "Flow no respondió 200", "body": resp.text[:1000]}, 502

    return {"ok": True, "flow_response": resp.text}, 200

# ============================================================
# 🧩 FLASK APP
# ============================================================
app = Flask(__name__)

@app.route("/", methods=["GET"])
def root():
    return jsonify({"status": "ok", "message": "Evolución IA3 API activa"}), 200

# ------------------------------------------------------------
# 🧠 Endpoint principal: IA → Flow → Writer
# ------------------------------------------------------------
@app.route("/proposal-link", methods=["POST"])
def proposal_link_route():
    data = _coerce_json_like(request)
    if not data:
        return jsonify({"ok": False, "error": "Body vacío o no JSON"}), 400

    # 1️⃣ Generar campos con IA
    resp_fields, status_fields = _build_fields_from_request(data)
    if status_fields != 200 or not resp_fields.get("ok"):
        return jsonify({"ok": False, "step": "fields", "details": resp_fields}), status_fields

    fields = resp_fields.get("fields", {})

    # 2️⃣ Enviar a Zoho Flow
    resp_flow, status_flow = _send_to_flow(fields)
    if status_flow != 200 or not resp_flow.get("ok"):
        return jsonify({"ok": False, "step": "flow", "details": resp_flow}), status_flow

    return jsonify({
        "ok": True,
        "step": "completed",
        "model_used": resp_fields.get("model_used"),
        "flow_response": resp_flow.get("flow_response")
    }), 200

# ------------------------------------------------------------
# 🧪 Test directo del Webhook (sin IA)
# ------------------------------------------------------------
@app.route("/send-direct", methods=["POST"])
def send_direct_route():
    data = _coerce_json_like(request)
    if not data:
        return jsonify({"ok": False, "error": "Body vacío"}), 400
    resp_flow, status_flow = _send_to_flow(data)
    return jsonify(resp_flow), status_flow

# ============================================================
# ▶️ MAIN
# ============================================================
if __name__ == "__main__":
    port = int(os.getenv("PORT", "52000"))
    app.run(host="0.0.0.0", port=port, debug=os.getenv("DEBUG", "false").lower() == "true")
