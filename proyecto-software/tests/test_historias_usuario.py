"""Los 36 casos de prueba de las historias de usuario HU-01 a HU-09, automatizados.

Cada método se llama como el caso del documento "ReCicloBazaar – Prototipo e
Historias de Usuario" (Actividad 4), de modo que el informe de pruebas se puede
comparar fila por fila con la tabla de casos.
"""
import unittest

from reciclobazaar.dominio import ErrorAutenticacion, ErrorNegocio, ErrorValidacion, EstadoSolicitud
from reciclobazaar.servicios import ArchivoFoto, FiltroBusqueda

from utilidades import PNG_1x1, PruebaConPlataforma

ASORECICLA = "asorecicla@correo.co"
LAPIZ = "lapiz@correo.co"


class HU01RegistroDeUsuario(PruebaConPlataforma):
    def test_CP_01_1_registro_valido_inicia_sesion(self):
        r = self.cliente.post("/registro", {"nombre": "Sergio Cifuentes", "email": "sergio@correo.co",
                                            "contrasena": "clave2026", "tipo": "Reciclador de oficio",
                                            "localidad": "Engativá", "acepta": "si"})
        _, _, html = self.cliente.seguir(r)
        self.assertIn('id="user-chip">Sergio Cifuentes<', html)
        self.assertIsNotNone(self.usuario("sergio@correo.co"))

    def test_CP_01_2_correo_duplicado(self):
        with self.assertRaises(ErrorValidacion) as ctx:
            self.p.cuentas.registrar("Otra", "demo@reciclobazaar.co", "clave2026", "Hogar", "Suba", True)
        self.assertIn("Ese correo ya tiene una cuenta. Ingresa o usa otro correo.", ctx.exception.mensajes)

    def test_CP_01_3_campos_invalidos_listan_seis_errores(self):
        with self.assertRaises(ErrorValidacion) as ctx:
            self.p.cuentas.registrar("", "correo-malo", "123", "", "", False)
        self.assertEqual(len(ctx.exception.mensajes), 6)
        self.assertEqual(len(self.p.repos["usuarios"].todos()), 5)  # no se creó la cuenta


class HU02InicioDeSesionYPerfil(PruebaConPlataforma):
    def test_CP_02_1_clave_incorrecta(self):
        with self.assertRaisesRegex(ErrorAutenticacion, "Correo o contraseña incorrectos"):
            self.p.cuentas.ingresar("demo@reciclobazaar.co", "malaclave")

    def test_CP_02_2_ingreso_correcto_muestra_nombre(self):
        _, _, html = self.cliente.seguir(self.cliente.ingresar())
        self.assertIn('id="user-chip">Laura Gómez<', html)

    def test_CP_02_3_seccion_privada_redirige_a_ingresar(self):
        estado, cabeceras, _ = self.cliente.get("/publicar")
        self.assertEqual(estado, 303)
        self.assertTrue(cabeceras["Location"].startswith("/ingresar"))

    def test_CP_02_4_cambios_de_perfil_persisten(self):
        laura = self.usuario()
        self.p.cuentas.actualizar_perfil(laura.id, "Laura Gómez R.", "Hogar", "Chapinero")
        recargada = self.p.cuentas.obtener(laura.id)  # se lee de nuevo de la base de datos
        self.assertEqual((recargada.nombre, recargada.localidad), ("Laura Gómez R.", "Chapinero"))


