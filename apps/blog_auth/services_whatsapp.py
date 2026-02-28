# apps/blog_auth/services_whatsapp.py
import re
import requests
from django.conf import settings

def normalizar_whatsapp_ar(tel: str) -> str:
    """
    Convierte un teléfono a formato WhatsApp AR: 549XXXXXXXXXX
    Acepta '3644555555', '+54 9 3644 555555', etc.
    """
    digits = re.sub(r"\D", "", tel or "")
    if not digits:
        return ""
    # Si ya viene con 54...
    if digits.startswith("54"):
        # aseguramos el 9 después de 54
        if not digits.startswith("549"):
            digits = "549" + digits[2:]
        return digits
    # si viene sin país
    return "549" + digits


#----------------Enviar_clave_por_whatsapp-----------------------------

import requests
from django.conf import settings

def enviar_clave_por_whatsapp(tel: str, password: str, dni: str = "", nombre: str = "") -> bool:
    url = getattr(settings, "N8N_WHATSAPP_WEBHOOK_URL", "")
    token = getattr(settings, "N8N_WHATSAPP_WEBHOOK_TOKEN", "")

    if not url:
        return False

    to = normalizar_whatsapp_ar(tel)
    if not to:
        return False

    text = (
        f"✅ Registro Salud Animal\n"
        f"Nombre: {nombre}\n"
        f"DNI: {dni}\n"
        f"Contraseña: {password}\n"
        f"⚠️ Guardala para ingresar."
    )

    payload = {
        "event": "django.password",
        "to": to,
        "text": text,   # 👈 IMPORTANTE: en n8n vos usás 'text'
    }

    headers = {"Content-Type": "application/json"}
    if token:
        headers["x-token"] = token  # (si querés validarlo en n8n)

    try:
        r = requests.post(url, json=payload, headers=headers, timeout=10)
        return r.status_code in (200, 201, 202)
    except Exception:
        return False