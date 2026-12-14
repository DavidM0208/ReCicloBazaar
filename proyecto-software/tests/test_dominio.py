"""Pruebas unitarias de las clases del dominio y de la seguridad."""
import unittest
from datetime import datetime

from reciclobazaar.dominio import (CatalogoLocalidades, ErrorNegocio, ErrorValidacion, EstadoMaterial,
                                   EstadoSolicitud, Material, Publicacion, Reputacion, Solicitud, Valoracion)
from reciclobazaar.seguridad import CifradorContrasenas

AHORA = datetime(2026, 12, 13, 10, 0)


def solicitud(estado=EstadoSolicitud.PENDIENTE):
    return Solicitud(1, 10, comprador_id=1, vendedor_id=2, kg=20, precio_kg=900, mensaje="", fecha=AHORA, estado=estado)


class PruebasSolicitud(unittest.TestCase):
    def test_total_es_kg_por_precio(self):
        self.assertEqual(solicitud().total, 18_000)

    def test_flujo_completo_de_estados(self):
        s = solicitud()
        s.aceptar()
        s.confirmar_entrega(AHORA)
        self.assertIs(s.estado, EstadoSolicitud.COMPLETADA)

    def test_no_se_confirma_una_solicitud_pendiente(self):
        with self.assertRaises(ErrorNegocio):
            solicitud().confirmar_entrega(AHORA)

    def test_no_se_acepta_una_solicitud_rechazada(self):
        s = solicitud()
        s.rechazar()
        with self.assertRaises(ErrorNegocio):
            s.aceptar()

    def test_contraparte(self):
        s = solicitud()
        self.assertEqual((s.contraparte_de(1), s.contraparte_de(2)), (2, 1))


class PruebasPublicacion(unittest.TestCase):
    def setUp(self):
        self.p = Publicacion(1, 2, Material.PET, "Botellas PET", 120, 900, EstadoMaterial.LIMPIO,
                             "Suba", "", AHORA)

    def test_descontar_no_baja_de_cero(self):
        self.p.descontar(500)
        self.assertEqual(self.p.kg, 0)
        self.assertFalse(self.p.esta_visible())

    def test_en_revision_no_es_visible(self):
        self.p.enviar_a_revision()
        self.assertFalse(self.p.esta_visible())

    def test_donacion(self):
        self.p.precio_kg = 0
        self.assertTrue(self.p.es_donacion)


class PruebasValoresYLocalidades(unittest.TestCase):
    def test_distancia_teusaquillo_suba(self):
        c = CatalogoLocalidades()
        self.assertAlmostEqual(c.obtener("Teusaquillo").distancia_a(c.obtener("Suba")), 11.38, places=2)

    def test_localidad_inexistente(self):
        with self.assertRaises(ErrorValidacion):
            CatalogoLocalidades().obtener("Soacha")

    def test_valoracion_fuera_de_rango(self):
        with self.assertRaises(ErrorValidacion):
            Valoracion(None, 1, 6)

    def test_reputacion(self):
        r = Reputacion.de([Valoracion(None, 1, 5), Valoracion(None, 1, 4)])
        self.assertEqual((r.promedio, r.cantidad, r.estrellas_texto()), (4.5, 2, "★★★★☆"))

    def test_material_desde_etiqueta(self):
        self.assertIs(Material.desde_etiqueta("Vidrio"), Material.VIDRIO)


class PruebasCifrado(unittest.TestCase):
    def test_la_contrasena_no_se_guarda_en_texto_plano(self):
        c = CifradorContrasenas(1_000)
        guardado = c.cifrar("reciclo123")
        self.assertNotIn("reciclo123", guardado)
        self.assertTrue(c.verificar("reciclo123", guardado))
        self.assertFalse(c.verificar("otra", guardado))

    def test_misma_clave_distinta_sal(self):
        c = CifradorContrasenas(1_000)
        self.assertNotEqual(c.cifrar("reciclo123"), c.cifrar("reciclo123"))


if __name__ == "__main__":
    unittest.main()
