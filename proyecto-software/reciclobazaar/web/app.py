"""Aplicación web WSGI: enrutador y controladores de cada pantalla."""
from __future__ import annotations

import mimetypes
import re
from pathlib import Path
from typing import Callable
from urllib.parse import quote

from ..dominio import ErrorAutenticacion, ErrorNegocio, ErrorValidacion
from ..servicios import FiltroBusqueda, Plataforma
from .http import AlmacenSesiones, Peticion, Redireccion, Respuesta
from .plantillas import Plantillas, e

ESTATICOS = Path(__file__).parent / "estatico"


class Contexto:
    """Lo que un controlador necesita de la petición en curso: datos, sesión y usuario."""

    def __init__(self, peticion: Peticion, token: str, sesion: dict, plataforma: Plataforma):
        self.peticion = peticion
        self.token = token
        self.sesion = sesion
        self.usuario = plataforma.cuentas.obtener(sesion["usuario_id"]) if sesion["usuario_id"] else None

    def avisar(self, texto: str) -> None:
        self.sesion["avisos"].append(texto)


class Enrutador:
    """Asocia (método, patrón de ruta) con el método del controlador que la atiende."""

    def __init__(self):
        self._rutas: list[tuple[str, re.Pattern, str, bool]] = []

    def agregar(self, metodo: str, patron: str, accion: str, privada: bool = False) -> None:
        regex = re.compile("^" + re.sub(r"<(\w+)>", r"(?P<\1>\\d+)", patron) + "$")
        self._rutas.append((metodo, regex, accion, privada))

    def resolver(self, metodo: str, ruta: str):
        for m, regex, accion, privada in self._rutas:
            coincidencia = regex.match(ruta)
            if m == metodo and coincidencia:
                return accion, {k: int(v) for k, v in coincidencia.groupdict().items()}, privada
        return None, {}, False


