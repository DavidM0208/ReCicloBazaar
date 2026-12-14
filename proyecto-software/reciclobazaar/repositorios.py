"""Persistencia en SQLite con el patrón Repositorio.

La clase abstracta RepositorioSQLite define el comportamiento común (guardar,
obtener, listar) y cada repositorio concreto solo dice cómo convertir una fila en
un objeto del dominio y un objeto en columnas (herencia y polimorfismo). Así, los
servicios no conocen SQL: si mañana se cambia a PostgreSQL, solo cambia esta capa.
"""
from __future__ import annotations

import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Generic, TypeVar

from .dominio import (EstadoMaterial, EstadoSolicitud, Foto, Material, Notificacion,
                      Publicacion, Reporte, Solicitud, TipoUsuario, Usuario, Valoracion)

T = TypeVar("T")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuario (
  id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  hash_contrasena TEXT NOT NULL, tipo TEXT NOT NULL, localidad TEXT NOT NULL,
  acepto_datos INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS publicacion (
  id INTEGER PRIMARY KEY, vendedor_id INTEGER NOT NULL REFERENCES usuario(id),
  material TEXT NOT NULL, titulo TEXT NOT NULL, kg REAL NOT NULL, precio_kg INTEGER NOT NULL,
  estado TEXT NOT NULL, localidad TEXT NOT NULL, descripcion TEXT NOT NULL, fecha TEXT NOT NULL,
  activa INTEGER NOT NULL, moderada INTEGER NOT NULL, fotos TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS solicitud (
  id INTEGER PRIMARY KEY, publicacion_id INTEGER NOT NULL REFERENCES publicacion(id),
  comprador_id INTEGER NOT NULL REFERENCES usuario(id), vendedor_id INTEGER NOT NULL REFERENCES usuario(id),
  kg REAL NOT NULL, precio_kg INTEGER NOT NULL, mensaje TEXT NOT NULL, fecha TEXT NOT NULL, estado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS valoracion (
  id INTEGER PRIMARY KEY, valorado_id INTEGER NOT NULL REFERENCES usuario(id),
  estrellas INTEGER NOT NULL CHECK (estrellas BETWEEN 1 AND 5), comentario TEXT NOT NULL,
  autor_id INTEGER REFERENCES usuario(id), solicitud_id INTEGER REFERENCES solicitud(id),
  UNIQUE (autor_id, solicitud_id));
CREATE TABLE IF NOT EXISTS reporte (
  id INTEGER PRIMARY KEY, publicacion_id INTEGER NOT NULL REFERENCES publicacion(id),
  autor_id INTEGER NOT NULL REFERENCES usuario(id), motivo TEXT NOT NULL, fecha TEXT NOT NULL,
  UNIQUE (publicacion_id, autor_id));
CREATE TABLE IF NOT EXISTS notificacion (
  id INTEGER PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  texto TEXT NOT NULL, enlace TEXT NOT NULL, fecha TEXT NOT NULL, leida INTEGER NOT NULL);
"""


class BaseDeDatos:
    """Envuelve la conexión SQLite y crea el esquema."""

    def __init__(self, ruta: str = ":memory:"):
        self.conexion = sqlite3.connect(ruta, check_same_thread=False)
        self.conexion.row_factory = sqlite3.Row
        self.conexion.execute("PRAGMA foreign_keys = ON")
        self.conexion.executescript(ESQUEMA)

    def esta_vacia(self) -> bool:
        return self.conexion.execute("SELECT COUNT(*) FROM usuario").fetchone()[0] == 0

    def cerrar(self) -> None:
        self.conexion.close()

    def vaciar(self) -> None:
        for tabla in ("notificacion", "reporte", "valoracion", "solicitud", "publicacion", "usuario"):
            self.conexion.execute(f"DELETE FROM {tabla}")
        self.conexion.commit()


class RepositorioSQLite(ABC, Generic[T]):
    """Repositorio genérico: las subclases definen tabla, columnas y conversión."""

    tabla: str
    columnas: tuple[str, ...]

    def __init__(self, bd: BaseDeDatos):
        self._bd = bd

    @property
    def _cx(self) -> sqlite3.Connection:
        return self._bd.conexion

    @abstractmethod
    def _a_objeto(self, fila: sqlite3.Row) -> T: ...

    @abstractmethod
    def _a_fila(self, obj: T) -> tuple: ...

    def guardar(self, obj: T) -> T:
        """Inserta si el objeto no tiene id; si lo tiene, lo actualiza."""
        valores = self._a_fila(obj)
        if obj.id is None:
            marcas = ", ".join("?" * len(self.columnas))
            cur = self._cx.execute(
                f"INSERT INTO {self.tabla} ({', '.join(self.columnas)}) VALUES ({marcas})", valores)
            obj.id = cur.lastrowid
        else:
            asignaciones = ", ".join(f"{c} = ?" for c in self.columnas)
            self._cx.execute(f"UPDATE {self.tabla} SET {asignaciones} WHERE id = ?", (*valores, obj.id))
        self._cx.commit()
        return obj

    def obtener(self, id_: int) -> T | None:
        fila = self._cx.execute(f"SELECT * FROM {self.tabla} WHERE id = ?", (id_,)).fetchone()
        return self._a_objeto(fila) if fila else None

    def _buscar(self, condicion: str = "1", parametros: tuple = (), orden: str = "id") -> list[T]:
        filas = self._cx.execute(
            f"SELECT * FROM {self.tabla} WHERE {condicion} ORDER BY {orden}", parametros).fetchall()
        return [self._a_objeto(f) for f in filas]

    def todos(self) -> list[T]:
        return self._buscar()


def _fecha(texto: str) -> datetime:
    return datetime.fromisoformat(texto)


class RepositorioUsuarios(RepositorioSQLite[Usuario]):
    tabla = "usuario"
    columnas = ("nombre", "email", "hash_contrasena", "tipo", "localidad", "acepto_datos")

    def _a_objeto(self, f):
        return Usuario(f["id"], f["nombre"], f["email"], f["hash_contrasena"],
                       TipoUsuario(f["tipo"]), f["localidad"], bool(f["acepto_datos"]))

    def _a_fila(self, u):
        return (u.nombre, u.email, u.hash_contrasena, u.tipo.value, u.localidad, int(u.acepto_datos))

    def por_email(self, email: str) -> Usuario | None:
        r = self._buscar("email = ?", (email,))
        return r[0] if r else None


class RepositorioPublicaciones(RepositorioSQLite[Publicacion]):
    tabla = "publicacion"
    columnas = ("vendedor_id", "material", "titulo", "kg", "precio_kg", "estado", "localidad",
                "descripcion", "fecha", "activa", "moderada", "fotos")

    def _a_objeto(self, f):
        fotos = [Foto(*x.split("|")) for x in f["fotos"].split(";") if x]
        return Publicacion(f["id"], f["vendedor_id"], Material.desde_etiqueta(f["material"]), f["titulo"],
                           f["kg"], f["precio_kg"], EstadoMaterial(f["estado"]), f["localidad"],
                           f["descripcion"], _fecha(f["fecha"]), bool(f["activa"]), bool(f["moderada"]), fotos)

    def _a_fila(self, p):
        fotos = ";".join(f"{x.nombre_archivo}|{x.tipo_mime}" for x in p.fotos)
        return (p.vendedor_id, p.material.etiqueta, p.titulo, p.kg, p.precio_kg, p.estado.value,
                p.localidad, p.descripcion, p.fecha.isoformat(), int(p.activa), int(p.moderada), fotos)

    def de_vendedor(self, vendedor_id: int) -> list[Publicacion]:
        return self._buscar("vendedor_id = ?", (vendedor_id,), "fecha DESC")


class RepositorioSolicitudes(RepositorioSQLite[Solicitud]):
    tabla = "solicitud"
    columnas = ("publicacion_id", "comprador_id", "vendedor_id", "kg", "precio_kg", "mensaje", "fecha", "estado")

    def _a_objeto(self, f):
        return Solicitud(f["id"], f["publicacion_id"], f["comprador_id"], f["vendedor_id"], f["kg"],
                         f["precio_kg"], f["mensaje"], _fecha(f["fecha"]), EstadoSolicitud(f["estado"]))

    def _a_fila(self, s):
        return (s.publicacion_id, s.comprador_id, s.vendedor_id, s.kg, s.precio_kg, s.mensaje,
                s.fecha.isoformat(), s.estado.value)

    def de_usuario(self, usuario_id: int) -> list[Solicitud]:
        return self._buscar("comprador_id = ? OR vendedor_id = ?", (usuario_id, usuario_id), "fecha DESC")


class RepositorioValoraciones(RepositorioSQLite[Valoracion]):
    tabla = "valoracion"
    columnas = ("valorado_id", "estrellas", "comentario", "autor_id", "solicitud_id")

    def _a_objeto(self, f):
        return Valoracion(f["id"], f["valorado_id"], f["estrellas"], f["comentario"], f["autor_id"], f["solicitud_id"])

    def _a_fila(self, v):
        return (v.valorado_id, v.estrellas, v.comentario, v.autor_id, v.solicitud_id)

    def de_usuario(self, usuario_id: int) -> list[Valoracion]:
        return self._buscar("valorado_id = ?", (usuario_id,))

    def de_autor_en(self, autor_id: int, solicitud_id: int) -> Valoracion | None:
        r = self._buscar("autor_id = ? AND solicitud_id = ?", (autor_id, solicitud_id))
        return r[0] if r else None


class RepositorioReportes(RepositorioSQLite[Reporte]):
    tabla = "reporte"
    columnas = ("publicacion_id", "autor_id", "motivo", "fecha")

    def _a_objeto(self, f):
        return Reporte(f["id"], f["publicacion_id"], f["autor_id"], f["motivo"], _fecha(f["fecha"]))

    def _a_fila(self, r):
        return (r.publicacion_id, r.autor_id, r.motivo, r.fecha.isoformat())

    def de_publicacion(self, publicacion_id: int) -> list[Reporte]:
        return self._buscar("publicacion_id = ?", (publicacion_id,))


class RepositorioNotificaciones(RepositorioSQLite[Notificacion]):
    tabla = "notificacion"
    columnas = ("usuario_id", "texto", "enlace", "fecha", "leida")

    def _a_objeto(self, f):
        return Notificacion(f["id"], f["usuario_id"], f["texto"], f["enlace"], _fecha(f["fecha"]), bool(f["leida"]))

    def _a_fila(self, n):
        return (n.usuario_id, n.texto, n.enlace, n.fecha.isoformat(), int(n.leida))

    def de_usuario(self, usuario_id: int) -> list[Notificacion]:
        return self._buscar("usuario_id = ?", (usuario_id,), "fecha DESC, id DESC")
