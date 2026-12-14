"""Servicios de aplicación: implementan las historias de usuario HU-01 a HU-09.

Patrones usados:
- Observador: los servicios publican eventos (SolicitudCreada, EntregaConfirmada...)
  en un BusDeEventos; el ServicioNotificaciones y la RespuestaAutomaticaDemo se
  suscriben y reaccionan, sin que el servicio que publica los conozca.
- Estrategia: el orden de los resultados de búsqueda (recientes, cercanía, precio)
  es una familia de clases intercambiables con la misma interfaz.
- Fachada: la clase Plataforma arma todos los objetos y es la única puerta de
  entrada para la interfaz web y para las pruebas.
"""
from __future__ import annotations

import re
import threading
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from .dominio import (CatalogoLocalidades, ErrorAutenticacion, ErrorNegocio, ErrorValidacion,
                      EstadoMaterial, EstadoSolicitud, Foto, Material, Notificacion, Publicacion,
                      Reporte, Reputacion, Solicitud, TipoUsuario, Usuario, Valoracion)
from .repositorios import (BaseDeDatos, RepositorioNotificaciones, RepositorioPublicaciones,
                           RepositorioReportes, RepositorioSolicitudes, RepositorioUsuarios,
                           RepositorioValoraciones)
from .seguridad import CifradorContrasenas


def formato_kg(kg: float) -> str:
    """20.0 -> '20'; 2.5 -> '2,5' (formato colombiano)."""
    return f"{kg:g}".replace(".", ",")


def formato_cop(valor: float) -> str:
    return "$" + f"{round(valor):,}".replace(",", ".")


class Reloj:
    """Fuente de la hora actual. Se puede sustituir en las pruebas."""

    def ahora(self) -> datetime:
        return datetime.now()


# ------------------------------------------------------------------ Eventos

@dataclass
class Evento:
    pass


@dataclass
class UsuarioRegistrado(Evento):
    usuario: Usuario


@dataclass
class SolicitudCreada(Evento):
    solicitud: Solicitud
    publicacion: Publicacion


@dataclass
class SolicitudRespondida(Evento):
    solicitud: Solicitud
    publicacion: Publicacion


@dataclass
class EntregaConfirmada(Evento):
    solicitud: Solicitud
    publicacion: Publicacion


@dataclass
class ValoracionRegistrada(Evento):
    valoracion: Valoracion


@dataclass
class PublicacionEnRevision(Evento):
    publicacion: Publicacion


class BusDeEventos:
    def __init__(self):
        self._suscriptores: dict[type, list[Callable[[Evento], None]]] = defaultdict(list)

    def suscribir(self, tipo: type, manejador: Callable[[Evento], None]) -> None:
        self._suscriptores[tipo].append(manejador)

    def publicar(self, evento: Evento) -> None:
        for manejador in self._suscriptores[type(evento)]:
            manejador(evento)


# ------------------------------------------------------- HU-01 y HU-02: cuentas