class HU03PublicarMaterial(PruebaConPlataforma):
    def setUp(self):
        super().setUp()
        self.laura = self.usuario()

    def test_CP_03_1_formulario_vacio_cinco_mensajes(self):
        with self.assertRaises(ErrorValidacion) as ctx:
            self.p.publicaciones.publicar(self.laura, "", "", "", "0", "", "Teusaquillo", "")
        self.assertEqual(len(ctx.exception.mensajes), 5)

    def test_CP_03_2_cuatro_fotos(self):
        fotos = [ArchivoFoto(f"f{i}.png", "image/png", PNG_1x1) for i in range(4)]
        with self.assertRaises(ErrorValidacion) as ctx:
            self.p.publicaciones.publicar(self.laura, "Cartón", "Limpio y clasificado", "Cajas de cartón de trasteo",
                                          "18", "300", "Teusaquillo", "", fotos)
        self.assertEqual(ctx.exception.mensajes, ["Puedes adjuntar máximo 3 fotos."])

    def test_CP_03_3_publicar_abre_detalle_con_foto(self):
        self.cliente.ingresar()
        r = self.cliente.post_multipart("/publicar", {
            "material": "Cartón", "estado": "Limpio y clasificado", "titulo": "Cajas de cartón de trasteo",
            "kg": "18", "precio": "300", "localidad": "Teusaquillo", "descripcion": ""},
            [("fotos", ("caja.png", "image/png", PNG_1x1))])
        self.assertRegex(r[1]["Location"], r"^/material/\d+$")
        _, _, html = self.cliente.seguir(r)
        self.assertIn("Cajas de cartón de trasteo", html)
        self.assertEqual(html.count('alt="Foto del material"'), 1)

    def test_CP_03_4_aparece_en_explorar_y_mis_publicaciones(self):
        pub = self.p.publicaciones.publicar(self.laura, "Cartón", "Limpio y clasificado",
                                            "Cajas de cartón de trasteo", "18", "300", "Teusaquillo", "")
        self.assertEqual(len(self.titulos_en_explorar()), 10)
        self.assertIn(pub.id, [p.id for p in self.p.publicaciones.de_vendedor(self.laura.id)])


class HU04BuscarFiltrarOrdenar(PruebaConPlataforma):
    def test_CP_04_1_buscar_latas(self):
        self.assertEqual(self.titulos_en_explorar(texto="latas"), ["Latas de aluminio prensadas"])

    def test_CP_04_2_filtrar_carton(self):
        self.p.publicaciones.publicar(self.usuario(), "Cartón", "Limpio y clasificado",
                                      "Cajas de cartón de trasteo", "18", "300", "Teusaquillo", "")
        r = self.p.publicaciones.buscar(FiltroBusqueda(material="Cartón"))
        self.assertEqual(len(r), 3)
        self.assertTrue(all(x.publicacion.material.etiqueta == "Cartón" for x in r))

    def test_CP_04_3_orden_por_cercania_desde_teusaquillo(self):
        self.p.publicaciones.publicar(self.usuario(), "Cartón", "Limpio y clasificado",
                                      "Cajas de cartón de trasteo", "18", "300", "Teusaquillo", "")
        distancias = [round(r.distancia_km, 1) for r in
                      self.p.publicaciones.buscar(FiltroBusqueda(orden="cercania"), self.usuario())]
        self.assertEqual(distancias, sorted(distancias))
        self.assertEqual(distancias[:5], [0.0, 0.0, 6.1, 6.1, 10.2])
        self.assertEqual(distancias[-1], 12.0)

    def test_CP_04_4_sin_resultados_muestra_sugerencia(self):
        _, _, html = self.cliente.get("/explorar?localidad=Usme")
        self.assertIn("No hay materiales con esos filtros. Prueba con otra localidad o quita el precio máximo.", html)

    def test_CP_04_5_mapa_un_pin_por_publicacion(self):
        _, _, html = self.cliente.get("/explorar?material=Pl%C3%A1stico+PET&vista=mapa")
        self.assertEqual(html.count('class="pin"'), 2)


