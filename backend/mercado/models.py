"""Modelo de datos de ReCicloBazaar."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Localidad(models.Model):
    """Localidad de Bogotá con coordenadas aproximadas para calcular la cercanía."""

    nombre = models.CharField(max_length=60, unique=True)
    latitud = models.FloatField()
    longitud = models.FloatField()

    class Meta:
        ordering = ["nombre"]
        verbose_name_plural = "localidades"

    def __str__(self):
        return self.nombre


class Perfil(models.Model):
    """Datos adicionales del usuario: tipo de usuario, localidad y aceptación de datos."""

    class Tipo(models.TextChoices):
        HOGAR = "hogar", "Hogar"
        TIENDA = "tienda", "Tienda"
        COMERCIO = "comercio", "Comercio"
        RECICLADOR = "reciclador", "Reciclador de oficio"

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    nombre = models.CharField("nombre o razón social", max_length=120)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    localidad = models.ForeignKey(Localidad, on_delete=models.PROTECT)
    acepta_datos = models.BooleanField("acepta la política de datos (Ley 1581 de 2012)", default=False)

    def __str__(self):
        return self.nombre


class Publicacion(models.Model):
    """Material reciclable que un usuario ofrece para vender o donar."""

    class Material(models.TextChoices):
        CARTON = "carton", "Cartón"
        PET = "pet", "Plástico PET"
        TAPAS = "tapas", "Tapas plásticas"
        VIDRIO = "vidrio", "Vidrio"
        ALUMINIO = "aluminio", "Aluminio"
        PAPEL = "papel", "Papel"

    class Estado(models.TextChoices):
        LIMPIO = "limpio", "Limpio y separado"
        MIXTO = "mixto", "Mezclado o por limpiar"

    vendedor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="publicaciones")
    material = models.CharField(max_length=20, choices=Material.choices)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.LIMPIO)
    titulo = models.CharField(max_length=120)
    cantidad_kg = models.DecimalField(max_digits=8, decimal_places=1, validators=[MinValueValidator(Decimal("0.1"))])
    precio_kg = models.PositiveIntegerField("precio por kg en COP (0 = donación)", default=0)
    localidad = models.ForeignKey(Localidad, on_delete=models.PROTECT)
    descripcion = models.TextField(blank=True)
    activa = models.BooleanField(default=True)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada"]
        verbose_name_plural = "publicaciones"

    def __str__(self):
        return self.titulo


class Solicitud(models.Model):
    """Pedido de un comprador sobre una publicación."""

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        ACEPTADA = "aceptada", "Aceptada"
        RECHAZADA = "rechazada", "Rechazada"
        ENTREGADA = "entregada", "Entregada"

    publicacion = models.ForeignKey(Publicacion, on_delete=models.CASCADE, related_name="solicitudes")
    comprador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="solicitudes")
    cantidad_kg = models.DecimalField(max_digits=8, decimal_places=1, validators=[MinValueValidator(Decimal("0.1"))])
    mensaje = models.TextField(blank=True)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada"]
        verbose_name_plural = "solicitudes"

    @property
    def total_estimado(self):
        return int(self.cantidad_kg * self.publicacion.precio_kg)

    def __str__(self):
        return f"{self.comprador} → {self.publicacion}"