class ServicioCuentas:
    PATRON_CORREO = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

    def __init__(self, usuarios: RepositorioUsuarios, cifrador: CifradorContrasenas,
                 localidades: CatalogoLocalidades, bus: BusDeEventos):
        self._usuarios = usuarios
        self._cifrador = cifrador
        self._localidades = localidades
        self._bus = bus

    def registrar(self, nombre: str, email: str, contrasena: str, tipo: str,
                  localidad: str, acepta_datos: bool) -> Usuario:
        nombre, email = nombre.strip(), email.strip().lower()
        errores = []
        if not nombre:
            errores.append("Escribe tu nombre o razón social.")
        if not self.PATRON_CORREO.match(email):
            errores.append("Escribe un correo válido, por ejemplo nombre@correo.co.")
        elif self._usuarios.por_email(email):
            errores.append("Ese correo ya tiene una cuenta. Ingresa o usa otro correo.")
        if len(contrasena) < 8:
            errores.append("La contraseña debe tener al menos 8 caracteres.")
        if tipo not in [t.value for t in TipoUsuario]:
            errores.append("Selecciona el tipo de usuario.")
        if not self._localidades.existe(localidad):
            errores.append("Selecciona tu localidad.")
        if not acepta_datos:
            errores.append("Debes aceptar el tratamiento de datos.")
        if errores:
            raise ErrorValidacion(errores)
        usuario = self._usuarios.guardar(Usuario(None, nombre, email, self._cifrador.cifrar(contrasena),
                                                 TipoUsuario(tipo), localidad, True))
        self._bus.publicar(UsuarioRegistrado(usuario))
        return usuario

    def ingresar(self, email: str, contrasena: str) -> Usuario:
        usuario = self._usuarios.por_email(email.strip().lower())
        if not usuario or not self._cifrador.verificar(contrasena, usuario.hash_contrasena):
            raise ErrorAutenticacion("Correo o contraseña incorrectos. Revisa los datos e intenta de nuevo.")
        return usuario

    def obtener(self, usuario_id: int) -> Usuario | None:
        return self._usuarios.obtener(usuario_id)

    def actualizar_perfil(self, usuario_id: int, nombre: str, tipo: str, localidad: str,
                          nueva_contrasena: str = "") -> Usuario:
        usuario = self._usuarios.obtener(usuario_id)
        nombre = nombre.strip()
        errores = []
        if not nombre:
            errores.append("El nombre no puede quedar vacío.")
        if nueva_contrasena and len(nueva_contrasena) < 8:
            errores.append("La nueva contraseña debe tener al menos 8 caracteres.")
        if errores:
            raise ErrorValidacion(errores)
        usuario.nombre = nombre
        usuario.tipo = TipoUsuario(tipo)
        usuario.localidad = self._localidades.obtener(localidad).nombre
        if nueva_contrasena:
            usuario.hash_contrasena = self._cifrador.cifrar(nueva_contrasena)
        return self._usuarios.guardar(usuario)


# ------------------------------------------- HU-03, HU-04 y HU-05: publicaciones

@dataclass
class ArchivoFoto:
    """Archivo recibido desde el formulario, antes de guardarlo."""
    nombre: str
    tipo_mime: str
    contenido: bytes


class AlmacenFotos:
    TIPOS = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
    MAXIMO = 3
    PESO_MAXIMO = 2 * 1024 * 1024

    def __init__(self, carpeta: Path):
        self.carpeta = Path(carpeta)
        self.carpeta.mkdir(parents=True, exist_ok=True)

    def validar(self, archivos: list[ArchivoFoto]) -> list[str]:
        if len(archivos) > self.MAXIMO:
            return ["Puedes adjuntar máximo 3 fotos."]
        for a in archivos:
            if a.tipo_mime not in self.TIPOS:
                return ["Solo se aceptan imágenes JPG, PNG o WEBP."]
            if len(a.contenido) > self.PESO_MAXIMO:
                return ["Cada foto debe pesar máximo 2 MB."]
        return []

    def guardar(self, publicacion_id: int, archivos: list[ArchivoFoto]) -> list[Foto]:
        fotos = []
        for i, a in enumerate(archivos, start=1):
            nombre = f"pub{publicacion_id}-{i}{self.TIPOS[a.tipo_mime]}"
            (self.carpeta / nombre).write_bytes(a.contenido)
            fotos.append(Foto(nombre, a.tipo_mime))
        return fotos


@dataclass
class FiltroBusqueda:
    texto: str = ""
    material: str = ""
    localidad: str = ""
    precio_max: str = ""
    orden: str = "recientes"


@dataclass
class ResultadoBusqueda:
    publicacion: Publicacion
    distancia_km: float
    reputacion: Reputacion


class EstrategiaOrden(ABC):
    clave: str
    etiqueta: str

    @abstractmethod
    def ordenar(self, resultados: list[ResultadoBusqueda]) -> list[ResultadoBusqueda]: ...


class OrdenRecientes(EstrategiaOrden):
    clave, etiqueta = "recientes", "Más recientes"

    def ordenar(self, resultados):
        return sorted(resultados, key=lambda r: r.publicacion.fecha, reverse=True)


class OrdenCercania(EstrategiaOrden):
    clave, etiqueta = "cercania", "Más cercanos"

    def ordenar(self, resultados):
        return sorted(resultados, key=lambda r: r.distancia_km)


