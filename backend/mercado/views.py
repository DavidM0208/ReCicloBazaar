"""Vistas de la API REST de ReCicloBazaar."""
from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .geo import distancia_km
from .models import Localidad, Publicacion, Solicitud
from .permisos import EsDuenoOSoloLectura
from .serializers import (
    IngresoSerializer, LocalidadSerializer, PublicacionSerializer,
    RegistroSerializer, SolicitudSerializer, UsuarioSerializer,
)


def respuesta_sesion(perfil, codigo=status.HTTP_200_OK):
    token, _ = Token.objects.get_or_create(user=perfil.usuario)
    return Response({"token": token.key, "usuario": UsuarioSerializer(perfil).data}, status=codigo)


class RegistroView(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegistroSerializer

    @extend_schema(request=RegistroSerializer, summary="Crear una cuenta e iniciar sesión")
    def post(self, request):
        serializer = RegistroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return respuesta_sesion(serializer.save(), status.HTTP_201_CREATED)


class IngresoView(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = IngresoSerializer

    @extend_schema(request=IngresoSerializer, summary="Iniciar sesión y obtener el token")
    def post(self, request):
        serializer = IngresoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return respuesta_sesion(serializer.validated_data["usuario"].perfil)


class YoView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=UsuarioSerializer, summary="Datos del usuario autenticado")
    def get(self, request):
        return Response(UsuarioSerializer(request.user.perfil).data)


class LocalidadViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Localidad.objects.all()
    serializer_class = LocalidadSerializer
    pagination_class = None


@extend_schema(parameters=[
    OpenApiParameter("q", str, description="Texto en título, material o descripción"),
    OpenApiParameter("material", str, description="carton, pet, tapas, vidrio, aluminio o papel"),
    OpenApiParameter("localidad", int, description="Id de la localidad de recogida"),
    OpenApiParameter("precio_max", int, description="Precio máximo por kg en COP"),
    OpenApiParameter("desde", int, description="Id de la localidad del usuario para calcular la distancia"),
    OpenApiParameter("orden", str, description="'cercania' para ordenar por distancia"),
    OpenApiParameter("mias", bool, description="true para ver solo mis publicaciones"),
])
class PublicacionViewSet(viewsets.ModelViewSet):
    """CRUD de publicaciones con búsqueda, filtros y orden por cercanía."""

    serializer_class = PublicacionSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, EsDuenoOSoloLectura]

    def get_queryset(self):
        qs = Publicacion.objects.select_related("localidad", "vendedor__perfil")
        p = self.request.query_params
        if p.get("mias") == "true" and self.request.user.is_authenticated:
            return qs.filter(vendedor=self.request.user)
        if self.action == "list":
            qs = qs.filter(activa=True)
        if p.get("q"):
            qs = qs.filter(Q(titulo__icontains=p["q"]) | Q(descripcion__icontains=p["q"]) | Q(material__icontains=p["q"]))
        if p.get("material"):
            qs = qs.filter(material=p["material"])
        if p.get("localidad"):
            qs = qs.filter(localidad_id=p["localidad"])
        if p.get("precio_max"):
            qs = qs.filter(precio_kg__lte=p["precio_max"])
        return qs

    def list(self, request, *args, **kwargs):
        publicaciones = list(self.get_queryset())
        desde = Localidad.objects.filter(pk=request.query_params.get("desde") or 0).first()
        if desde:
            for pub in publicaciones:
                pub.distancia_km = distancia_km(desde, pub.localidad)
            if request.query_params.get("orden") == "cercania":
                publicaciones.sort(key=lambda pub: pub.distancia_km)
        return Response(self.get_serializer(publicaciones, many=True).data)

    def perform_create(self, serializer):
        serializer.save(vendedor=self.request.user)

    @extend_schema(summary="Pausar o reactivar una publicación propia", request=None)
    @action(detail=True, methods=["post"])
    def pausar(self, request, pk=None):
        publicacion = self.get_object()
        publicacion.activa = not publicacion.activa
        publicacion.save(update_fields=["activa"])
        return Response(self.get_serializer(publicacion).data)


@extend_schema(parameters=[
    OpenApiParameter("rol", str, description="'enviadas' (como comprador) o 'recibidas' (como vendedor)"),
])
class SolicitudViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                       viewsets.GenericViewSet):
    """Solicitudes de material entre comprador y vendedor."""

    serializer_class = SolicitudSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # generación del esquema para Swagger
            return Solicitud.objects.none()
        usuario = self.request.user
        qs = Solicitud.objects.select_related("publicacion__vendedor__perfil", "comprador__perfil")
        if self.request.query_params.get("rol") == "recibidas":
            return qs.filter(publicacion__vendedor=usuario)
        if self.request.query_params.get("rol") == "enviadas":
            return qs.filter(comprador=usuario)
        return qs.filter(Q(comprador=usuario) | Q(publicacion__vendedor=usuario))

    def perform_create(self, serializer):
        serializer.save(comprador=self.request.user)

    def _cambiar_estado(self, request, nuevo, quien):
        solicitud = self.get_object()
        es_vendedor = solicitud.publicacion.vendedor_id == request.user.id
        if (quien == "vendedor") != es_vendedor:
            return Response({"detail": "No puedes cambiar el estado de esta solicitud."},
                            status=status.HTTP_403_FORBIDDEN)
        solicitud.estado = nuevo
        solicitud.save(update_fields=["estado"])
        if nuevo == Solicitud.Estado.ENTREGADA:
            pub = solicitud.publicacion
            pub.cantidad_kg -= solicitud.cantidad_kg
            pub.activa = pub.cantidad_kg > 0
            pub.save(update_fields=["cantidad_kg", "activa"])
        return Response(self.get_serializer(solicitud).data)

    @extend_schema(summary="El vendedor acepta la solicitud", request=None)
    @action(detail=True, methods=["post"])
    def aceptar(self, request, pk=None):
        return self._cambiar_estado(request, Solicitud.Estado.ACEPTADA, "vendedor")

    @extend_schema(summary="El vendedor rechaza la solicitud", request=None)
    @action(detail=True, methods=["post"])
    def rechazar(self, request, pk=None):
        return self._cambiar_estado(request, Solicitud.Estado.RECHAZADA, "vendedor")

    @extend_schema(summary="El comprador confirma que recibió el material", request=None)
    @action(detail=True, methods=["post"])
    def confirmar_entrega(self, request, pk=None):
        return self._cambiar_estado(request, Solicitud.Estado.ENTREGADA, "comprador")
