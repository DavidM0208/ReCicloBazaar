# ReCicloBazaar en Python orientado a objetos

Transcripción a **Python 3** del prototipo funcional de ReCicloBazaar (Actividad 4 de Proyecto de Software, publicado en
<https://radiant-chaja-e4ae6d.netlify.app>). Implementa las nueve historias de usuario (HU-01 a HU-09) con clases, una base
de datos SQLite, contraseñas cifradas y una interfaz web que reproduce las pantallas del prototipo.

Proyecto de la asignatura **Proyecto de Software**, Corporación Universitaria Iberoamericana.
Equipo: Angie Vanessa Mendieta Reyes y Sergio David Cifuentes Ramos.

## Requisitos

Solo Python 3.10 o superior. No usa librerías externas: todo es de la librería estándar
(`sqlite3`, `wsgiref`, `hashlib`, `unittest`, `dataclasses`, `enum`, `abc`).

## Ejecutar

```bash
cd proyecto-software
python -m reciclobazaar            # http://127.0.0.1:8000
python -m reciclobazaar --puerto 8080 --bd mi_base.db
```

La primera vez se crea `reciclobazaar.db` con los datos de ejemplo del prototipo.
Cuenta de prueba: `demo@reciclobazaar.co` / `reciclo123`. El botón "Restablecer datos de demo" del pie de página vuelve
al escenario inicial.

## Pruebas

```bash
python -m unittest discover -s tests -v
```

- `tests/test_historias_usuario.py`: los **36 casos de prueba** de las historias de usuario, uno por método
  (`test_CP_01_1_...` a `test_CP_09_3_...`), con los mismos datos y resultados esperados del documento de la Actividad 4.
- `tests/test_dominio.py`: 15 pruebas unitarias de las clases del dominio y del cifrado.

## Estructura

```
reciclobazaar/
  dominio.py        Entidades y reglas del negocio (Usuario, Publicacion, Solicitud, Valoracion...)
  seguridad.py      Cifrado de contraseñas con PBKDF2-SHA256
  repositorios.py   Persistencia en SQLite con el patrón Repositorio
  servicios.py      Casos de uso HU-01 a HU-09, bus de eventos y fachada Plataforma
  datos_demo.py     Datos de ejemplo del prototipo
  __main__.py       Servidor web
  web/
    http.py         Petición, respuesta, sesiones (WSGI)
    plantillas.py   HTML de cada pantalla
    app.py          Enrutador y controladores
    estatico/       Hoja de estilos del prototipo
tests/              Pruebas automáticas
```

## Correspondencia con el prototipo en JavaScript

| Prototipo (JavaScript) | Versión orientada a objetos (Python) |
|---|---|
| Objeto global `S` en `localStorage` | Base de datos SQLite y clases `Repositorio*` |
| Contraseña en texto plano | `CifradorContrasenas` (PBKDF2 con sal) |
| Funciones `V.registro`, `V.explorar`... | `ServicioCuentas`, `ServicioPublicaciones`... y `Plantillas` |
| `filtered()` con `if` por orden | `FiltroBusqueda` y estrategias `OrdenRecientes`, `OrdenCercania`, `OrdenPrecio` |
| `notify()` llamado en cada función | `BusDeEventos` + `ServicioNotificaciones` (observador) |
| Cambios de estado sueltos (`t.estado = ...`) | Máquina de estados en `Solicitud.aceptar()`, `rechazar()`, `confirmar_entrega()` |
| `setTimeout` de 1,5 s de los vendedores de ejemplo | `RespuestaAutomaticaDemo` |