class OrdenPrecio(EstrategiaOrden):
    clave, etiqueta = "precio", "Menor precio"

    def ordenar(self, resultados):
        return sorted(resultados, key=lambda r: r.publicacion.precio_kg)


ESTRATEGIAS_ORDEN: dict[str, EstrategiaOrden] = {e.clave: e for e in (OrdenRecientes(), OrdenCercania(), OrdenPrecio())}


class ServicioPublicaciones:
    def __init__(self, publicaciones: RepositorioPublicaciones, reportes: RepositorioReportes,
                 valoraciones: RepositorioValoraciones, localidades: CatalogoLocalidades,
                 fotos: AlmacenFotos, bus: BusDeEventos, reloj: Reloj):
        self._pubs = publicaciones
        self._reportes = reportes
        self._valoraciones = valoraciones
        self._localidades = localidades
        self._fotos = fotos
        self._bus = bus
        self._reloj = reloj

    # HU-03
    def publicar(self, vendedor: Usuario, material: str, estado: str, titulo: str, kg: str,
                 precio: str, localidad: str, descripcion: str,
                 fotos: list[ArchivoFoto] | None = None) -> Publicacion:
        fotos = fotos or []
        titulo = titulo.strip()
        errores = []
        if material not in [m.etiqueta for m in Material]:
            errores.append("Selecciona el tipo de material.")
        if estado not in [e.value for e in EstadoMaterial]:
            errores.append("Selecciona el estado del material.")
        if len(titulo) < 5:
            errores.append("El título debe tener al menos 5 caracteres.")
        kg_num = _numero(kg)
        if kg_num is None or kg_num <= 0:
            errores.append("La cantidad debe ser mayor que 0 kg.")
        precio_num = _numero(precio)
        if precio_num is None or precio_num < 0:
            errores.append("El precio debe ser 0 o mayor. Usa 0 para donaciones.")
        errores += self._fotos.validar(fotos)
        if not self._localidades.existe(localidad):
            errores.append("Selecciona la localidad de recogida.")
        if errores:
            raise ErrorValidacion(errores)
        pub = self._pubs.guardar(Publicacion(
            None, vendedor.id, Material.desde_etiqueta(material), titulo, kg_num, round(precio_num),
            EstadoMaterial(estado), localidad, descripcion.strip() or "Sin descripción.", self._reloj.ahora()))
        if fotos:
            pub.fotos = self._fotos.guardar(pub.id, fotos)
            self._pubs.guardar(pub)
        return pub

    def de_vendedor(self, vendedor_id: int) -> list[Publicacion]:
        return self._pubs.de_vendedor(vendedor_id)

    def pausar_o_reanudar(self, vendedor_id: int, publicacion_id: int) -> Publicacion:
        pub = self.obtener(publicacion_id)
        if pub.vendedor_id != vendedor_id:
            raise ErrorNegocio("Solo el vendedor puede pausar su publicación.")
        pub.pausar_o_reanudar()
        return self._pubs.guardar(pub)

    def obtener(self, publicacion_id: int) -> Publicacion:
        pub = self._pubs.obtener(publicacion_id)
        if pub is None:
            raise ErrorNegocio("Esta publicación no existe.")
        return pub

    # HU-04
    def localidad_referencia(self, usuario: Usuario | None) -> str:
        return usuario.localidad if usuario else CatalogoLocalidades.POR_DEFECTO

    def distancia(self, usuario: Usuario | None, publicacion: Publicacion) -> float:
        origen = self._localidades.obtener(self.localidad_referencia(usuario))
        return origen.distancia_a(self._localidades.obtener(publicacion.localidad))

    def buscar(self, filtro: FiltroBusqueda, usuario: Usuario | None = None) -> list[ResultadoBusqueda]:
        texto = filtro.texto.strip().lower()
        precio_max = _numero(filtro.precio_max)
        resultados = []
        for p in self._pubs.todos():
            if not p.esta_visible():
                continue
            if texto and texto not in f"{p.titulo} {p.material.etiqueta} {p.descripcion}".lower():
                continue
            if filtro.material and p.material.etiqueta != filtro.material:
                continue
            if filtro.localidad and p.localidad != filtro.localidad:
                continue
            if precio_max is not None and p.precio_kg > precio_max:
                continue
            resultados.append(ResultadoBusqueda(p, self.distancia(usuario, p), self.reputacion(p.vendedor_id)))
        estrategia = ESTRATEGIAS_ORDEN.get(filtro.orden, ESTRATEGIAS_ORDEN["recientes"])
        return estrategia.ordenar(resultados)

    def reputacion(self, usuario_id: int) -> Reputacion:
        return Reputacion.de(self._valoraciones.de_usuario(usuario_id))

    # HU-05
    def ya_reporto(self, usuario_id: int, publicacion_id: int) -> bool:
        return any(r.autor_id == usuario_id for r in self._reportes.de_publicacion(publicacion_id))

    def reportar(self, autor: Usuario, publicacion_id: int, motivo: str) -> Publicacion:
        pub = self.obtener(publicacion_id)
        if motivo not in Reporte.MOTIVOS:
            raise ErrorValidacion(["Selecciona el motivo del reporte."])
        if pub.vendedor_id == autor.id:
            raise ErrorNegocio("No puedes reportar tu propia publicación.")
        if self.ya_reporto(autor.id, publicacion_id):
            raise ErrorNegocio("Ya reportaste esta publicación.")
        self._reportes.guardar(Reporte(None, publicacion_id, autor.id, motivo, self._reloj.ahora()))
        if len(self._reportes.de_publicacion(publicacion_id)) >= Publicacion.UMBRAL_REPORTES and not pub.moderada:
            pub.enviar_a_revision()
            self._pubs.guardar(pub)
            self._bus.publicar(PublicacionEnRevision(pub))
        return pub


