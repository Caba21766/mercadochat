from django.http import Http404
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse_lazy
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme

from .services_whatsapp import enviar_clave_por_whatsapp
from django.views.generic import FormView, UpdateView, TemplateView
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from .forms import RegistrarseForm, EditarUsuarioForm, CustomLoginForm

User = get_user_model()

# ======== Helper: bloquear vistas si ya está autenticado ========
class AnonymousRequiredMixin:
    """Redirige si el usuario YA está autenticado (para register/login)."""
    redirect_url = 'index'  # cambialo si querés

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(self.redirect_url)
        return super().dispatch(request, *args, **kwargs)



#---------------------------------------------------------
from urllib.parse import urlencode
from django.views.generic import FormView
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib import messages

class RegistrarseView(FormView):
    template_name = 'users/registrarse.html'
    form_class = RegistrarseForm
    success_url = reverse_lazy('index')

    def get_initial(self):
        initial = super().get_initial()
        dni_q = (self.request.GET.get("dni_usuario") or self.request.GET.get("dni") or "").strip()
        if dni_q:
            initial["dni_usuario"] = dni_q
        return initial

    def form_valid(self, form):
        user = form.save()

        # ✅ guardar dni para usar en redirect
        self.dni_creado = (form.cleaned_data.get("dni_usuario") or "").strip()

        pwd = getattr(form, "generated_password", None)
        if pwd:
            tel = form.cleaned_data.get("tel1_usuario", "")
            nombre = form.cleaned_data.get("first_name", "")
            ok = enviar_clave_por_whatsapp(tel, pwd, dni=self.dni_creado, nombre=nombre)

            if ok:
                messages.success(self.request, "✅ Cuenta creada. Te enviamos la contraseña por WhatsApp.")
            else:
                messages.warning(self.request, "✅ Cuenta creada, pero no pudimos enviar WhatsApp (revisar n8n / token).")
        else:
            messages.success(self.request, "✅ Cuenta creada exitosamente.")

        return super().form_valid(form)

    def get_success_url(self):
        next_url = self.request.GET.get("next") or ""
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={self.request.get_host()}):
            dni = getattr(self, "dni_creado", "")
            if dni:
                sep = "&" if "?" in next_url else "?"
                return f"{next_url}{sep}{urlencode({'dni': dni})}"
            return next_url
        return str(self.success_url)
#----------------------------------------------------



# -------------------- LOGIN --------------------
class IniciarSesionView(LoginView):
    template_name = 'users/iniciar_sesion.html'
    authentication_form = CustomLoginForm


# -------------------- EDICIÓN (CBV) --------------------
class EditarPerfil(LoginRequiredMixin, UpdateView):
    model = User
    form_class = EditarUsuarioForm       # <- usar form de edición, no el de registro
    template_name = 'users/editar_usuario.html'
    success_url = reverse_lazy('index')

    def get_object(self, queryset=None):
        """
        Edita SIEMPRE el usuario logueado.
        Si además pasás pk en la URL, podés validar que coincida.
        """
        obj = get_object_or_404(User, pk=self.request.user.pk)
        # Si viene pk en la ruta, validamos que coincida:
        url_pk = self.kwargs.get('pk')
        if url_pk and str(url_pk) != str(self.request.user.pk):
            raise Http404("No tienes permiso para editar este perfil.")
        return obj

    def form_valid(self, form):
        form.save()
        messages.success(self.request, "Perfil actualizado correctamente.")
        return super().form_valid(form)


# -------------------- EDICIÓN (FBV alternativa) --------------------
# Si preferís función en lugar de la CBV de arriba, dejá ESTA y borra EditarPerfil.
@login_required
def editar_usuario(request, pk):
    if str(pk) != str(request.user.pk):
        raise Http404("No tienes permiso para editar este perfil.")
    usuario = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        form = EditarUsuarioForm(request.POST, request.FILES, instance=usuario)
        if form.is_valid():
            form.save()
            messages.success(request, "Perfil actualizado correctamente.")
            return redirect('apps.blog_auth:perfil')
    else:
        form = EditarUsuarioForm(instance=usuario)
    return render(request, 'users/editar_usuario.html', {'form': form})


# -------------------- VARIOS --------------------
def perfil_view(request):
    return render(request, 'users/perfil.html', {'user': request.user})


def pedir_con_view(request):
    return render(request, 'users/pedir_con.html')


def lista_usuarios(request):
    usuarios = User.objects.all()
    return render(request, 'users/lista_usuarios.html', {'usuarios': usuarios})


class TuVista(TemplateView):
    template_name = 'tu_template.html'
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['user'] = self.request.user
        return context


# -------------------- editar usuario admin --------------------
from django.http import Http404
from django.shortcuts import get_object_or_404, render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import get_user_model

from .forms import EditarUsuarioForm

User = get_user_model()


@login_required
def edit_usuario_admin(request, pk):
    # ✅ Solo staff/admin
    if not request.user.is_staff:
        raise Http404("No tienes permiso para acceder a esta página.")

    usuario = get_object_or_404(User, pk=pk)

    if request.method == "POST":
        form = EditarUsuarioForm(request.POST, request.FILES, instance=usuario)
        if form.is_valid():
            form.save()
            messages.success(request, f"Usuario {usuario.username} actualizado correctamente.")
            return redirect("apps.blog_auth:lista_usuarios")
    else:
        form = EditarUsuarioForm(instance=usuario)

    # ✅ IMPORTANTE: si tu template está en templates/editar_usuario.html (sin carpeta users)
    # cambiá a 'editar_usuario.html'
    return render(request, "users/editar_usuario.html", {"form": form, "usuario": usuario})


#--------------------------------------------------------------------

from django.http import Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model

from .forms import EditarUsuarioForm

User = get_user_model()

@login_required
def editar_usuario_turnos(request):
    """
    Edita el usuario encontrado en Turnos (guardado en session['turno_wizard']['user_id']).
    """
    wiz = request.session.get("turno_wizard", {})
    user_id = wiz.get("user_id")

    if not user_id:
        messages.error(request, "Primero ingresá el DNI y presioná Aceptar para cargar el titular.")
        return redirect("turnos:paso1_dni")

    usuario = get_object_or_404(User, pk=user_id)

    if request.method == "POST":
        form = EditarUsuarioForm(request.POST, request.FILES, instance=usuario)
        if form.is_valid():
            form.save()
            messages.success(request, "✅ Datos actualizados correctamente.")
            return redirect("turnos:paso1_dni")
    else:
        # ✅ ESTO precarga los datos
        form = EditarUsuarioForm(instance=usuario)

    return render(request, "users/editar_usuario.html", {
        "form": form,
        "usuario": usuario,
        "desde_turnos": True,
    })
