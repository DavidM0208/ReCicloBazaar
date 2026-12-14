"""Datos de ejemplo: los mismos usuarios, publicaciones y transacciones del prototipo
en JavaScript, para que el escenario de pruebas de las historias de usuario se repita."""
from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from .dominio import (EstadoMaterial, EstadoSolicitud, Material, Notificacion, Publicacion, Solicitud,
                      TipoUsuario, Usuario, Valoracion)

if TYPE_CHECKING:
    from .servicios import Plataforma

CORREO_DEMO = "demo@reciclobazaar.co"
CONTRASENA_DEMO = "reciclo123"
CORREOS_VENDEDORES_DEMO = {"carlos@tienda.co", "asorecicla@correo.co", "lapiz@correo.co", "huerta@correo.co"}

USUARIOS = [  # nombre, correo, contraseña, tipo, localidad
    ("Laura Gómez", CORREO_DEMO, CONTRASENA_DEMO, TipoUsuario.HOGAR, "Teusaquillo"),
    ("Tienda Don Carlos", "carlos@tienda.co", "carlos123", TipoUsuario.TIENDA, "Kennedy"),
    ("Asorecicla Suba", "asorecicla@correo.co", "suba12345", TipoUsuario.RECICLADOR, "Suba"),
    ("Papelería El Lápiz", "lapiz@correo.co", "lapiz1234", TipoUsuario.COMERCIO, "Chapinero"),
    ("Restaurante La Huerta", "huerta@correo.co", "huerta123", TipoUsuario.COMERCIO, "Usaquén"),
]

PUBLICACIONES = [  # vendedor (índice), material, título, kg, precio, estado, localidad, descripción, días atrás
    (1, Material.CARTON, "Cajas de cartón corrugado aplanadas", 45, 350, EstadoMaterial.LIMPIO, "Kennedy",
     "Cajas de mercancía de la semana, secas y aplanadas. Recoger en horario de tienda.", 1),
    (2, Material.PET, "Botellas PET compactadas", 120, 900, EstadoMaterial.LIMPIO, "Suba",
     "Pacas de PET transparente sin tapa ni etiqueta.", 2),
    (3, Material.PAPEL, "Papel de archivo blanco", 30, 500, EstadoMaterial.LIMPIO, "Chapinero",
     "Resmas de archivo muerto, sin ganchos.", 3),
    (4, Material.VIDRIO, "Botellas de vidrio ámbar y verde", 60, 150, EstadoMaterial.MIXTO, "Usaquén",
     "Botellas de bebidas, mezcladas por color.", 1),
    (1, Material.TAPAS, "Tapas plásticas para fundación", 8, 0, EstadoMaterial.LIMPIO, "Kennedy",
     "Donación de tapas recolectadas por clientes.", 5),
    (2, Material.ALUMINIO, "Latas de aluminio prensadas", 25, 4200, EstadoMaterial.LIMPIO, "Suba",
     "Latas de bebida prensadas en bolsa.", 4),
    (4, Material.CARTON, "Cartón de cocina con algo de grasa", 20, 120, EstadoMaterial.REQUIERE_LIMPIEZA,
     "Usaquén", "Cajas de insumos de cocina. Algunas con manchas.", 6),
    (3, Material.PET, "Envases PET de colores", 15, 600, EstadoMaterial.MIXTO, "Chapinero",
     "Envases de bebidas de varios colores.", 2),
    (0, Material.PAPEL, "Periódicos y revistas", 12, 250, EstadoMaterial.MIXTO, "Teusaquillo",
     "Acumulado de tres meses en casa.", 7),
]


class CargadorDatosDemo:
    def __init__(self, plataforma: "Plataforma"):
        self._p = plataforma

    def cargar(self) -> None:
        p, r = self._p, self._p.repos
        ahora = p.reloj.ahora()
        hace = lambda dias: ahora - timedelta(days=dias)
        u = [r["usuarios"].guardar(Usuario(None, n, e, p.cifrador.cifrar(c), t, l))
             for n, e, c, t, l in USUARIOS]
        pubs = [r["publicaciones"].guardar(Publicacion(None, u[v].id, m, ti, kg, pr, es, lo, de, hace(d)))
                for v, m, ti, kg, pr, es, lo, de, d in PUBLICACIONES]
        papel, latas = pubs[2], pubs[5]
        s1 = r["solicitudes"].guardar(Solicitud(None, papel.id, u[0].id, u[3].id, 10, 500,
                                                "Paso el sábado en la mañana.", hace(12), EstadoSolicitud.COMPLETADA))
        r["solicitudes"].guardar(Solicitud(None, latas.id, u[0].id, u[2].id, 5, 4200,
                                           "Me interesa para un proyecto escolar.", hace(4), EstadoSolicitud.COMPLETADA))
        # Reputación previa de los vendedores (valoraciones de transacciones anteriores)
        for indice, estrellas in [(1, 4), (1, 5), (2, 5), (2, 4), (2, 5), (4, 3), (4, 4)]:
            r["valoraciones"].guardar(Valoracion(None, u[indice].id, estrellas))
        r["valoraciones"].guardar(Valoracion(None, u[3].id, 5, "Material en excelente estado y muy puntuales.",
                                             u[0].id, s1.id))
        r["notificaciones"].guardar(Notificacion(
            None, u[0].id, "Asorecicla Suba marcó como entregada tu compra de Latas de aluminio prensadas. "
                           "Ya puedes valorarla.", "historial", hace(4)))