class HU05DetalleYReporte(PruebaConPlataforma):
    def test_CP_05_1_detalle_con_vendedor_y_distancia(self):
        latas = self.publicacion("Latas de aluminio prensadas")
        self.cliente.ingresar()
        _, _, html = self.cliente.get(f"/material/{latas.id}")
        texto = self.texto(html)
        self.assertIn("Asorecicla Suba", texto)
        self.assertIn("11,4 km desde Teusaquillo", texto)
        self.assertIn('class="map"', html)

    def test_CP_05_2_reporte_sin_motivo(self):
        latas = self.publicacion("Latas de aluminio prensadas")
        with self.assertRaises(ErrorValidacion) as ctx:
            self.p.publicaciones.reportar(self.usuario(), latas.id, "")
        self.assertEqual(ctx.exception.mensajes, ["Selecciona el motivo del reporte."])

    def test_CP_05_3_reporte_confirmado_y_no_repetible(self):
        latas = self.publicacion("Latas de aluminio prensadas")
        self.cliente.ingresar()
        _, _, html = self.cliente.seguir(self.cliente.post(f"/material/{latas.id}/reportar",
                                                           {"motivo": "Información falsa o engañosa"}))
        self.assertIn("Recibimos tu reporte. Moderación lo revisará.", html)
        with self.assertRaises(ErrorNegocio):
            self.p.publicaciones.reportar(self.usuario(), latas.id, "Contenido ofensivo")

    def test_CP_05_4_tres_reportes_ocultan_la_publicacion(self):
        envases = self.publicacion("Envases PET de colores")  # de Papelería El Lápiz
        for correo in ("demo@reciclobazaar.co", "carlos@tienda.co", ASORECICLA):
            self.p.publicaciones.reportar(self.usuario(correo), envases.id, "Información falsa o engañosa")
        self.assertNotIn("Envases PET de colores", self.titulos_en_explorar())
        avisos = [n.texto for n in self.p.notificaciones.de_usuario(self.usuario(LAPIZ).id)]
        self.assertTrue(any("quedó oculta por reportes" in t for t in avisos))


class HU06SolicitarMaterial(PruebaConPlataforma):
    def setUp(self):
        super().setUp()
        self.pet = self.publicacion("Botellas PET compactadas")

    def test_CP_06_1_cantidad_mayor_a_la_disponible(self):
        with self.assertRaises(ErrorValidacion) as ctx:
            self.p.solicitudes.solicitar(self.usuario(), self.pet.id, "500", "")
        self.assertEqual(ctx.exception.mensajes, ["Solo hay 120 kg disponibles. Reduce la cantidad."])

    def test_CP_06_2_total_estimado(self):
        self.assertEqual(self.p.solicitudes.total_estimado(self.pet, 20), "Total estimado: $18.000 COP")

    def test_CP_06_3_solicitud_enviada_queda_pendiente(self):
        self.p.respuesta_demo.retraso = 60  # que el vendedor de ejemplo no responda todavía
        sol = self.p.solicitudes.solicitar(self.usuario(), self.pet.id, "20", "Paso el viernes.")
        enviadas = self.p.solicitudes.enviadas(self.usuario().id)
        self.assertEqual([s.id for s in enviadas], [sol.id])
        self.assertIs(enviadas[0].estado, EstadoSolicitud.PENDIENTE)

    def test_CP_06_4_el_vendedor_responde(self):
        sol = self.p.solicitudes.solicitar(self.usuario(), self.pet.id, "20", "Paso el viernes.")
        self.assertIs(self.p.solicitudes.obtener(sol.id).estado, EstadoSolicitud.ACEPTADA)

    def test_CP_06_5_publicacion_propia_sin_formulario(self):
        periodicos = self.publicacion("Periódicos y revistas")  # es de Laura
        self.cliente.ingresar()
        _, _, html = self.cliente.get(f"/material/{periodicos.id}")
        self.assertIn("Esta es tu publicación. Las solicitudes llegan a la sección Solicitudes.", html)
        self.assertNotIn("/solicitar", html)
        with self.assertRaises(ErrorNegocio):
            self.p.solicitudes.solicitar(self.usuario(), periodicos.id, "1", "")


