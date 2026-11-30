"""Carga las localidades de Bogotá y los datos de ejemplo del prototipo."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from mercado.models import Localidad, Perfil, Publicacion

# Coordenadas aproximadas del centro de cada localidad.
LOCALIDADES = [
    ("Usaquén", 4.7030, -74.0300), ("Chapinero", 4.6450, -74.0600), ("Santa Fe", 4.6080, -74.0700),
    ("San Cristóbal", 4.5650, -74.0850), ("Usme", 4.5000, -74.1200), ("Tunjuelito", 4.5750, -74.1350),
    ("Bosa", 4.6150, -74.1900), ("Kennedy", 4.6300, -74.1550), ("Fontibón", 4.6700, -74.1450),
    ("Engativá", 4.7050, -74.1100), ("Suba", 4.7400, -74.0850), ("Barrios Unidos", 4.6670, -74.0750),
    ("Teusaquillo", 4.6400, -74.0850), ("Los Mártires", 4.6050, -74.0900), ("Antonio Nariño", 4.5900, -74.1000),
    ("Puente Aranda", 4.6150, -74.1150), ("La Candelaria", 4.5970, -74.0720), ("Rafael Uribe Uribe", 4.5700, -74.1150),
    ("Ciudad Bolívar", 4.5100, -74.1550),
]

USUARIOS = [
    ("demo@reciclobazaar.co", "Laura Gómez", Perfil.Tipo.HOGAR, "Teusaquillo"),
    ("suba@reciclobazaar.co", "Asorecicla Suba", Perfil.Tipo.RECICLADOR, "Suba"),
    ("tienda@reciclobazaar.co", "Tienda Don Pedro", Perfil.Tipo.TIENDA, "Kennedy"),
    ("comercio@reciclobazaar.co", "Café La Esquina", Perfil.Tipo.COMERCIO, "Chapinero"),
]

PUBLICACIONES = [
    ("suba@reciclobazaar.co", "Botellas PET compactadas", "pet", "limpio", "120", 900, "Suba"),
    ("suba@reciclobazaar.co", "Latas de aluminio prensadas", "aluminio", "limpio", "40", 4200, "Suba"),
    ("tienda@reciclobazaar.co", "Cajas de cartón corrugado", "carton", "limpio", "60", 350, "Kennedy"),
    ("tienda@reciclobazaar.co", "Tapas plásticas de colores", "tapas", "mixto", "8", 0, "Kennedy"),
    ("comercio@reciclobazaar.co", "Botellas de vidrio ámbar", "vidrio", "limpio", "35", 150, "Chapinero"),
    ("comercio@reciclobazaar.co", "Papel de oficina blanco", "papel", "limpio", "25", 500, "Chapinero"),
    ("demo@reciclobazaar.co", "Cajas de cartón de trasteo", "carton", "limpio", "18", 300, "Teusaquillo"),
]


class Command(BaseCommand):
    help = "Crea las localidades de Bogotá y usuarios y publicaciones de ejemplo (contraseña: reciclo123)."

    @transaction.atomic
    def handle(self, *args, **options):
        for nombre, lat, lon in LOCALIDADES:
            Localidad.objects.update_or_create(nombre=nombre, defaults={"latitud": lat, "longitud": lon})
        Usuario = get_user_model()
        for correo, nombre, tipo, localidad in USUARIOS:
            usuario, creado = Usuario.objects.get_or_create(username=correo, defaults={"email": correo})
            if creado:
                usuario.set_password("reciclo123")
                usuario.save()
            Perfil.objects.update_or_create(usuario=usuario, defaults={
                "nombre": nombre, "tipo": tipo, "acepta_datos": True,
                "localidad": Localidad.objects.get(nombre=localidad)})
        for correo, titulo, material, estado, kg, precio, localidad in PUBLICACIONES:
            Publicacion.objects.get_or_create(titulo=titulo, defaults={
                "vendedor": Usuario.objects.get(username=correo), "material": material, "estado": estado,
                "cantidad_kg": Decimal(kg), "precio_kg": precio,
                "localidad": Localidad.objects.get(nombre=localidad),
                "descripcion": "Material de ejemplo para la demostración."})
        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
