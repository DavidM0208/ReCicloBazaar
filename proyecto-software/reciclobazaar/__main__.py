"""Punto de entrada: python -m reciclobazaar [--puerto 8000] [--bd reciclobazaar.db]"""
import argparse
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from .servicios import Plataforma
from .web.app import AplicacionWeb


class ServidorConHilos(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor de ReCicloBazaar")
    parser.add_argument("--puerto", type=int, default=8000)
    parser.add_argument("--bd", default="reciclobazaar.db", help="archivo SQLite (se crea si no existe)")
    parser.add_argument("--media", default="media", help="carpeta para las fotos subidas")
    args = parser.parse_args()
    app = AplicacionWeb(Plataforma(args.bd, args.media))
    with make_server("127.0.0.1", args.puerto, app, server_class=ServidorConHilos) as servidor:
        print(f"ReCicloBazaar en http://127.0.0.1:{args.puerto}  (Ctrl+C para detener)")
        print("Cuenta de prueba: demo@reciclobazaar.co / reciclo123")
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            print("\nServidor detenido.")


if __name__ == "__main__":
    main()
