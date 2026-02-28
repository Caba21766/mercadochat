# views.py----ROBOT------------------------
from django.http import HttpResponse

def robots_txt(request):
    lines = [
        "User-agent: *",
        "Allow: /",
        "Sitemap: https://www.salud-animal.com.ar/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")

#-------------------------------------------------------
from django.views.generic import TemplateView
from django.shortcuts import render
from django.shortcuts import render, redirect

from django.shortcuts import render

class HomeView(TemplateView):
    template_name = 'index.html'
def tienda(request):
    return render(request, 'tienda.html')
def nosotros_view(request):
    return render(request, 'nosotros.html')
def gracias_view(request):
    return render(request, 'gracias.html')