# ------------------------------------------------------- HU-06 y HU-09: solicitudes

@dataclass
class FilaHistorial:
    solicitud: Solicitud
    publicacion: Publicacion
    rol: str
    contraparte: Usuario
    mi_valoracion: Valoracion | None


@dataclass
class ResumenHistorial:
    filas: list[FilaHistorial] = field(default_factory=list)

    @property
    def transacciones(self) -> int:
        return len(self.filas)

    @property
    def kg_recuperados(self) -> float:
        return sum(f.solicitud.kg for f in self.filas)

    @property
    def valor_movido(self) -> int:
        return sum(f.solicitud.total for f in self.filas)


class ServicioSolicitudes:
    def __init__(self, solicitudes: RepositorioSolicitudes, publicaciones: RepositorioPublicaciones,
                 usuarios: RepositorioUsuarios, valoraciones: RepositorioValoraciones,
                 bus: BusDeEventos, reloj: Reloj):
        self._sols = solicitudes
        self._pubs = publicaciones
        self._usuarios = usuarios
        self._valoraciones = valoraciones
        self._bus = bus
        self._reloj = reloj
        self._candado = threading.Lock()

    def total_estimado(self, publicacion: Publicacion, kg: float) -> str:
        if publicacion.es_donacion:
            return "Donación: sin costo."
        return f"Total estimado: {formato_cop(publicacion.total_por(kg))} COP"

    def pendiente_de(self, comprador_id: int, publicacion_id: int) -> Solicitud | None:
        for s in self._sols.de_usuario(comprador_id):
            if (s.comprador_id == comprador_id and s.publicacion_id == publicacion_id
                    and s.estado is EstadoSolicitud.PENDIENTE):
                return s
        return None

    def solicitar(self, comprador: Usuario, publicacion_id: int, kg: str, mensaje: str) -> Solicitud:
        pub = self._pubs.obtener(publicacion_id)
        if pub is None or not pub.esta_visible():
            raise ErrorNegocio("Esta publicación no está disponible.")
        if pub.vendedor_id == comprador.id:
            raise ErrorNegocio("Esta es tu publicación. Las solicitudes llegan a la sección Solicitudes.")
        if self.pendiente_de(comprador.id, publicacion_id):
            raise ErrorNegocio("Ya tienes una solicitud pendiente por este material.")
        cantidad = _numero(kg)
        if cantidad is None or cantidad <= 0:
            raise ErrorValidacion(["Indica una cantidad mayor que 0 kg."])
        if cantidad > pub.kg:
            raise ErrorValidacion([f"Solo hay {formato_kg(pub.kg)} kg disponibles. Reduce la cantidad."])
        sol = self._sols.guardar(Solicitud(None, pub.id, comprador.id, pub.vendedor_id, cantidad,
                                           pub.precio_kg, mensaje.strip(), self._reloj.ahora()))
        self._bus.publicar(SolicitudCreada(sol, pub))
        return sol

    def _de_vendedor(self, vendedor_id: int, solicitud_id: int) -> Solicitud:
        sol = self._sols.obtener(solicitud_id)
        if sol is None or sol.vendedor_id != vendedor_id:
            raise ErrorNegocio("La solicitud no existe o no es tuya.")
        return sol

    def aceptar(self, vendedor_id: int, solicitud_id: int) -> Solicitud:
        with self._candado:
            sol = self._de_vendedor(vendedor_id, solicitud_id)
            sol.aceptar()
            self._sols.guardar(sol)
        self._bus.publicar(SolicitudRespondida(sol, self._pubs.obtener(sol.publicacion_id)))
        return sol

    def rechazar(self, vendedor_id: int, solicitud_id: int) -> Solicitud:
        with self._candado:
            sol = self._de_vendedor(vendedor_id, solicitud_id)
            sol.rechazar()
            self._sols.guardar(sol)
        self._bus.publicar(SolicitudRespondida(sol, self._pubs.obtener(sol.publicacion_id)))
        return sol

    def confirmar_entrega(self, comprador_id: int, solicitud_id: int) -> Solicitud:
        """HU-09: la transacción pasa al historial y se descuentan los kg de la publicación."""
        with self._candado:
            sol = self._sols.obtener(solicitud_id)
            if sol is None or sol.comprador_id != comprador_id:
                raise ErrorNegocio("La solicitud no existe o no es tuya.")
            sol.confirmar_entrega(self._reloj.ahora())
            pub = self._pubs.obtener(sol.publicacion_id)
            pub.descontar(sol.kg)
            self._pubs.guardar(pub)
            self._sols.guardar(sol)
        self._bus.publicar(EntregaConfirmada(sol, pub))
        return sol

    def enviadas(self, usuario_id: int) -> list[Solicitud]:
        return [s for s in self._sols.de_usuario(usuario_id)
                if s.comprador_id == usuario_id and s.estado is not EstadoSolicitud.COMPLETADA]

    def recibidas(self, usuario_id: int) -> list[Solicitud]:
        return [s for s in self._sols.de_usuario(usuario_id)
                if s.vendedor_id == usuario_id and s.estado is not EstadoSolicitud.COMPLETADA]

    def pendientes_por_responder(self, usuario_id: int) -> int:
        return sum(1 for s in self.recibidas(usuario_id) if s.estado is EstadoSolicitud.PENDIENTE)

    def historial(self, usuario_id: int) -> ResumenHistorial:
        resumen = ResumenHistorial()
        for s in self._sols.de_usuario(usuario_id):
            if s.estado is not EstadoSolicitud.COMPLETADA:
                continue
            es_compra = s.comprador_id == usuario_id
            resumen.filas.append(FilaHistorial(
                s, self._pubs.obtener(s.publicacion_id), "Compra" if es_compra else "Venta",
                self._usuarios.obtener(s.contraparte_de(usuario_id)),
                self._valoraciones.de_autor_en(usuario_id, s.id)))
        return resumen

    def obtener(self, solicitud_id: int) -> Solicitud | None:
        return self._sols.obtener(solicitud_id)


