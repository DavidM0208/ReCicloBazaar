"""Pruebas de la API (basadas en los casos de prueba de las historias de usuario)."""
from django.core.management import call_command
from rest_framework.test import APITestCase

from .models import Localidad, Publicacion


class ApiReciclobazaarTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", verbosity=0)

    def ingresar(self, correo="demo@reciclobazaar.co"):
        r = self.client.post("/api/auth/ingreso/", {"correo": correo, "contrasena": "reciclo123"})
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {r.data['token']}")
        return r

    def test_registro_valido_y_correo_duplicado(self):  # HU-01
        datos = {"nombre": "Sergio Cifuentes", "correo": "sergio@correo.co", "contrasena": "clave2026",
                 "tipo": "reciclador", "localidad": Localidad.objects.get(nombre="Engativá").id,
                 "acepta_datos": True}
        r = self.client.post("/api/auth/registro/", datos)
        self.assertEqual(r.status_code, 201)
        self.assertIn("token", r.data)
        r = self.client.post("/api/auth/registro/", datos)
        self.assertEqual(r.status_code, 400)
        self.assertIn("correo", r.data)

    def test_registro_exige_aceptar_datos(self):  # HU-01
        r = self.client.post("/api/auth/registro/", {"nombre": "X", "correo": "x@x.co", "contrasena": "clave2026",
                                                     "tipo": "hogar", "localidad": 1, "acepta_datos": False})
        self.assertEqual(r.status_code, 400)
        self.assertIn("acepta_datos", r.data)

    def test_ingreso_incorrecto(self):  # HU-02
        r = self.client.post("/api/auth/ingreso/", {"correo": "demo@reciclobazaar.co", "contrasena": "malaclave"})
        self.assertEqual(r.status_code, 400)

    def test_publicar_requiere_sesion(self):  # HU-02 / HU-03
        r = self.client.post("/api/publicaciones/", {})
        self.assertEqual(r.status_code, 401)

    def test_publicar_material(self):  # HU-03
        self.ingresar()
        r = self.client.post("/api/publicaciones/", {"titulo": "Revistas viejas", "material": "papel",
                                                     "estado": "limpio", "cantidad_kg": "12", "precio_kg": 200,
                                                     "localidad": Localidad.objects.get(nombre="Teusaquillo").id})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["vendedor"], "Laura Gómez")

    def test_buscar_y_ordenar_por_cercania(self):  # HU-04
        r = self.client.get("/api/publicaciones/", {"q": "latas"})
        self.assertEqual([p["titulo"] for p in r.data], ["Latas de aluminio prensadas"])
        teusaquillo = Localidad.objects.get(nombre="Teusaquillo").id
        r = self.client.get("/api/publicaciones/", {"desde": teusaquillo, "orden": "cercania"})
        distancias = [p["distancia_km"] for p in r.data]
        self.assertEqual(distancias, sorted(distancias))

    def test_solicitud_y_flujo_completo(self):  # HU-06 y HU-09
        pet = Publicacion.objects.get(titulo="Botellas PET compactadas")
        self.ingresar()
        r = self.client.post("/api/solicitudes/", {"publicacion": pet.id, "cantidad_kg": "500"})
        self.assertEqual(r.status_code, 400)  # supera lo disponible
        r = self.client.post("/api/solicitudes/", {"publicacion": pet.id, "cantidad_kg": "20", "mensaje": "Hola"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["total_estimado"], 18000)
        sid = r.data["id"]
        self.assertEqual(self.client.post(f"/api/solicitudes/{sid}/aceptar/").status_code, 403)
        self.ingresar("suba@reciclobazaar.co")
        self.assertEqual(self.client.post(f"/api/solicitudes/{sid}/aceptar/").data["estado"], "aceptada")
        self.ingresar()
        self.assertEqual(self.client.post(f"/api/solicitudes/{sid}/confirmar_entrega/").data["estado"], "entregada")
        pet.refresh_from_db()
        self.assertEqual(pet.cantidad_kg, 100)

    def test_no_solicitar_publicacion_propia(self):  # HU-06
        propia = Publicacion.objects.get(titulo="Cajas de cartón de trasteo")
        self.ingresar()
        r = self.client.post("/api/solicitudes/", {"publicacion": propia.id, "cantidad_kg": "1"})
        self.assertEqual(r.status_code, 400)

    def test_swagger_disponible(self):
        self.assertEqual(self.client.get("/api/schema/").status_code, 200)
        self.assertEqual(self.client.get("/api/docs/").status_code, 200)
