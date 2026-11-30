from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("localidades", views.LocalidadViewSet)
router.register("publicaciones", views.PublicacionViewSet, basename="publicacion")
router.register("solicitudes", views.SolicitudViewSet, basename="solicitud")

urlpatterns = [
    path("auth/registro/", views.RegistroView.as_view(), name="registro"),
    path("auth/ingreso/", views.IngresoView.as_view(), name="ingreso"),
    path("auth/yo/", views.YoView.as_view(), name="yo"),
    path("", include(router.urls)),
]