# ----------------------------------------------------------- HU-08: valoraciones

class ServicioValoraciones:
    def __init__(self, valoraciones: RepositorioValoraciones, solicitudes: RepositorioSolicitudes,
                 bus: BusDeEventos):
        self._valoraciones = valoraciones
        self._sols = solicitudes
        self._bus = bus

    def valorar(self, autor: Usuario, solicitud_id: int, estrellas: str | int, comentario: str = "") -> Valoracion:
        sol = self._sols.obtener(solicitud_id)
        if sol is None or not sol.participa(autor.id):
            raise ErrorNegocio("Solo las partes de la transacción pueden valorarla.")
        if sol.estado is not EstadoSolicitud.COMPLETADA:
            raise ErrorNegocio("Solo se valoran transacciones completadas.")
        if self._valoraciones.de_autor_en(autor.id, sol.id):
            raise ErrorNegocio("Ya valoraste esta transacción.")
        try:
            n = int(estrellas)
        except (TypeError, ValueError):
            n = 0
        valoracion = Valoracion(None, sol.contraparte_de(autor.id), n, comentario.strip()[:280], autor.id, sol.id)
        self._valoraciones.guardar(valoracion)
        self._bus.publicar(ValoracionRegistrada(valoracion))
        return valoracion


# -------------------------------------------------------- HU-07: notificaciones