class AplicacionWeb:
    def __init__(self, plataforma: Plataforma):
        self.p = plataforma
        self.sesiones = AlmacenSesiones()
        self.html = Plantillas(plataforma.localidades)
        self.rutas = Enrutador()
        for metodo, patron, accion, privada in [
            ("GET", "/", "inicio", False), ("GET", "/explorar", "explorar", False),
            ("GET", "/registro", "registro", False), ("POST", "/registro", "registro", False),
            ("GET", "/ingresar", "ingresar", False), ("POST", "/ingresar", "ingresar", False),
            ("POST", "/salir", "salir", False), ("GET", "/privacidad", "privacidad", False),
            ("GET", "/perfil", "perfil", True), ("POST", "/perfil", "perfil", True),
            ("GET", "/publicar", "publicar", True), ("POST", "/publicar", "publicar", True),
            ("POST", "/publicaciones/<id>/pausar", "pausar", True),
            ("GET", "/material/<id>", "material", False),
            ("POST", "/material/<id>/solicitar", "solicitar", True),
            ("POST", "/material/<id>/reportar", "reportar", True),
            ("GET", "/solicitudes", "solicitudes", True),
            ("POST", "/solicitudes/<id>/aceptar", "aceptar", True),
            ("POST", "/solicitudes/<id>/rechazar", "rechazar", True),
            ("POST", "/solicitudes/<id>/confirmar", "confirmar", True),
            ("GET", "/notificaciones", "notificaciones", True),
            ("POST", "/notificaciones/leidas", "marcar_leidas", True),
            ("GET", "/notificaciones/<id>/ver", "ver_notificacion", True),
            ("GET", "/historial", "historial", True),
            ("POST", "/historial/<id>/valorar", "valorar", True),
            ("POST", "/restablecer", "restablecer", False),
        ]:
            self.rutas.agregar(metodo, patron, accion, privada)

    # ----------------------------------------------------------- WSGI
    def __call__(self, entorno, iniciar):
        try:
            respuesta = self.atender(Peticion(entorno))
        except ValueError as error:
            respuesta = Respuesta(f"<h1>Solicitud no válida</h1><p>{e(error)}</p>", 400)
        return respuesta.a_wsgi(iniciar)

    def atender(self, peticion: Peticion) -> Respuesta:
        if peticion.ruta.startswith(("/estatico/", "/media/")):
            return self._archivo(peticion.ruta)
        token, sesion = self.sesiones.de(peticion)
        ctx = Contexto(peticion, token, sesion, self.p)
        accion, argumentos, privada = self.rutas.resolver(peticion.metodo, peticion.ruta)
        if accion is None:
            respuesta = self._pagina(ctx, "No encontrada", '<div class="empty">Esta página no existe. '
                                                           '<a href="/explorar">Volver a explorar</a></div>', "", 404)
        elif privada and ctx.usuario is None:  # HU-02: las secciones privadas redirigen a Ingresar
            respuesta = Redireccion("/ingresar?siguiente=" + quote(peticion.ruta))
        else:
            controlador: Callable[..., Respuesta] = getattr(self, accion)
            try:
                respuesta = controlador(ctx, **argumentos)
            except ErrorNegocio as error:
                ctx.avisar(str(error))
                respuesta = Redireccion("/explorar")
        respuesta.poner_cookie(AlmacenSesiones.COOKIE, ctx.token)
        return respuesta

    def _archivo(self, ruta: str) -> Respuesta:
        base = ESTATICOS if ruta.startswith("/estatico/") else self.p.fotos.carpeta
        nombre = ruta.split("/", 2)[2]
        archivo = (base / nombre).resolve()
        if base.resolve() not in archivo.parents or not archivo.is_file():  # evita salir de la carpeta
            return Respuesta("No encontrado", 404, "text/plain; charset=utf-8")
        return Respuesta(archivo.read_bytes(), tipo=mimetypes.guess_type(archivo.name)[0] or "application/octet-stream")

    def _pagina(self, ctx: Contexto, titulo: str, contenido: str, seccion: str, estado: int = 200) -> Respuesta:
        u = ctx.usuario
        avisos, ctx.sesion["avisos"] = ctx.sesion["avisos"], []
        html = self.html.pagina(titulo, contenido, u, seccion,
                                self.p.notificaciones.no_leidas(u.id) if u else 0,
                                self.p.solicitudes.pendientes_por_responder(u.id) if u else 0, avisos)
        return Respuesta(html, estado)

    # ------------------------------------------------------------ HU-01 y HU-02
    def inicio(self, ctx):
        return Redireccion("/explorar")

    def registro(self, ctx):
        f, mensajes = ctx.peticion.formulario, []
        if ctx.peticion.metodo == "POST":
            try:
                u = self.p.cuentas.registrar(f.get("nombre", ""), f.get("email", ""), f.get("contrasena", ""),
                                             f.get("tipo", ""), f.get("localidad", ""), f.get("acepta") == "si")
                ctx.sesion["usuario_id"] = u.id
                ctx.avisar("Cuenta creada. Sesión iniciada.")
                return Redireccion("/explorar")
            except ErrorValidacion as error:
                mensajes = error.mensajes
        return self._pagina(ctx, "Crear cuenta", self.html.registro(f, mensajes), "registro")

    def ingresar(self, ctx):
        f = ctx.peticion.formulario
        siguiente = f.get("siguiente") or ctx.peticion.query.get("siguiente", "/explorar")
        if not siguiente.startswith("/") or siguiente.startswith("//"):
            siguiente = "/explorar"
        mensaje = ""
        if ctx.peticion.metodo == "POST":
            try:
                u = self.p.cuentas.ingresar(f.get("email", ""), f.get("contrasena", ""))
                ctx.sesion["usuario_id"] = u.id
                ctx.avisar(f"Hola, {u.nombre}")
                return Redireccion(siguiente)
            except ErrorAutenticacion as error:
                mensaje = str(error)
        return self._pagina(ctx, "Ingresar", self.html.ingresar(f.get("email", ""), mensaje, siguiente), "ingresar")

    def salir(self, ctx):
        self.sesiones.cerrar(ctx.token)
        _, ctx.sesion = self.sesiones.de(ctx.peticion)
        r = Redireccion("/explorar")
        r.poner_cookie(AlmacenSesiones.COOKIE, "", borrar=True)
        return r

    def privacidad(self, ctx):
        return self._pagina(ctx, "Política de datos", self.html.privacidad(), "")

    def perfil(self, ctx):
        mensajes = []
        if ctx.peticion.metodo == "POST":
            f = ctx.peticion.formulario
            try:
                ctx.usuario = self.p.cuentas.actualizar_perfil(ctx.usuario.id, f.get("nombre", ""), f.get("tipo", ""),
                                                               f.get("localidad", ""), f.get("contrasena", ""))
                ctx.avisar("Perfil actualizado")
                return Redireccion("/perfil")
            except ErrorValidacion as error:
                mensajes = error.mensajes
        rep = self.p.publicaciones.reputacion(ctx.usuario.id)
        return self._pagina(ctx, "Mi perfil", self.html.perfil(ctx.usuario, rep, mensajes), "perfil")

    # ------------------------------------------------------------ HU-03
    def publicar(self, ctx):
        f, mensajes = ctx.peticion.formulario, []
        if ctx.peticion.metodo == "POST":
            try:
                pub = self.p.publicaciones.publicar(
                    ctx.usuario, f.get("material", ""), f.get("estado", ""), f.get("titulo", ""), f.get("kg", ""),
                    f.get("precio", ""), f.get("localidad", ""), f.get("descripcion", ""),
                    ctx.peticion.archivos.get("fotos", []))
                ctx.avisar("Material publicado")
                return Redireccion(f"/material/{pub.id}")
            except ErrorValidacion as error:
                mensajes = error.mensajes
        mias = self.p.publicaciones.de_vendedor(ctx.usuario.id)
        return self._pagina(ctx, "Publicar", self.html.publicar(ctx.usuario, f, mensajes, mias), "publicar")

    def pausar(self, ctx, id):
        pub = self.p.publicaciones.pausar_o_reanudar(ctx.usuario.id, id)
        ctx.avisar("Publicación reanudada" if pub.activa else "Publicación pausada")
        return Redireccion("/publicar")

    # ------------------------------------------------------------ HU-04
    def explorar(self, ctx):
        q = ctx.peticion.query
        filtro = FiltroBusqueda(q.get("q", ""), q.get("material", ""), q.get("localidad", ""),
                                q.get("precio_max", ""), q.get("orden", "recientes"))
        resultados = self.p.publicaciones.buscar(filtro, ctx.usuario)
        origen = self.p.publicaciones.localidad_referencia(ctx.usuario)
        contenido = self.html.explorar(filtro, resultados, q.get("vista", "lista"), origen, ctx.usuario is not None)
        return self._pagina(ctx, "Explorar", contenido, "explorar")

    # ------------------------------------------------------------ HU-05 y HU-06
    def material(self, ctx, id, mensajes_sol=(), mensajes_rep=(), datos=None, estado=200):
        pub = self.p.publicaciones.obtener(id)
        if not pub.esta_visible() and (ctx.usuario is None or ctx.usuario.id != pub.vendedor_id):
            raise ErrorNegocio("Esta publicación no está disponible.")
        u = ctx.usuario
        datos = datos or {}
        try:
            kg = float(datos["kg"]) if datos.get("kg") else min(5, pub.kg)
        except ValueError:
            kg = 0
        contenido = self.html.detalle(
            pub, self.p.cuentas.obtener(pub.vendedor_id), self.p.publicaciones.reputacion(pub.vendedor_id),
            self.p.publicaciones.distancia(u, pub), self.p.publicaciones.localidad_referencia(u), u,
            self.p.solicitudes.pendiente_de(u.id, pub.id) if u else None,
            self.p.publicaciones.ya_reporto(u.id, pub.id) if u else False,
            self.p.solicitudes.total_estimado(pub, kg), list(mensajes_sol), list(mensajes_rep), datos)
        return self._pagina(ctx, pub.titulo, contenido, "explorar", estado)

    def solicitar(self, ctx, id):
        f = ctx.peticion.formulario
        try:
            self.p.solicitudes.solicitar(ctx.usuario, id, f.get("kg", ""), f.get("mensaje", ""))
        except ErrorValidacion as error:
            return self.material(ctx, id, mensajes_sol=error.mensajes, datos=f, estado=422)
        ctx.avisar("Solicitud enviada")
        return Redireccion("/solicitudes?pestana=enviadas")

    def reportar(self, ctx, id):
        try:
            self.p.publicaciones.reportar(ctx.usuario, id, ctx.peticion.campo("motivo"))
        except ErrorValidacion as error:
            return self.material(ctx, id, mensajes_rep=error.mensajes, estado=422)
        ctx.avisar("Reporte enviado")
        return Redireccion(f"/material/{id}#reportar")

    # ------------------------------------------------------------ HU-06, HU-07, HU-09
    def solicitudes(self, ctx):
        u = ctx.usuario
        pestana = ctx.peticion.query.get("pestana", "enviadas")
        contenido = self.html.solicitudes(pestana, self.p.solicitudes.enviadas(u.id), self.p.solicitudes.recibidas(u.id),
                                          self.p.publicaciones.obtener, self.p.cuentas.obtener)
        return self._pagina(ctx, "Solicitudes", contenido, "solicitudes")

    def aceptar(self, ctx, id):
        self.p.solicitudes.aceptar(ctx.usuario.id, id)
        ctx.avisar("Solicitud aceptada")
        return Redireccion("/solicitudes?pestana=recibidas")

    def rechazar(self, ctx, id):
        self.p.solicitudes.rechazar(ctx.usuario.id, id)
        ctx.avisar("Solicitud rechazada")
        return Redireccion("/solicitudes?pestana=recibidas")

    def confirmar(self, ctx, id):
        self.p.solicitudes.confirmar_entrega(ctx.usuario.id, id)
        ctx.avisar("Entrega confirmada. La transacción pasó al historial.")
        return Redireccion("/historial")

    def notificaciones(self, ctx):
        lista = self.p.notificaciones.de_usuario(ctx.usuario.id)
        return self._pagina(ctx, "Notificaciones", self.html.notificaciones(lista), "notificaciones")

    def marcar_leidas(self, ctx):
        self.p.notificaciones.marcar_todas(ctx.usuario.id)
        return Redireccion("/notificaciones")

    def ver_notificacion(self, ctx, id):
        self.p.notificaciones.marcar_leida(ctx.usuario.id, id)
        n = self.p.repos["notificaciones"].obtener(id)
        return Redireccion("/" + (n.enlace if n and n.usuario_id == ctx.usuario.id else "notificaciones"))

    # ------------------------------------------------------------ HU-08 y HU-09
    def historial(self, ctx, mensajes=(), valorando=None, estado=200):
        valorar = valorando or ctx.peticion.query.get("valorar")
        resumen = self.p.solicitudes.historial(ctx.usuario.id)
        contenido = self.html.historial(resumen, int(valorar) if valorar and str(valorar).isdigit() else None, list(mensajes))
        return self._pagina(ctx, "Historial", contenido, "historial", estado)

    def valorar(self, ctx, id):
        f = ctx.peticion.formulario
        try:
            v = self.p.valoraciones.valorar(ctx.usuario, id, f.get("estrellas", "0"), f.get("comentario", ""))
        except ErrorValidacion as error:
            return self.historial(ctx, error.mensajes, id, 422)
        ctx.avisar(f"Gracias. Tu valoración de {v.estrellas} estrellas quedó registrada.")
        return Redireccion("/historial")

    def restablecer(self, ctx):
        self.p.restablecer_demo()
        ctx.sesion["usuario_id"] = None
        ctx.avisar("Datos de demo restablecidos")
        return Redireccion("/explorar")
