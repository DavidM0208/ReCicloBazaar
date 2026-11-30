"""Serializadores: convierten los modelos a JSON y validan los datos que llegan a la API."""
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from .models import Localidad, Perfil, Publicacion, Solicitud

Usuario = get_user_model()


class LocalidadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Localidad
        fields = ["id", "nombre", "latitud", "longitud"]


class UsuarioSerializer(serializers.Serializer):
    """Datos públicos del usuario que el front-end guarda en su contexto."""

    id = serializers.IntegerField(source="usuario.id")
    correo = serializers.EmailField(source="usuario.email")
    nombre = serializers.CharField()
    tipo = serializers.CharField()
    localidad = LocalidadSerializer()


class RegistroSerializer(serializers.Serializer):
    nombre = serializers.CharField(max_length=120)
    correo = serializers.EmailField()
    contrasena = serializers.CharField(write_only=True, min_length=8)
    tipo = serializers.ChoiceField(choices=Perfil.Tipo.choices)
    localidad = serializers.PrimaryKeyRelatedField(queryset=Localidad.objects.all())
    acepta_datos = serializers.BooleanField()

    def validate_correo(self, valor):
        if Usuario.objects.filter(username__iexact=valor).exists():
            raise serializers.ValidationError("Ese correo ya tiene una cuenta. Ingresa o usa otro correo.")
        return valor.lower()

    def validate_contrasena(self, valor):
        validate_password(valor)
        return valor

    def validate_acepta_datos(self, valor):
        if not valor:
            raise serializers.ValidationError("Debes aceptar la política de tratamiento de datos.")
        return valor

    @transaction.atomic
    def create(self, datos):
        usuario = Usuario.objects.create_user(
            username=datos["correo"], email=datos["correo"], password=datos["contrasena"]
        )
        return Perfil.objects.create(
            usuario=usuario,
            nombre=datos["nombre"],
            tipo=datos["tipo"],
            localidad=datos["localidad"],
            acepta_datos=True,
        )


class IngresoSerializer(serializers.Serializer):
    correo = serializers.EmailField()
    contrasena = serializers.CharField(write_only=True)

    def validate(self, datos):
        usuario = authenticate(username=datos["correo"].lower(), password=datos["contrasena"])
        if usuario is None:
            raise serializers.ValidationError("Correo o contraseña incorrectos. Revisa los datos e intenta de nuevo.")
        datos["usuario"] = usuario
        return datos


class PublicacionSerializer(serializers.ModelSerializer):
    vendedor = serializers.CharField(source="vendedor.perfil.nombre", read_only=True)
    vendedor_id = serializers.IntegerField(source="vendedor.id", read_only=True)
    material_nombre = serializers.CharField(source="get_material_display", read_only=True)
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    localidad_nombre = serializers.CharField(source="localidad.nombre", read_only=True)
    distancia_km = serializers.FloatField(read_only=True, required=False)

    class Meta:
        model = Publicacion
        fields = [
            "id", "titulo", "material", "material_nombre", "estado", "estado_nombre",
            "cantidad_kg", "precio_kg", "localidad", "localidad_nombre", "descripcion",
            "activa", "creada", "vendedor", "vendedor_id", "distancia_km",
        ]
        read_only_fields = ["activa", "creada"]

    def validate_titulo(self, valor):
        if len(valor.strip()) < 5:
            raise serializers.ValidationError("El título debe tener mínimo 5 caracteres.")
        return valor.strip()


class SolicitudSerializer(serializers.ModelSerializer):
    publicacion_titulo = serializers.CharField(source="publicacion.titulo", read_only=True)
    comprador_nombre = serializers.CharField(source="comprador.perfil.nombre", read_only=True)
    vendedor_nombre = serializers.CharField(source="publicacion.vendedor.perfil.nombre", read_only=True)
    total_estimado = serializers.IntegerField(read_only=True)

    class Meta:
        model = Solicitud
        fields = [
            "id", "publicacion", "publicacion_titulo", "comprador_nombre", "vendedor_nombre",
            "cantidad_kg", "mensaje", "estado", "total_estimado", "creada",
        ]
        read_only_fields = ["estado", "creada"]

    def validate(self, datos):
        publicacion = datos["publicacion"]
        usuario = self.context["request"].user
        if publicacion.vendedor_id == usuario.id:
            raise serializers.ValidationError("No puedes solicitar tu propia publicación.")
        if not publicacion.activa:
            raise serializers.ValidationError("Esta publicación ya no está disponible.")
        if datos["cantidad_kg"] > publicacion.cantidad_kg:
            raise serializers.ValidationError(
                {"cantidad_kg": f"Solo hay {publicacion.cantidad_kg} kg disponibles. Reduce la cantidad."}
            )
        return datos
