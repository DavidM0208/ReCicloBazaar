"""Cifrado de contraseñas con PBKDF2-SHA256 (librería estándar de Python).

El prototipo en JavaScript guardaba la contraseña en texto plano; esta versión
cumple el criterio CA8 de la Actividad 2 (cifrado de datos).
"""
import hashlib
import hmac
import secrets


class CifradorContrasenas:
    ALGORITMO = "pbkdf2_sha256"

    def __init__(self, iteraciones: int = 120_000):
        self.iteraciones = iteraciones

    def cifrar(self, contrasena: str) -> str:
        sal = secrets.token_hex(16)
        resumen = self._derivar(contrasena, sal, self.iteraciones)
        return f"{self.ALGORITMO}${self.iteraciones}${sal}${resumen}"

    def verificar(self, contrasena: str, guardado: str) -> bool:
        try:
            algoritmo, iteraciones, sal, resumen = guardado.split("$")
        except ValueError:
            return False
        if algoritmo != self.ALGORITMO:
            return False
        calculado = self._derivar(contrasena, sal, int(iteraciones))
        return hmac.compare_digest(calculado, resumen)  # comparación en tiempo constante

    @staticmethod
    def _derivar(contrasena: str, sal: str, iteraciones: int) -> str:
        return hashlib.pbkdf2_hmac("sha256", contrasena.encode(), sal.encode(), iteraciones).hex()