class ServicioNotificaciones:
    """Observador: convierte los eventos del sistema en avisos para cada usuario."""

    def __init__(self, notificaciones: RepositorioNotificaciones, usuarios: RepositorioUsuarios,
                 bus: BusDeEventos, reloj: Reloj):
        self._notifs = notificaciones
        self._usuarios = usuarios
        self._reloj = reloj
        bus.suscribir(UsuarioRegistrado, self._al_registrarse)
        bus.suscribir(SolicitudCreada, self._al_crear_solicitud)
        bus.suscribir(SolicitudRespondida, self._al_responder)
        bus.suscribir(EntregaConfirmada, self._al_confirmar_entrega)
        bus.suscribir(ValoracionRegistrada, self._al_valorar)
        bus.suscribir(PublicacionEnRevision, self._al_enviar_a_revision)

    def notificar(self, usuario_id: int, texto: str, enlace: str = "solicitudes") -> Notificacion:
        return self._notifs.guardar(Notificacion(None, usuario_id, texto, enlace, self._reloj.ahora()))

    def _nombre(self, usuario_id: int) -> str:
        return self._usuarios.obtener(usuario_id).nombre

    def _al_registrarse(self, e: UsuarioRegistrado):
        self.notificar(e.usuario.id, f"¡Bienvenido a ReCicloBazaar, {e.usuario.nombre}! "
                                     "Ya puedes publicar tus materiales.", "publicar")

    def _al_crear_solicitud(self, e: SolicitudCreada):
        s, p, kg = e.solicitud, e.publicacion, formato_kg(e.solicitud.kg)
        self.notificar(s.vendedor_id, f'{self._nombre(s.comprador_id)} solicitó {kg} kg de "{p.titulo}".')
        self.notificar(s.comprador_id, f'Tu solicitud de {kg} kg de "{p.titulo}" fue enviada a '
                                       f'{self._nombre(s.vendedor_id)}.')

    def _al_responder(self, e: SolicitudRespondida):
        s, p = e.solicitud, e.publicacion
        if s.estado is EstadoSolicitud.ACEPTADA:
            texto = (f'{self._nombre(s.vendedor_id)} aceptó tu solicitud de {formato_kg(s.kg)} kg de '
                     f'"{p.titulo}". Coordina la recogida.')
        else:
            texto = f'{self._nombre(s.vendedor_id)} rechazó tu solicitud de "{p.titulo}".'
        self.notificar(s.comprador_id, texto)

    def _al_confirmar_entrega(self, e: EntregaConfirmada):
        s, p = e.solicitud, e.publicacion
        self.notificar(s.vendedor_id, f'{self._nombre(s.comprador_id)} confirmó la entrega de '
                                      f'{formato_kg(s.kg)} kg de "{p.titulo}". Ya puedes valorarla.', "historial")

    def _al_valorar(self, e: ValoracionRegistrada):
        v = e.valoracion
        self.notificar(v.valorado_id, f"{self._nombre(v.autor_id)} te calificó con {v.estrellas} estrellas.",
                       "historial")

    def _al_enviar_a_revision(self, e: PublicacionEnRevision):
        self.notificar(e.publicacion.vendedor_id, f'Tu publicación "{e.publicacion.titulo}" quedó oculta '
                                                  "por reportes y está en revisión.", "publicar")

    def de_usuario(self, usuario_id: int) -> list[Notificacion]:
        return self._notifs.de_usuario(usuario_id)

    def no_leidas(self, usuario_id: int) -> int:
        return sum(1 for n in self.de_usuario(usuario_id) if not n.leida)

    def marcar_leida(self, usuario_id: int, notificacion_id: int) -> None:
        n = self._notifs.obtener(notificacion_id)
        if n and n.usuario_id == usuario_id:
            n.marcar_leida()
            self._notifs.guardar(n)

    def marcar_todas(self, usuario_id: int) -> None:
        for n in self.de_usuario(usuario_id):
            if not n.leida:
                n.marcar_leida()
                self._notifs.guardar(n)


