# apps/blog_auth/services_whatsapp.py
import re
import requests
from django.conf import settings


def normalizar_whatsapp_ar(tel: str) -> str:
    """
    Convierte un teléfono a formato WhatsApp AR en E.164: +549XXXXXXXXXX
    Acepta '3644555555', '+54 9 3644 555555', etc.
    """
    digits = re.sub(r"\D", "", tel or "")
    if not digits:
        return ""

    # Si ya viene con 54...
    if digits.startswith("54"):
        # Aseguramos el 9 después de 54
        if not digits.startswith("549"):
            digits = "549" + digits[2:]
        return "+" + digits

    # Si viene sin país
    return "+549" + digits


def enviar_clave_por_whatsapp(tel: str, password: str, dni: str = "", nombre: str = "") -> bool:
    url = (getattr(settings, "N8N_WHATSAPP_WEBHOOK_URL", "") or "").strip()
    token = (getattr(settings, "N8N_WHATSAPP_WEBHOOK_TOKEN", "") or "").strip()

    if not url:
        return False

    to = normalizar_whatsapp_ar(tel)
    if not to:
        return False

    text = (
        f"🐆 MercadoChat\n"
        f"Nombre: {nombre}\n"
        f"DNI: {dni}\n"
        f"Contraseña: {password}\n"
        f"🛒 Guarda la Contraseña para ingresar.\n"
        f"www.mercadochat.com.ar"
    )

    payload = {
        "event": "django.password",
        "to": to,
        "text": text,  # en n8n usás 'text'
    }

    headers = {"Content-Type": "application/json"}
    if token:
        # ✅ mandamos en formato estándar (y en minúscula por compatibilidad)
        headers["X-Token"] = token
        headers["x-token"] = token

    try:
        r = requests.post(url, json=payload, headers=headers, timeout=20)
        return 200 <= r.status_code < 300
    except Exception:
        return False