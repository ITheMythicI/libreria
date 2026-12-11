from django.urls import path

from .views import VistaAcercaDe, VistaInicio

urlpatterns = [
    path("", VistaInicio.as_view(), name="inicio"),
    path("acerca-de/", VistaAcercaDe.as_view(), name="acerca_de"),
]
