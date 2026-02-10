import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q

# =========================
# POST a n8n
# =========================
def _post_n8n(payload: dict) -> None:
    url = getattr(settings, "N8N_TURNO_WEBHOOK_URL", "") or ""
    token = getattr(settings, "N8N_TURNO_WEBHOOK_TOKEN", "") or ""
    if not url:
        return

    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Token"] = token

    try:
        requests.post(url, json=payload, headers=headers, timeout=4)
    except Exception:
        # no cortamos el flujo del sistema por un fallo de red
        pass


# =========================
# Cliente: buscar por DNI/CUIL
# =========================
def _dni_variants(dni_raw: str) -> tuple[str, str]:
    """
    Devuelve (digits, dni8) donde:
    - digits = solo números del valor original
    - dni8 = si es CUIL (11) toma los 8 del medio; sino intenta 8 últimos si > 8; sino digits
    """
    dni_raw = (dni_raw or "").strip()
    digits = "".join(ch for ch in dni_raw if ch.isdigit())

    if not digits:
        return "", ""

    if len(digits) == 11:
        dni8 = digits[2:10]
    elif len(digits) > 8:
        dni8 = digits[-8:]
    else:
        dni8 = digits

    return digits, dni8


def _cliente_data(turno) -> dict:
    """
    Devuelve:
    {
      "cliente": "Apellido Nombre" | "—",
      "nombre": "Nombre" | "",
      "apellido": "Apellido" | ""
    }
    """
    dni_raw = str(getattr(turno, "dni", "") or "").strip()
    digits, dni8 = _dni_variants(dni_raw)

    if not digits and not dni_raw:
        return {"cliente": "—", "nombre": "", "apellido": ""}

    User = get_user_model()

    q = Q()
    # exactos
    if digits:
        q |= Q(dni_usuario=digits) | Q(username=digits)
    if dni8 and dni8 != digits:
        q |= Q(dni_usuario=dni8) | Q(username=dni8)

    # contains (fallback)
    if dni8:
        q |= Q(dni_usuario__contains=dni8) | Q(username__contains=dni8)

    u = User.objects.filter(q).only("first_name", "last_name").first()

    if not u:
        return {"cliente": "—", "nombre": "", "apellido": ""}

    nombre = (getattr(u, "first_name", "") or "").strip()
    apellido = (getattr(u, "last_name", "") or "").strip()

    cliente = (f"{apellido} {nombre}".strip()) or "—"
    return {"cliente": cliente, "nombre": nombre, "apellido": apellido}


# =========================
# Texto final WhatsApp
# =========================

def _build_text(turno, titulo: str, operacion_mp: str = "") -> str:
    motivo = getattr(getattr(turno, "motivo", None), "nombre", "") if getattr(turno, "motivo", None) else ""
    fecha = turno.fecha.isoformat() if getattr(turno, "fecha", None) else ""
    hora = turno.hora.strftime("%H:%M") if getattr(turno, "hora", None) else ""

    cd = _cliente_data(turno)

    extra = f"\nN° Operación MP: {operacion_mp}" if operacion_mp else ""

    return (
        f"{titulo}\n"
        f"Cliente: {cd['cliente']}\n"
        f"DNI/CUIL: {getattr(turno, 'dni', '')}\n"
        f"Código: {turno.pk}\n"
        f"Motivo: {motivo or '—'}\n"
        f"Fecha: {fecha or '—'}\n"
        f"Hora: {hora or '—'}"
        f"{extra}"
    )

# =========================
# Eventos públicos
# =========================
def notificar_turno_pagado(turno, payment_id=None, payment_status=None) -> None:
    cd = _cliente_data(turno)
    operacion_mp = str(payment_id) if payment_id else ""

    payload = {
        "event": "turno_pagado",
        "turno_id": str(turno.pk),
        "dni": getattr(turno, "dni", ""),
        "motivo": getattr(getattr(turno, "motivo", None), "nombre", "") if getattr(turno, "motivo", None) else "",
        "oficina": getattr(getattr(turno, "oficina", None), "nombre", "") if getattr(turno, "oficina", None) else "",
        "fecha": turno.fecha.isoformat() if getattr(turno, "fecha", None) else "",
        "hora": turno.hora.strftime("%H:%M") if getattr(turno, "hora", None) else "",
        "payment_id": str(payment_id) if payment_id else "",
        "payment_status": payment_status or "",

        # ✅ Campos extra para n8n si querés armar el mensaje ahí
        "cliente": cd["cliente"],
        "nombre": cd["nombre"],
        "apellido": cd["apellido"],

        # ✅ Texto final listo para WhatsApp
        "text": _build_text(turno, "✅ Turno PAGADO y confirmado", operacion_mp=operacion_mp),

        
    }
    _post_n8n(payload)


def notificar_turno_cancelado(turno, origen: str = "usuario") -> None:
    cd = _cliente_data(turno)

    payload = {
        "event": "turno_cancelado",
        "origen": origen,
        "turno_id": str(turno.pk),
        "dni": getattr(turno, "dni", ""),
        "motivo": getattr(getattr(turno, "motivo", None), "nombre", "") if getattr(turno, "motivo", None) else "",
        "oficina": getattr(getattr(turno, "oficina", None), "nombre", "") if getattr(turno, "oficina", None) else "",
        "fecha": turno.fecha.isoformat() if getattr(turno, "fecha", None) else "",
        "hora": turno.hora.strftime("%H:%M") if getattr(turno, "hora", None) else "",
        "estado": getattr(turno, "estado", "CANCELADO"),

        # ✅ Campos extra para n8n
        "cliente": cd["cliente"],
        "nombre": cd["nombre"],
        "apellido": cd["apellido"],

        # ✅ Texto final
        "text": _build_text(turno, "❌ Turno CANCELADO y confirmado"),
    }
    _post_n8n(payload)