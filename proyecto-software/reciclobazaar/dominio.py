"""Modelo de dominio de ReCicloBazaar.

Cada clase representa un concepto del negocio y protege sus propias reglas
(encapsulamiento): una Solicitud sabe en qué estados puede estar, una Publicacion
sabe cuándo es visible y cuánto material le queda, y una Localidad sabe calcular
la distancia a otra.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


# ---------------------------------------------------------------- Excepciones

class ErrorReCicloBazaar(Exception):
    """Clase base de los errores de la aplicación."""


class ErrorValidacion(ErrorReCicloBazaar):
    """Datos de un formulario que no cumplen las reglas. Guarda todos los mensajes."""

    def __init__(self, mensajes: list[str]):
        super().__init__(" ".join(mensajes))
        self.mensajes = mensajes


class ErrorAutenticacion(ErrorReCicloBazaar):
    """Correo o contraseña incorrectos."""


class ErrorNegocio(ErrorReCicloBazaar):
    """Operación no permitida por una regla del negocio."""


# ------------------------------------------------------------ Enumeraciones

class Material(Enum):
    """Materiales aprovechables aceptados. Cada uno conoce su color y su caneca."""
    CARTON = ("Cartón", "#9C6B3C")
    PET = ("Plástico PET", "#2F7FB5")
    TAPAS = ("Tapas plásticas", "#C2410C")
    VIDRIO = ("Vidrio", "#3E8E7E")
    ALUMINIO = ("Aluminio", "#6B7280")
    PAPEL = ("Papel", "#7C6A9E")

    def __init__(self, etiqueta: str, color: str):
        self.etiqueta = etiqueta
        self.color = color
        self.caneca = "Blanca"  # código de colores de la Resolución 2184 de 2019

    @classmethod
    def desde_etiqueta(cls, texto: str) -> "Material":
        for m in cls:
            if m.etiqueta == texto:
                return m
        raise ValueError(f"Material desconocido: {texto}")


class EstadoMaterial(Enum):
    LIMPIO = "Limpio y clasificado"
    MIXTO = "Mixto"
    REQUIERE_LIMPIEZA = "Requiere limpieza"


class TipoUsuario(Enum):
    HOGAR = "Hogar"
    TIENDA = "Tienda de barrio"
    COMERCIO = "Comercio"
    RECICLADOR = "Reciclador de oficio"


class EstadoSolicitud(Enum):
    PENDIENTE = "Pendiente"
    ACEPTADA = "Aceptada"
    RECHAZADA = "Rechazada"
    COMPLETADA = "Completada"


# ---------------------------------------------------------------- Localidades

@dataclass(frozen=True)
class Localidad:
    """Localidad de Bogotá con su posición en el mapa esquemático (0 a 100)."""
    nombre: str
    x: float
    y: float

    KM_POR_UNIDAD = 0.33  # escala aproximada del mapa esquemático

    def distancia_a(self, otra: "Localidad") -> float:
        """Distancia aproximada en kilómetros entre los centros de dos localidades."""
        return math.hypot(self.x - otra.x, self.y - otra.y) * self.KM_POR_UNIDAD


class CatalogoLocalidades:
    """Las 18 localidades urbanas de Bogotá que usa el prototipo."""

    _DATOS = {
        "Usaquén": (72, 14), "Suba": (38, 16), "Chapinero": (68, 33), "Engativá": (34, 34),
        "Barrios Unidos": (55, 36), "Teusaquillo": (55, 46), "Fontibón": (24, 48),
        "Santa Fe": (67, 52), "Los Mártires": (56, 56), "Puente Aranda": (44, 58),
        "Kennedy": (30, 64), "Antonio Nariño": (56, 64), "San Cristóbal": (70, 70),
        "Rafael Uribe Uribe": (58, 72), "Tunjuelito": (47, 74), "Bosa": (22, 76),
        "Ciudad Bolívar": (40, 86), "Usme": (63, 90),
    }
    POR_DEFECTO = "Teusaquillo"  # referencia para medir distancias sin sesión

    def __init__(self):
        self._localidades = {n: Localidad(n, x, y) for n, (x, y) in self._DATOS.items()}

    def obtener(self, nombre: str) -> Localidad:
        try:
            return self._localidades[nombre]
        except KeyError:
            raise ErrorValidacion([f"La localidad {nombre!r} no existe."]) from None

    def existe(self, nombre: str) -> bool:
        return nombre in self._localidades

    def nombres(self) -> list[str]:
        return list(self._localidades)

    def todas(self) -> list[Localidad]:
        return list(self._localidades.values())


# ------------------------------------------------------------------ Entidades

@dataclass
class Usuario:
    id: int | None
    nombre: str
    email: str
    hash_contrasena: str
    tipo: TipoUsuario
    localidad: str
    acepto_datos: bool = True


@dataclass
class Foto:
    nombre_archivo: str
    tipo_mime: str


@dataclass
class Publicacion:
    id: int | None
    vendedor_id: int
    material: Material
    titulo: str
    kg: float
    precio_kg: int
    estado: EstadoMaterial
    localidad: str
    descripcion: str
    fecha: datetime
    activa: bool = True
    moderada: bool = False
    fotos: list[Foto] = field(default_factory=list)

    UMBRAL_REPORTES = 3  # con 3 reportes se oculta y queda en revisión

    @property
    def es_donacion(self) -> bool:
        return self.precio_kg == 0

    def esta_visible(self) -> bool:
        """Aparece en Explorar si está activa, no está en revisión y le queda material."""
        return self.activa and not self.moderada and self.kg > 0

    def total_por(self, kg: float) -> int:
        return round(kg * self.precio_kg)

    def descontar(self, kg: float) -> None:
        self.kg = max(0.0, round(self.kg - kg, 2))

    def pausar_o_reanudar(self) -> None:
        self.activa = not self.activa

    def enviar_a_revision(self) -> None:
        self.activa = False
        self.moderada = True


@dataclass
class Solicitud:
    """Solicitud de compra o donación. Implementa una pequeña máquina de estados."""
    id: int | None
    publicacion_id: int
    comprador_id: int
    vendedor_id: int
    kg: float
    precio_kg: int
    mensaje: str
    fecha: datetime
    estado: EstadoSolicitud = EstadoSolicitud.PENDIENTE

    @property
    def total(self) -> int:
        return round(self.kg * self.precio_kg)

    def _exigir(self, estado: EstadoSolicitud, accion: str) -> None:
        if self.estado is not estado:
            raise ErrorNegocio(f"No se puede {accion} una solicitud en estado {self.estado.value}.")

    def aceptar(self) -> None:
        self._exigir(EstadoSolicitud.PENDIENTE, "aceptar")
        self.estado = EstadoSolicitud.ACEPTADA

    def rechazar(self) -> None:
        self._exigir(EstadoSolicitud.PENDIENTE, "rechazar")
        self.estado = EstadoSolicitud.RECHAZADA

    def confirmar_entrega(self, cuando: datetime) -> None:
        self._exigir(EstadoSolicitud.ACEPTADA, "confirmar la entrega de")
        self.estado = EstadoSolicitud.COMPLETADA
        self.fecha = cuando

    def participa(self, usuario_id: int) -> bool:
        return usuario_id in (self.comprador_id, self.vendedor_id)

    def contraparte_de(self, usuario_id: int) -> int:
        return self.vendedor_id if usuario_id == self.comprador_id else self.comprador_id


@dataclass
class Valoracion:
    id: int | None
    valorado_id: int
    estrellas: int
    comentario: str = ""
    autor_id: int | None = None
    solicitud_id: int | None = None

    def __post_init__(self):
        if not 1 <= self.estrellas <= 5:
            raise ErrorValidacion(["Selecciona de 1 a 5 estrellas."])


@dataclass
class Reputacion:
    """Promedio de valoraciones de un usuario (objeto de valor)."""
    promedio: float
    cantidad: int

    @classmethod
    def de(cls, valoraciones: list[Valoracion]) -> "Reputacion":
        if not valoraciones:
            return cls(0.0, 0)
        return cls(sum(v.estrellas for v in valoraciones) / len(valoraciones), len(valoraciones))

    def estrellas_texto(self) -> str:
        llenas = round(self.promedio)
        return "★" * llenas + "☆" * (5 - llenas)


@dataclass
class Reporte:
    id: int | None
    publicacion_id: int
    autor_id: int
    motivo: str
    fecha: datetime

    MOTIVOS = (
        "Material no reciclable o peligroso",
        "Información falsa o engañosa",
        "Contenido ofensivo",
        "Publicación duplicada",
    )


@dataclass
class Notificacion:
    id: int | None
    usuario_id: int
    texto: str
    enlace: str
    fecha: datetime
    leida: bool = False

    def marcar_leida(self) -> None:
        self.leida = True