class HU07Notificaciones(PruebaConPlataforma):
    def setUp(self):
        super().setUp()
        self.pet = self.publicacion("Botellas PET compactadas")
        self.p.solicitudes.solicitar(self.usuario(), self.pet.id, "20", "")

    def test_CP_07_1_contador_en_el_menu(self):
        self.cliente.ingresar()
        _, _, html = self.cliente.get("/explorar")
        self.assertIn('<span class="badge" id="notif-count">3</span>', html)

    def test_CP_07_2_aviso_de_aceptacion_al_comprador(self):
        textos = [n.texto for n in self.p.notificaciones.de_usuario(self.usuario().id)]
        self.assertTrue(any(t.startswith("Asorecicla Suba aceptó tu solicitud") for t in textos))

    def test_CP_07_3_aviso_de_solicitud_al_vendedor(self):
        textos = [n.texto for n in self.p.notificaciones.de_usuario(self.usuario(ASORECICLA).id)]
        self.assertIn('Laura Gómez solicitó 20 kg de "Botellas PET compactadas".', textos)

    def test_CP_07_4_marcar_todas_como_leidas(self):
        self.cliente.ingresar()
        _, _, html = self.cliente.seguir(self.cliente.post("/notificaciones/leidas", {}))
        self.assertNotIn('id="notif-count"', html)
        self.assertEqual(self.p.notificaciones.no_leidas(self.usuario().id), 0)


class HU08Valoraciones(PruebaConPlataforma):
    def setUp(self):
        super().setUp()
        latas = self.publicacion("Latas de aluminio prensadas")
        self.tx = next(s for s in self.p.repos["solicitudes"].todos() if s.publicacion_id == latas.id)
        self.asorecicla = self.usuario(ASORECICLA)

    def test_CP_08_1_sin_estrellas(self):
        with self.assertRaises(ErrorValidacion) as ctx:
            self.p.valoraciones.valorar(self.usuario(), self.tx.id, "")
        self.assertEqual(ctx.exception.mensajes, ["Selecciona de 1 a 5 estrellas."])

    def test_CP_08_2_promedio_actualizado(self):
        antes = self.p.publicaciones.reputacion(self.asorecicla.id)
        self.p.valoraciones.valorar(self.usuario(), self.tx.id, 4)
        despues = self.p.publicaciones.reputacion(self.asorecicla.id)
        self.assertEqual((antes.cantidad, despues.cantidad), (3, 4))
        self.assertAlmostEqual(despues.promedio, 4.5)

    def test_CP_08_3_no_se_valora_dos_veces(self):
        self.cliente.ingresar()
        self.cliente.post(f"/historial/{self.tx.id}/valorar", {"estrellas": "4"})
        _, _, html = self.cliente.get("/historial")
        self.assertNotIn(f"/historial?valorar={self.tx.id}", html)
        with self.assertRaises(ErrorNegocio):
            self.p.valoraciones.valorar(self.usuario(), self.tx.id, 5)

    def test_CP_08_4_el_vendedor_valora_a_la_compradora(self):
        self.cliente.ingresar(ASORECICLA, "suba12345")
        _, _, html = self.cliente.get("/historial")
        self.assertIn("Valorar comprador", html)
        self.cliente.post(f"/historial/{self.tx.id}/valorar", {"estrellas": "5"})
        rep = self.p.publicaciones.reputacion(self.usuario().id)
        self.assertEqual((rep.cantidad, rep.promedio), (1, 5.0))


class HU09Historial(PruebaConPlataforma):
    def setUp(self):
        super().setUp()
        self.pet = self.publicacion("Botellas PET compactadas")
        sol = self.p.solicitudes.solicitar(self.usuario(), self.pet.id, "20", "")
        self.p.solicitudes.confirmar_entrega(self.usuario().id, sol.id)
        self.resumen = self.p.solicitudes.historial(self.usuario().id)

    def test_CP_09_1_la_entrega_aparece_en_el_historial(self):
        self.assertEqual(self.resumen.transacciones, 3)
        self.assertIn("Botellas PET compactadas", [f.publicacion.titulo for f in self.resumen.filas])

    def test_CP_09_2_total_de_kg(self):
        self.assertEqual(self.resumen.kg_recuperados, 35)  # 10 + 5 + 20

    def test_CP_09_3_se_descuenta_lo_disponible(self):
        self.assertEqual(self.p.publicaciones.obtener(self.pet.id).kg, 100)  # 120 - 20


if __name__ == "__main__":
    unittest.main()
