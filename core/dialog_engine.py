# ==========================================================
# dialog_engine.py - Motor conversacional dual de Nacho (Evolución i3)
# Versión: estable con gpt-4o-mini (OpenAI >= 1.0)
# ==========================================================

import os
import json
import re
import random
from openai import OpenAI
from core import logger

# ==========================================================
# CONFIGURACIÓN GENERAL
# ==========================================================

# 💡 Coloca tu API Key real aquí (o en secrets.json si prefieres)
import os
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
client = OpenAI(api_key=OPENAI_API_KEY)

REQUIRED_SLOTS = [
    "Name",
    "Nombre de la empresa",
    "Email",
    "Solucion a implementar",
    "Duracion",
    "Precio",
    "Moneda"
]

OPTIONAL_SLOTS = [
    "Semanas piloto",
    "IVA",
    "Porcentaje de inicio",
    "Porcentaje al cierre",
    "Licencia a utilizar",
    "Versión",
    "Precio mensual por Usuario",
    "Precio Anual por usuario",
    "Moneda de las Licencias"
]

# ==========================================================
# PROCESADOR PRINCIPAL
# ==========================================================

def process_turn(slots: dict, user_text: str):
    """
    Procesa la entrada del usuario, detecta intención y genera respuesta.
    - Modo libre (GPT)
    - Modo propuesta (colecta de slots)
    """
    mode = slots.get("_mode", "free")

    # 1️⃣ MODO LIBRE
    if mode == "free":
        intent = detect_intent(user_text)
        if intent == "proposal":
            logger.log_sys("🎯 Intención detectada: solicitud de propuesta.")
            slots["_mode"] = "proposal"
            reply = (
                "Perfecto, puedo prepararte una propuesta personalizada. "
                "Solo necesito algunos datos básicos para adaptarla. ¿Podrías decirme tu nombre?"
            )
            logger.log_ai(reply)
            return reply, slots
        else:
            reply = free_talk(user_text)
            logger.log_ai(reply)
            return reply, slots

    # 2️⃣ MODO PROPUESTA
    elif mode == "proposal":
        reply, slots = collect_proposal_data(slots, user_text)
        logger.log_ai(reply)
        return reply, slots


# ==========================================================
# CONVERSACIÓN LIBRE (GPT-4O-MINI)
# ==========================================================

def free_talk(user_text: str) -> str:
    """
    Genera respuesta natural usando gpt-4o-mini.
    """
    try:
        system_prompt = """
        Eres Nacho, el asistente oficial de Evolución i3.
        Tu propósito es conversar de forma natural, cálida y profesional.
        Hablas como un asesor humano, no como un bot.
        Te especializas en automatización, inteligencia artificial, CRM,
        y en crear propuestas inteligentes para negocios.
        No pidas datos personales a menos que el usuario mencione que quiere una propuesta.
        """

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text}
            ],
            max_completion_tokens=300  # ✅ reemplazo correcto, sin "max_tokens"
        )

        reply = response.choices[0].message.content.strip()
        return reply

    except Exception as e:
        logger.log_sys(f"⚠️ Error al conectar con OpenAI: {e}")
        fallback_replies = [
            "Qué gusto hablar contigo. Soy Nacho, de Evolución i3. ¿En qué te puedo ayudar?",
            "Evolución i3 se especializa en crear soluciones inteligentes para empresas. ¿Te interesa conocer más?",
            "Diseñamos asistentes, automatizaciones y propuestas digitales para optimizar negocios."
        ]
        return random.choice(fallback_replies)


# ==========================================================
# DETECCIÓN DE INTENCIÓN
# ==========================================================

def detect_intent(user_text: str) -> str:
    """
    Detecta si el usuario quiere una propuesta/cotización o solo conversar.
    """
    keywords_proposal = [
        "propuesta", "cotización", "precio", "presupuesto", "demo",
        "plan", "servicio", "me interesa", "cuánto cuesta", "cuanto vale", "cotiza"
    ]
    for kw in keywords_proposal:
        if kw in user_text.lower():
            return "proposal"
    return "free"


# ==========================================================
# COLECCIÓN DE DATOS PARA PROPUESTA
# ==========================================================

def collect_proposal_data(slots: dict, user_text: str):
    """
    Colecta y valida los campos de la propuesta (modo estructurado).
    """
    detected_slot, value = detect_slot_from_text(user_text)

    if detected_slot and value:
        slots[detected_slot] = value
        logger.log_sys(f"✅ Detectado campo: {detected_slot} = {value}")

    missing = [s for s in REQUIRED_SLOTS if s not in slots or not slots[s]]

    if missing:
        next_slot = missing[0]
        reply = generate_reply(slots, next_slot)
        return reply, slots
    else:
        reply = (
            "Genial, ya tengo toda tu información. "
            "¿Deseas que genere tu propuesta ahora?"
        )
        return reply, slots


# ==========================================================
# DETECCIÓN Y VALIDACIÓN DE SLOTS
# ==========================================================

def detect_slot_from_text(text: str):
    """
    Detecta qué tipo de dato está dando el usuario.
    """
    text_lower = text.lower()

    # Nombre
    if "me llamo" in text_lower or "soy" in text_lower:
        name = text.split()[-1].capitalize()
        return "Name", name

    # Empresa
    if "empresa" in text_lower or "trabajo en" in text_lower:
        match = re.search(r"(empresa|trabajo en)\s+([A-Za-z0-9\s]+)", text_lower)
        if match:
            company = match.group(2).strip().title()
            return "Nombre de la empresa", company

    # Email
    match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    if match:
        return "Email", match.group(0)

    # Precio
    match = re.search(r"(\d{3,}(?:[.,]\d{3})*)", text)
    if match:
        price = match.group(1).replace(",", "")
        return "Precio", price

    # Moneda
    if "usd" in text_lower or "dólar" in text_lower:
        return "Moneda", "USD"
    if "mxn" in text_lower or "peso" in text_lower:
        return "Moneda", "MXN"

    # Duración
    if "semana" in text_lower or "mes" in text_lower:
        return "Duracion", text

    # Solución
    if "implement" in text_lower or "solución" in text_lower:
        return "Solucion a implementar", text

    return None, None


# ==========================================================
# RESPUESTA AUTOMÁTICA SEGÚN SLOT FALTANTE
# ==========================================================

def generate_reply(slots: dict, missing_slot: str) -> str:
    """
    Genera la respuesta siguiente según el campo faltante.
    """
    name = slots.get("Name", "")
    prompts = {
        "Name": "¿Podrías decirme tu nombre?",
        "Nombre de la empresa": f"Perfecto {name}, ¿con qué empresa estás hoy?",
        "Email": "¿Podrías darme un correo de contacto?",
        "Solucion a implementar": "¿Qué solución te gustaría implementar o automatizar?",
        "Duracion": "¿Cuánto tiempo estimas que durará el proyecto?",
        "Precio": "¿Tienes un presupuesto estimado o monto en mente?",
        "Moneda": "¿En qué moneda manejaremos la propuesta, MXN o USD?"
    }
    return prompts.get(missing_slot, "¿Podrías especificar un poco más sobre eso?")


# ==========================================================
# VERIFICAR COMPLECIÓN DE SLOTS
# ==========================================================

def are_required_slots_filled(slots: dict) -> bool:
    """Devuelve True si todos los slots obligatorios tienen valor."""
    for s in REQUIRED_SLOTS:
        if s not in slots or not slots[s]:
            return False
    return True