class RespuestaAutomaticaDemo:
    """Simula a los vendedores de ejemplo: aceptan las solicitudes a los 1,5 segundos,
    como en el prototipo de JavaScript, para poder mostrar el flujo completo."""

    def __init__(self, bus: BusDeEventos, aceptar: Callable[[int, int], Solicitud],
                 correos_demo: set[str], usuarios: RepositorioUsuarios, retraso: float = 1.5):
        self._aceptar = aceptar
        self._correos = correos_demo
        self._usuarios = usuarios
        self.retraso = retraso
        bus.suscribir(SolicitudCreada, self._programar)

    def _programar(self, e: SolicitudCreada):
        vendedor = self._usuarios.obtener(e.solicitud.vendedor_id)
        if vendedor.email not in self._correos:
            return
        if self.retraso <= 0:
            self._responder(vendedor.id, e.solicitud.id)
        else:
            t = threading.Timer(self.retraso, self._responder, (vendedor.id, e.solicitud.id))
            t.daemon = True
            t.start()

    def _responder(self, vendedor_id: int, solicitud_id: int):
        try:
            self._aceptar(vendedor_id, solicitud_id)
        except ErrorNegocio:
            pass  # ya fue respondida o cancelada


# ------------------------------------------------------------------- Fachada

class Plataforma:
    """Arma todos los componentes y los expone a la interfaz web y a las pruebas."""

    def __init__(self, ruta_bd: str = ":memory:", carpeta_fotos: str | Path = "media",
                 reloj: Reloj | None = None, retraso_demo: float = 1.5, cargar_demo: bool = True,
                 iteraciones_cifrado: int = 120_000):
        self.reloj = reloj or Reloj()
        self.bd = BaseDeDatos(ruta_bd)
        self.localidades = CatalogoLocalidades()
        self.bus = BusDeEventos()
        self.fotos = AlmacenFotos(Path(carpeta_fotos))
        usuarios = RepositorioUsuarios(self.bd)
        pubs = RepositorioPublicaciones(self.bd)
        sols = RepositorioSolicitudes(self.bd)
        vals = RepositorioValoraciones(self.bd)
        self.repos = {"usuarios": usuarios, "publicaciones": pubs, "solicitudes": sols,
                      "valoraciones": vals, "reportes": RepositorioReportes(self.bd),
                      "notificaciones": RepositorioNotificaciones(self.bd)}
        self.cifrador = CifradorContrasenas(iteraciones_cifrado)
        self.cuentas = ServicioCuentas(usuarios, self.cifrador, self.localidades, self.bus)
        self.publicaciones = ServicioPublicaciones(pubs, self.repos["reportes"], vals, self.localidades,
                                                   self.fotos, self.bus, self.reloj)
        self.solicitudes = ServicioSolicitudes(sols, pubs, usuarios, vals, self.bus, self.reloj)
        self.valoraciones = ServicioValoraciones(vals, sols, self.bus)
        self.notificaciones = ServicioNotificaciones(self.repos["notificaciones"], usuarios, self.bus, self.reloj)
        from .datos_demo import CORREOS_VENDEDORES_DEMO, CargadorDatosDemo
        self.respuesta_demo = RespuestaAutomaticaDemo(self.bus, self.solicitudes.aceptar,
                                                      CORREOS_VENDEDORES_DEMO, usuarios, retraso_demo)
        self._cargador = CargadorDatosDemo(self)
        if cargar_demo and self.bd.esta_vacia():
            self._cargador.cargar()

    def restablecer_demo(self) -> None:
        self.bd.vaciar()
        self._cargador.cargar()


def _numero(texto) -> float | None:
    try:
        return float(str(texto).replace(",", "."))
    except (TypeError, ValueError):
        return None
