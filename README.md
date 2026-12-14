# ReCicloBazaar

Marketplace web de materiales reciclables para Bogotá: hogares, tiendas, comercios y recicladores de oficio publican, buscan y acuerdan la entrega de cartón, plástico PET, tapas, vidrio, aluminio y papel.

Proyecto de la asignatura **Electiva - Desarrollo de Aplicaciones Web**, Corporación Universitaria Iberoamericana.
Equipo: Angie Vanessa Mendieta Reyes y Sergio David Cifuentes Ramos.

## Tecnologías

| Capa | Tecnología |
|---|---|
| Back-end | Python, Django, Django REST Framework, autenticación por token |
| Documentación de la API | OpenAPI 3 con drf-spectacular y Swagger UI |
| Base de datos | SQLite en desarrollo, PostgreSQL en producción |
| Front-end | React 18 con Vite, Hooks, Context API, Axios y React Router |
| Despliegue | Render (API + PostgreSQL) y Netlify (front-end) |

## Estructura

```
backend/    API REST en Django (app "mercado": modelos, serializadores, vistas, pruebas)
frontend/   Aplicación React (páginas, componentes, contextos y cliente Axios)
docs/       Documento de la Actividad 4 (Word, normas APA 7)
proyecto-software/  Prototipo en Python orientado a objetos y manual técnico (Proyecto de Software)
```

La carpeta `proyecto-software/` tiene su propio [README](proyecto-software/README.md): se ejecuta con
`python -m reciclobazaar` y no necesita librerías externas.

## Ejecutar en local

Back-end (http://localhost:8000):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_demo      # localidades de Bogotá y datos de ejemplo
python manage.py runserver
```

- Swagger UI: http://localhost:8000/api/docs/
- Esquema OpenAPI: http://localhost:8000/api/schema/
- Pruebas: `python manage.py test mercado`

Front-end (http://localhost:5173):

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Cuenta de prueba: `demo@reciclobazaar.co` / `reciclo123`.

## Endpoints principales

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/auth/registro/` | Crear cuenta (devuelve token) |
| POST | `/api/auth/ingreso/` | Iniciar sesión |
| GET | `/api/auth/yo/` | Usuario autenticado |
| GET | `/api/localidades/` | Localidades de Bogotá |
| GET, POST | `/api/publicaciones/` | Listar con filtros (`q`, `material`, `localidad`, `precio_max`, `desde`, `orden=cercania`) y publicar |
| GET, PUT, PATCH, DELETE | `/api/publicaciones/{id}/` | Detalle y edición (solo el vendedor) |
| GET, POST | `/api/solicitudes/` | Solicitudes enviadas o recibidas (`rol`) |
| POST | `/api/solicitudes/{id}/aceptar/`, `rechazar/`, `confirmar_entrega/` | Cambiar el estado |

## Convenciones del repositorio

- Ramas por integrante (`feature/angie-...`, `feature/sergio-...`) que se integran a `master` con merge.
- Al clonar, activar el hook de mensajes de commit: `git config core.hooksPath .githooks`.
- La versión anterior del proyecto (Laravel) se conserva en la etiqueta `laravel-version-anterior`.
