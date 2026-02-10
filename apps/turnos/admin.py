from django.contrib import admin
from .models import Motivo, Oficina, Turno

@admin.register(Motivo)
class MotivoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "precio", "activo", "orden")
    list_editable = ("precio", "activo", "orden")
    search_fields = ("nombre",)


@admin.register(Oficina)
class OficinaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "ciudad", "provincia", "activo", "orden")
    list_filter = ("activo", "provincia")
    search_fields = ("nombre", "direccion", "ciudad", "provincia")
    ordering = ("orden", "nombre")


@admin.register(Turno)
class TurnoAdmin(admin.ModelAdmin):
    list_display = (
        "codigo", "dni", "motivo", "oficina", "fecha", "hora",
        "estado", "pagado", "mp_payment_id", "mp_status", "pagado_en", "creado_en"
    )
    list_filter = ("pagado", "estado", "fecha", "oficina", "motivo")
    search_fields = ("id", "dni", "mp_payment_id", "motivo__nombre", "oficina__nombre")
    ordering = ("-creado_en",)

    readonly_fields = ("creado_en", "actualizado_en", "pagado_en")

    def codigo(self, obj):
        # muestra un código corto para que sea legible
        return str(obj.id)
    codigo.short_description = "Código"