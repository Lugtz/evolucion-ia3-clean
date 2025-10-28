# ==========================================================
# logger.py - Módulo de registro para CEREBRO_STAND_V2
# Maneja la salida visual en consola y guarda logs en archivo
# ==========================================================

import os
import datetime
import json

# Crear carpeta si no existe
os.makedirs("data/logs", exist_ok=True)

# ==========================================================
# Función auxiliar: escribe logs en archivo diario
# ==========================================================
def _write_log(prefix: str, message: str):
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    filename = f"data/logs/{today}.log"

    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    line = f"[{timestamp}] {prefix} {message}\n"

    with open(filename, "a", encoding="utf-8") as f:
        f.write(line)


# ==========================================================
# Logs de consola con color y formato
# ==========================================================

def log_sys(message: str):
    """Mensajes del sistema"""
    print(f"\033[94m[SYS]\033[0m {message}")
    _write_log("[SYS]", message)


def log_user(message: str):
    """Mensajes del usuario"""
    print(f"\033[92m[TÚ]\033[0m {message}")
    _write_log("[TÚ]", message)


def log_ai(message: str):
    """Mensajes del asistente"""
    print(f"\033[96m[IA]\033[0m {message}")
    _write_log("[IA]", message)


def log_slot_state(slots: dict):
    """Imprime el estado actual de los datos capturados"""
    if not slots:
        return
    print(f"\033[93m[SLOT]\033[0m {json.dumps(slots, ensure_ascii=False)}")
    _write_log("[SLOT]", json.dumps(slots, ensure_ascii=False))
