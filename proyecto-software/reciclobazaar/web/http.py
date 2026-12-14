"""Objetos de petición y respuesta HTTP sobre WSGI (PEP 3333), sin dependencias externas."""
from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from email import message_from_bytes
from email.policy import HTTP
from http import HTTPStatus
from http.cookies import SimpleCookie
from urllib.parse import parse_qs

from ..servicios import ArchivoFoto

LIMITE_CUERPO = 8 * 1024 * 1024  # 3 fotos de 2 MB más los campos del formulario


class Peticion:
    def __init__(self, entorno: dict):
        self.entorno = entorno
        self.metodo = entorno.get("REQUEST_METHOD", "GET").upper()
        self.ruta = entorno.get("PATH_INFO", "/") or "/"
        self.query = {k: v[-1] for k, v in parse_qs(entorno.get("QUERY_STRING", "")).items()}
        self.formulario: dict[str, str] = {}
        self.archivos: dict[str, list[ArchivoFoto]] = {}
        cookie = SimpleCookie(entorno.get("HTTP_COOKIE", ""))
        self.cookies = {k: m.value for k, m in cookie.items()}
        if self.metodo == "POST":
            self._leer_cuerpo()

    def _leer_cuerpo(self) -> None:
        largo = int(self.entorno.get("CONTENT_LENGTH") or 0)
        if largo > LIMITE_CUERPO:
            raise ValueError("El formulario es demasiado grande.")
        cuerpo = self.entorno["wsgi.input"].read(largo) if largo else b""
        tipo = self.entorno.get("CONTENT_TYPE", "")
        if tipo.startswith("multipart/form-data"):
            self._leer_multipart(tipo, cuerpo)
        else:
            self.formulario = {k: v[-1] for k, v in parse_qs(cuerpo.decode("utf-8"), keep_blank_values=True).items()}

    def _leer_multipart(self, tipo: str, cuerpo: bytes) -> None:
        mensaje = message_from_bytes(b"Content-Type: " + tipo.encode() + b"\r\n\r\n" + cuerpo, policy=HTTP)
        for parte in mensaje.iter_parts():
            nombre = parte.get_param("name", header="content-disposition")
            archivo = parte.get_filename()
            contenido = parte.get_payload(decode=True) or b""
            if archivo is not None:
                if archivo:  # un campo de archivo vacío llega sin nombre
                    self.archivos.setdefault(nombre, []).append(
                        ArchivoFoto(archivo, parte.get_content_type(), contenido))
            else:
                self.formulario[nombre] = contenido.decode("utf-8")

    def campo(self, nombre: str, defecto: str = "") -> str:
        return self.formulario.get(nombre, defecto)


@dataclass
class Respuesta:
    cuerpo: bytes | str = b""
    estado: int = 200
    tipo: str = "text/html; charset=utf-8"
    cabeceras: list[tuple[str, str]] = field(default_factory=list)

    def a_wsgi(self, iniciar):
        cuerpo = self.cuerpo.encode("utf-8") if isinstance(self.cuerpo, str) else self.cuerpo
        estado = HTTPStatus(self.estado)
        iniciar(f"{estado.value} {estado.phrase}",
                [("Content-Type", self.tipo), ("Content-Length", str(len(cuerpo))), *self.cabeceras])
        return [cuerpo]

    def poner_cookie(self, nombre: str, valor: str, borrar: bool = False) -> None:
        extra = "; Max-Age=0" if borrar else ""
        self.cabeceras.append(("Set-Cookie", f"{nombre}={valor}; Path=/; HttpOnly; SameSite=Lax{extra}"))


class Redireccion(Respuesta):
    def __init__(self, destino: str):
        super().__init__(b"", 303, cabeceras=[("Location", destino)])


class AlmacenSesiones:
    """Sesiones en memoria: token aleatorio en una cookie -> usuario y avisos pendientes."""

    COOKIE = "rcb_sesion"

    def __init__(self):
        self._datos: dict[str, dict] = {}

    def de(self, peticion: Peticion) -> tuple[str, dict]:
        token = peticion.cookies.get(self.COOKIE)
        if token not in self._datos:
            token = secrets.token_urlsafe(24)
            self._datos[token] = {"usuario_id": None, "avisos": []}
        return token, self._datos[token]

    def cerrar(self, token: str) -> None:
        self._datos.pop(token, None)
