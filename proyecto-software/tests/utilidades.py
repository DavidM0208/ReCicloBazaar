"""Herramientas comunes de las pruebas: plataforma limpia y cliente HTTP en memoria."""
import io
import re
import tempfile
import unittest
from http.cookies import SimpleCookie
from urllib.parse import urlencode

from reciclobazaar.datos_demo import CONTRASENA_DEMO, CORREO_DEMO
from reciclobazaar.servicios import FiltroBusqueda, Plataforma
from reciclobazaar.web.app import AplicacionWeb

PNG_1x1 = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                        "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")


class ClienteWSGI:
    """Simula un navegador: envía peticiones a la aplicación y guarda la cookie de sesión."""

    def __init__(self, app):
        self.app = app
        self.cookie = ""

    def _pedir(self, metodo, ruta, cuerpo=b"", tipo=""):
        ruta = ruta.split("#")[0]  # el navegador no envía el fragmento
        ruta, _, query = ruta.partition("?")
        entorno = {"REQUEST_METHOD": metodo, "PATH_INFO": ruta, "QUERY_STRING": query,
                   "CONTENT_LENGTH": str(len(cuerpo)), "CONTENT_TYPE": tipo,
                   "wsgi.input": io.BytesIO(cuerpo), "HTTP_COOKIE": self.cookie}
        resultado = {}

        def iniciar(estado, cabeceras):
            resultado["estado"] = int(estado.split()[0])
            resultado["cabeceras"] = cabeceras

        cuerpo_resp = b"".join(self.app(entorno, iniciar)).decode("utf-8")
        for nombre, valor in resultado["cabeceras"]:
            if nombre == "Set-Cookie" and "Max-Age=0" not in valor:
                galleta = SimpleCookie(valor)
                self.cookie = "; ".join(f"{k}={m.value}" for k, m in galleta.items())
        return resultado["estado"], dict(resultado["cabeceras"]), cuerpo_resp

    def get(self, ruta):
        return self._pedir("GET", ruta)

    def post(self, ruta, datos):
        return self._pedir("POST", ruta, urlencode(datos).encode(), "application/x-www-form-urlencoded")

    def post_multipart(self, ruta, campos, archivos):
        limite = "----limiteReCicloBazaar"
        partes = []
        for k, v in campos.items():
            partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        for k, (nombre, tipo, contenido) in archivos:
            partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="{k}"; filename="{nombre}"\r\n'
                          f'Content-Type: {tipo}\r\n\r\n'.encode() + contenido + b"\r\n")
        cuerpo = b"".join(partes) + f"--{limite}--\r\n".encode()
        return self._pedir("POST", ruta, cuerpo, f"multipart/form-data; boundary={limite}")

    def seguir(self, respuesta):
        estado, cabeceras, _ = respuesta
        assert estado == 303, f"se esperaba una redirección y llegó {estado}"
        return self.get(cabeceras["Location"])

    def ingresar(self, email=CORREO_DEMO, contrasena=CONTRASENA_DEMO):
        return self.post("/ingresar", {"email": email, "contrasena": contrasena})


class PruebaConPlataforma(unittest.TestCase):
    """Cada prueba arranca con los datos de demostración recién cargados."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.p = Plataforma(":memory:", self._tmp.name, retraso_demo=0, iteraciones_cifrado=1_000)
        self.cliente = ClienteWSGI(AplicacionWeb(self.p))

    def tearDown(self):
        self.p.bd.cerrar()
        self._tmp.cleanup()

    # Atajos para encontrar los datos de ejemplo por nombre o título
    def usuario(self, email=CORREO_DEMO):
        return self.p.repos["usuarios"].por_email(email)

    def publicacion(self, titulo):
        return next(p for p in self.p.repos["publicaciones"].todos() if p.titulo == titulo)

    def titulos_en_explorar(self, **filtro):
        return [r.publicacion.titulo for r in self.p.publicaciones.buscar(FiltroBusqueda(**filtro))]

    @staticmethod
    def texto(html):
        """Quita las etiquetas para buscar texto visible."""
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
