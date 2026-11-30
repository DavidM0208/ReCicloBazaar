from django.contrib import admin

from .models import Localidad, Perfil, Publicacion, Solicitud

admin.site.register(Localidad)
admin.site.register(Perfil)


@admin.register(Publicacion)
class PublicacionAdmin(admin.ModelAdmin):
    list_display = ["titulo", "material", "cantidad_kg", "precio_kg", "localidad", "activa"]
    list_filter = ["material", "localidad", "activa"]


@admin.register(Solicitud)
class SolicitudAdmin(admin.ModelAdmin):
    list_display = ["publicacion", "comprador", "cantidad_kg", "estado", "creada"]
    list_filter = ["estado"]
