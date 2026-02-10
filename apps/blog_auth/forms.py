# forms.py
import re
import unicodedata
from io import BytesIO
from pathlib import Path

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import InMemoryUploadedFile
from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = True
User = get_user_model()

# ===============================
# Config de imágenes
# ===============================
MAX_IMG_BYTES   = getattr(settings, "USER_IMG_MAX_BYTES", 1 * 1024 * 1024)  # 1 MB final
AVATAR_MAX_W    = getattr(settings, "USER_AVATAR_MAX_W", 512)
AVATAR_MAX_H    = getattr(settings, "USER_AVATAR_MAX_H", 512)
AVATAR_QUALITY  = getattr(settings, "USER_AVATAR_QUALITY", 80)
ALLOWED_CTYPES  = ("image/jpeg", "image/png", "image/webp")


def _optimize_image(uploaded, max_w=AVATAR_MAX_W, max_h=AVATAR_MAX_H, quality=AVATAR_QUALITY):
    """Redimensiona y comprime a JPEG optimizado en memoria."""
    img = Image.open(uploaded)

    # Normalizamos a RGB (por transparencia en PNG/WebP)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    img.thumbnail((max_w, max_h))

    buf = BytesIO()
    img.save(buf, format="JPEG", optimize=True, quality=quality)
    buf.seek(0)

    filename = Path(getattr(uploaded, "name", "avatar")).stem + ".jpg"
    return InMemoryUploadedFile(
        buf,
        field_name="ImageField",
        name=filename,
        content_type="image/jpeg",
        size=buf.getbuffer().nbytes,
        charset=None,
    )


def _validar_basica(uploaded):
    if not uploaded:
        return
    ctype = getattr(uploaded, "content_type", None)
    if ctype and ctype not in ALLOWED_CTYPES:
        raise ValidationError("Formato no permitido. Usá JPG, PNG o WebP.")


def limpiar_y_optimizar(imagen):
    _validar_basica(imagen)
    optimizada = _optimize_image(imagen)
    if optimizada.size > MAX_IMG_BYTES:
        mb = MAX_IMG_BYTES // (1024 * 1024)
        raise ValidationError(f"La imagen optimizada supera {mb} MB. Probá con una foto más chica.")
    return optimizada


# ===============================
# Helpers contraseña automática
# ===============================
def _name4(nombre: str) -> str:
    nombre = (nombre or "").strip()
    nombre = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode("ascii")
    nombre = re.sub(r"[^a-zA-Z]", "", nombre)

    base = (nombre + "XXXX")[:4]
    return base[:1].upper() + base[1:].lower()


def _last6_tel(tel: str) -> str:
    digits = re.sub(r"\D", "", tel or "")
    return digits[-6:] if len(digits) >= 6 else ""


# ===============================
# REGISTRO (SIN passwords)
# ===============================
class RegistrarseForm(forms.ModelForm):
    generated_password = None  # acá queda la clave generada para usar en la vista si querés

    class Meta:
        model = User
        fields = ["dni_usuario", "first_name", "last_name", "domicilio_usuario", "tel1_usuario"]
        labels = {
            "first_name": "Nombre",
            "last_name": "Apellido",
            "dni_usuario": "DNI",
            "domicilio_usuario": "Domicilio",
            "tel1_usuario": "Tel o Celular",
        }
        widgets = {
            "dni_usuario": forms.TextInput(attrs={"class": "form-control", "placeholder": "Solo números"}),
            "first_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ingresá tu nombre"}),
            "last_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ingresá tu Apellido"}),
            "domicilio_usuario": forms.TextInput(attrs={"class": "form-control", "placeholder": "Calle y número"}),
            "tel1_usuario": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ej: 3644 555555"}),
        }

    def clean_first_name(self):
        nombre = (self.cleaned_data.get("first_name") or "").strip()
        if len(nombre) < 2:
            raise ValidationError("Ingresá un nombre válido.")
        return nombre

    def clean_dni_usuario(self):
        dni = (self.cleaned_data.get("dni_usuario") or "").strip()
        if not dni.isdigit():
            raise ValidationError("El DNI debe contener solo números.")
        if User.objects.filter(dni_usuario=dni).exists() or User.objects.filter(username=dni).exists():
            raise ValidationError("⚠️ Ya está registrado este DNI.")
        return dni

    def clean_tel1_usuario(self):
        tel = (self.cleaned_data.get("tel1_usuario") or "").strip()
        digits = re.sub(r"\D", "", tel)
        if len(digits) < 6:
            raise ValidationError("El celular debe tener al menos 6 dígitos.")
        return tel

    def save(self, commit=True):
        user = super().save(commit=False)

        dni = (self.cleaned_data.get("dni_usuario") or "").strip()
        user.username = dni  # login por DNI

        pwd = f"{_name4(self.cleaned_data.get('first_name'))}{_last6_tel(self.cleaned_data.get('tel1_usuario'))}"
        self.generated_password = pwd
        user.set_password(pwd)

        if commit:
            user.save()
        return user



# ===============================
# EDICIÓN
# ===============================
class EditarUsuarioForm(forms.ModelForm):
    imagen_usuario = forms.ImageField(required=False, label="Imagen de Perfil")

    class Meta:
        model = User
        fields = [
            "first_name", "last_name", "email", "dni_usuario",
            "domicilio_usuario", "tel1_usuario", "tel2_usuario",
            "cuil", "iva", "imagen_usuario"
        ]

    def clean_imagen_usuario(self):
        imagen = self.cleaned_data.get("imagen_usuario")
        if imagen:
            imagen = limpiar_y_optimizar(imagen)
        return imagen

    def save(self, commit=True):
        user = super().save(commit=False)

        nuevo_dni = (self.cleaned_data.get("dni_usuario") or "").strip()
        if nuevo_dni:
            user.username = nuevo_dni

        if commit:
            user.save()
        return user


# ===============================
# LOGIN por DNI
# ===============================
class CustomLoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "⚠️ DNI o contraseña incorrectos.",
        "inactive": "⚠️ Esta cuenta está desactivada.",
    }

    username = forms.CharField(
        label="DNI",
        widget=forms.TextInput(attrs={
            "autocomplete": "off",
            "class": "form-control",
            "placeholder": "Ingresá tu DNI (solo números)",
            "id": "dni",
        }),
    )

    password = forms.CharField(
        label="Contraseña",
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password",
            "class": "form-control",
            "placeholder": "Contraseña",
            "id": "password",
        }),
    )