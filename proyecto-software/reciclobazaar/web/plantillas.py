"""Generación del HTML de las pantallas (equivalente a las vistas V.* del prototipo en JavaScript).

Todo texto que viene del usuario pasa por escape() para evitar inyección de HTML.
"""
from __future__ import annotations

from html import escape
from urllib.parse import urlencode

from ..dominio import (CatalogoLocalidades, EstadoMaterial, EstadoSolicitud, Material, Publicacion,
                       Reporte, Reputacion, TipoUsuario, Usuario)
from ..servicios import ESTRATEGIAS_ORDEN, FiltroBusqueda, ResultadoBusqueda, formato_cop, formato_kg

MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic")


def e(texto) -> str:
    return escape(str(texto), quote=True)


def fecha(d) -> str:
    return f"{d.day} {MESES[d.month - 1]} {d.year}"


def opciones(valores, seleccion="", vacia: str | None = "Selecciona…") -> str:
    html = f'<option value="">{vacia}</option>' if vacia is not None else ""
    return html + "".join(f'<option {"selected" if v == seleccion else ""}>{e(v)}</option>' for v in valores)


def clase_estado_material(estado: EstadoMaterial) -> str:
    return {EstadoMaterial.LIMPIO: "ok", EstadoMaterial.MIXTO: "warn"}.get(estado, "bad")


def precio(p: Publicacion) -> str:
    return "Donación" if p.es_donacion else f"{formato_cop(p.precio_kg)} <small>/ kg</small>"


def errores(mensajes: list[str]) -> str:
    return '<div class="err" role="alert">' + "<br>".join(e(m) for m in mensajes) + "</div>" if mensajes else ""


class Plantillas:
    def __init__(self, localidades: CatalogoLocalidades):
        self.localidades = localidades

    # ------------------------------------------------------------- esqueleto
    def pagina(self, titulo: str, contenido: str, usuario: Usuario | None, seccion: str,
               no_leidas: int = 0, pendientes: int = 0, avisos: list[str] | None = None) -> str:
        def enlace(ruta, texto, extra=""):
            on = "on" if seccion == ruta else ""
            return f'<a href="/{ruta}" class="{on}">{texto}{extra}</a>'

        insignia = lambda n, id_="": f'<span class="badge" {id_}>{n}</span>' if n else ""
        if usuario:
            nav = (enlace("explorar", "Explorar") + enlace("publicar", "Publicar")
                   + enlace("solicitudes", "Solicitudes", insignia(pendientes))
                   + enlace("historial", "Historial")
                   + enlace("notificaciones", "Notificaciones", insignia(no_leidas, 'id="notif-count"'))
                   + enlace("perfil", "Mi perfil")
                   + f'<span class="pill" id="user-chip">{e(usuario.nombre)}</span>'
                   + '<form method="post" action="/salir"><button class="btn ghost sm">Salir</button></form>')
        else:
            nav = (enlace("explorar", "Explorar") + enlace("ingresar", "Ingresar")
                   + '<a href="/registro" class="btn sm" style="color:var(--primary-fg)">Crear cuenta</a>')
        toast = "".join(f'<div class="toast" role="status">{e(a)}</div>' for a in (avisos or [])[-1:])
        return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)} · ReCicloBazaar</title>
<link rel="stylesheet" href="/estatico/estilos.css">
<style>nav.main form{{display:inline}} .price small{{font-size:13px;color:var(--muted)}}</style>
</head><body>
<header class="top"><div class="wrap bar">
  <a class="brand" href="/explorar"><i aria-hidden="true"><b style="background:#F4F4F0;border:1px solid #9AA"></b><b style="background:#2E7D4F"></b><b style="background:#222"></b></i>ReCicloBazaar</a>
  <nav class="main" id="nav">{nav}</nav>
</div></header>
<main class="wrap" id="app">{contenido}</main>
<footer class="wrap">Prototipo académico en Python · Proyecto de Software · Corporación Universitaria Iberoamericana ·
<form method="post" action="/restablecer" style="display:inline"><button class="btn ghost sm">Restablecer datos de demo</button></form></footer>
{toast}
<script>setTimeout(()=>document.querySelectorAll('.toast').forEach(t=>t.hidden=true),3200)</script>
</body></html>"""

    # ------------------------------------------------------------ HU-01, HU-02
    def registro(self, datos: dict, mensajes: list[str]) -> str:
        g = lambda k: e(datos.get(k, ""))
        return f"""<div class="panel" style="max-width:620px">
  <h1>Crear cuenta</h1><p class="sub">Regístrate para publicar materiales o solicitarlos a otros usuarios de Bogotá.</p>
  <form class="form" method="post" action="/registro" novalidate style="margin-top:16px">
    <label>Nombre o razón social<input name="nombre" value="{g('nombre')}" autocomplete="name"></label>
    <div class="two">
      <label>Correo electrónico<input name="email" type="email" value="{g('email')}" autocomplete="email"></label>
      <label>Contraseña (mínimo 8 caracteres)<input name="contrasena" type="password" autocomplete="new-password"></label>
    </div>
    <div class="two">
      <label>Tipo de usuario<select name="tipo">{opciones([t.value for t in TipoUsuario], datos.get('tipo', ''))}</select></label>
      <label>Localidad<select name="localidad">{opciones(self.localidades.nombres(), datos.get('localidad', ''))}</select></label>
    </div>
    <label style="flex-direction:row;align-items:center;gap:8px;font-weight:400"><input type="checkbox" name="acepta" value="si" style="width:auto"> Acepto la <a href="/privacidad">política de tratamiento de datos</a> (Ley 1581 de 2012)</label>
    {errores(mensajes)}
    <div class="row"><button class="btn" type="submit">Crear cuenta</button><a href="/ingresar">Ya tengo cuenta</a></div>
  </form></div>"""

    def ingresar(self, email: str, mensaje: str, siguiente: str) -> str:
        return f"""<div class="panel" style="max-width:460px">
  <h1>Ingresar</h1><p class="sub">Accede con tu correo y contraseña.</p>
  <form class="form" method="post" action="/ingresar" novalidate style="margin-top:16px">
    <input type="hidden" name="siguiente" value="{e(siguiente)}">
    <label>Correo electrónico<input name="email" type="email" value="{e(email)}" autocomplete="username"></label>
    <label>Contraseña<input name="contrasena" type="password" autocomplete="current-password"></label>
    {errores([mensaje] if mensaje else [])}
    <div class="row"><button class="btn" type="submit">Ingresar</button><a href="/registro">Crear cuenta</a></div>
    <div class="demo">Cuenta de prueba: <code>demo@reciclobazaar.co</code> · contraseña <code>reciclo123</code></div>
  </form></div>"""

    def perfil(self, u: Usuario, rep: Reputacion, mensajes: list[str]) -> str:
        texto_rep = f"{rep.promedio:.1f} de 5 ({rep.cantidad})".replace(".", ",") if rep.cantidad else "sin valoraciones aún"
        return f"""<div class="panel" style="max-width:620px">
  <h1>Mi perfil</h1><p class="sub">Tu reputación: <span class="star-static">{rep.estrellas_texto()}</span> {texto_rep}</p>
  <form class="form" method="post" action="/perfil" novalidate style="margin-top:16px">
    <label>Correo electrónico<input value="{e(u.email)}" disabled></label>
    <label>Nombre o razón social<input name="nombre" value="{e(u.nombre)}"></label>
    <div class="two">
      <label>Tipo de usuario<select name="tipo">{opciones([t.value for t in TipoUsuario], u.tipo.value, None)}</select></label>
      <label>Localidad<select name="localidad">{opciones(self.localidades.nombres(), u.localidad, None)}</select></label>
    </div>
    <label>Nueva contraseña (opcional, mínimo 8)<input name="contrasena" type="password" autocomplete="new-password"></label>
    {errores(mensajes)}
    <div class="row"><button class="btn" type="submit">Guardar cambios</button></div>
  </form></div>"""

    @staticmethod
    def privacidad() -> str:
        return """<div class="panel" style="max-width:720px"><h1>Política de tratamiento de datos</h1>
  <p class="sub">Versión del prototipo académico, conforme a la Ley 1581 de 2012 y el Decreto 1377 de 2013.</p>
  <p>ReCicloBazaar recoge tu nombre, correo, tipo de usuario y localidad para mostrar tus publicaciones, conectar compradores y vendedores y calcular distancias aproximadas. No mostramos tu dirección exacta en las publicaciones; solo la compartes al aceptar una solicitud.</p>
  <p>Las contraseñas se guardan cifradas con PBKDF2. Puedes consultar y actualizar tus datos desde Mi perfil. No vendemos ni cedemos tus datos a terceros.</p>
  <a class="btn ghost" href="/registro">Volver al registro</a></div>"""

    # ------------------------------------------------------------------ HU-04
    def mapa(self, publicaciones: list[Publicacion], origen: str) -> str:
        locs = "".join(f'<circle cx="{l.x}" cy="{l.y}" r=".8" fill="var(--map-road)"/>'
                       f'<text x="{l.x + 1.4}" y="{l.y + 1}">{e(l.nombre)}</text>' for l in self.localidades.todas())
        conteo: dict[str, int] = {}
        pines = []
        for p in publicaciones:
            l = self.localidades.obtener(p.localidad)
            j = conteo.get(p.localidad, 0) * 1.8
            conteo[p.localidad] = conteo.get(p.localidad, 0) + 1
            pines.append(f'<a href="/material/{p.id}"><circle class="pin" cx="{l.x + j}" cy="{l.y - j / 2}" r="2.4" '
                         f'fill="{p.material.color}" stroke="var(--surface)" stroke-width=".6">'
                         f'<title>{e(p.titulo)} · {formato_kg(p.kg)} kg</title></circle></a>')
        o = self.localidades.obtener(origen)
        yo = (f'<rect x="{o.x - 1.8}" y="{o.y - 1.8}" width="3.6" height="3.6" fill="var(--fg)" '
              f'transform="rotate(45 {o.x} {o.y})"/><text x="{o.x + 1.4}" y="{o.y - 2.4}" '
              f'style="fill:var(--fg);font-weight:700">Tú</text>')
        return f"""<svg class="map" viewBox="0 0 100 100" role="img" aria-label="Mapa esquemático de Bogotá con publicaciones">
<path d="M30 4 C55 2 82 6 84 20 C88 40 80 55 82 70 C84 85 75 98 58 97 C40 97 30 92 22 84 C10 72 12 55 15 42 C18 28 18 8 30 4Z" fill="var(--map-land)"/>
<path d="M60 6 L62 95 M18 50 L82 50 M30 20 L74 80" stroke="var(--map-road)" stroke-width=".7" fill="none"/>
{locs}{yo}{''.join(pines)}</svg>"""

    def tarjeta(self, r: ResultadoBusqueda) -> str:
        p = r.publicacion
        fondo = f"url(/media/{p.fotos[0].nombre_archivo}) center/cover" if p.fotos else p.material.color
        return f"""<a class="card" href="/material/{p.id}">
  <div class="swatch" style="background:{fondo}"><span>{e(p.material.etiqueta)}</span><small>{formato_kg(p.kg)} kg</small></div>
  <div class="body"><h3>{e(p.titulo)}</h3><div class="price">{precio(p)}</div>
  <div class="meta"><span>{e(p.localidad)} · {f"{r.distancia_km:.1f}".replace(".", ",")} km</span><span class="star-static">{r.reputacion.estrellas_texto()}</span></div>
  <div><span class="pill {clase_estado_material(p.estado)}">{p.estado.value}</span></div></div></a>"""

    def explorar(self, filtro: FiltroBusqueda, resultados: list[ResultadoBusqueda], vista: str, origen: str,
                 con_sesion: bool) -> str:
        parametros = {k: v for k, v in vars(filtro).items() if v}
        url_vista = lambda v: "/explorar?" + urlencode({**parametros, "vista": v})
        n = len(resultados)
        if not resultados:
            cuerpo = ('<div class="empty" id="empty-state">No hay materiales con esos filtros. '
                      'Prueba con otra localidad o quita el precio máximo.</div>')
        elif vista == "mapa":
            cuerpo = f'<div class="panel" id="map-view" style="max-width:720px">{self.mapa([r.publicacion for r in resultados], origen)}</div>'
        else:
            cuerpo = f'<div class="grid" id="results">{"".join(self.tarjeta(r) for r in resultados)}</div>'
        desde = f"Distancias desde {e(origen)}." if con_sesion else "Distancias desde Teusaquillo; ingresa para usar tu localidad."
        ordenes = "".join(f'<option value="{k}" {"selected" if filtro.orden == k else ""}>{s.etiqueta}</option>'
                          for k, s in ESTRATEGIAS_ORDEN.items())
        return f"""<div class="spread"><div><h1>Materiales reciclables en Bogotá</h1>
  <p class="sub">Publicaciones de hogares, tiendas, comercios y recicladores. {desde}</p></div>
  <div class="bins"><span><i style="background:#F4F4F0"></i>Caneca blanca: aprovechables</span><span><i style="background:#2E7D4F"></i>Verde: orgánicos</span><span><i style="background:#222"></i>Negra: no aprovechables</span></div></div>
<form class="filters" method="get" action="/explorar">
  <input type="hidden" name="vista" value="{e(vista)}">
  <label class="q">Buscar<input name="q" placeholder="Ej: cartón, latas, botellas" value="{e(filtro.texto)}"></label>
  <label>Material<select name="material" onchange="this.form.submit()">{opciones([m.etiqueta for m in Material], filtro.material, "Todos")}</select></label>
  <label>Localidad<select name="localidad" onchange="this.form.submit()">{opciones(self.localidades.nombres(), filtro.localidad, "Todas")}</select></label>
  <label>Precio máx. (COP/kg)<input name="precio_max" type="number" min="0" step="50" value="{e(filtro.precio_max)}"></label>
  <label>Ordenar por<select name="orden" onchange="this.form.submit()">{ordenes}</select></label>
  <button class="btn sm" type="submit" style="justify-self:start;padding-inline:22px">Buscar</button>
</form>
<div class="spread" style="margin-bottom:12px"><span id="result-count"><b>{n}</b> {"publicación encontrada" if n == 1 else "publicaciones encontradas"}</span>
  <div class="row"><a class="btn ghost sm" href="{url_vista('lista')}">Lista</a><a class="btn ghost sm" href="{url_vista('mapa')}">Mapa</a><a class="btn ghost sm" href="/explorar">Limpiar filtros</a></div></div>
{cuerpo}"""

    # ------------------------------------------------------------- HU-05, HU-06
    def detalle(self, p: Publicacion, vendedor: Usuario, rep: Reputacion, distancia: float, origen: str,
                usuario: Usuario | None, pendiente, ya_reporto: bool, total: str,
                mensajes_sol: list[str], mensajes_rep: list[str], datos: dict) -> str:
        rep_txt = (f"{rep.promedio:.1f} de 5 · {rep.cantidad} valoraciones".replace(".", ",", 1)
                   if rep.cantidad else "Sin valoraciones")
        fotos = ("<div class=\"row\" id=\"det-fotos\">" + "".join(
            f'<img src="/media/{f.nombre_archivo}" alt="Foto del material" style="width:120px;height:120px;object-fit:cover;border-radius:8px">'
            for f in p.fotos) + "</div>") if p.fotos else ""
        propia = usuario is not None and usuario.id == p.vendedor_id
        reporte = ""
        if usuario and not propia:
            if ya_reporto:
                interior = '<div class="alert ok" id="rep-ok" style="margin-top:8px">Recibimos tu reporte. Moderación lo revisará.</div>'
            else:
                interior = f"""<form method="post" action="/material/{p.id}/reportar" class="form" style="margin-top:8px" novalidate>
      <label>Motivo<select name="motivo">{opciones(Reporte.MOTIVOS)}</select></label>{errores(mensajes_rep)}
      <button class="btn warn sm" type="submit">Enviar reporte</button></form>"""
            reporte = (f'<details style="margin-top:16px" id="reportar" {"open" if mensajes_rep or ya_reporto else ""}>'
                       f'<summary style="cursor:pointer;color:var(--muted);font-weight:700">Reportar esta publicación</summary>{interior}</details>')
        if usuario is None:
            solicitar = ('<p class="sub">Ingresa para solicitar este material al vendedor.</p>'
                         f'<a class="btn" href="/ingresar?siguiente=/material/{p.id}" style="margin-top:8px">Ingresar para solicitar</a>')
        elif propia:
            solicitar = '<p class="sub" id="sol-propia">Esta es tu publicación. Las solicitudes llegan a la sección Solicitudes.</p>'
        elif pendiente:
            solicitar = (f'<div class="alert ok" id="sol-ya">Ya enviaste una solicitud por {formato_kg(pendiente.kg)} kg. '
                         f'Estado: {pendiente.estado.value}.</div>')
        else:
            kg = e(datos.get("kg", formato_kg(min(5, p.kg)).replace(",", ".")))
            solicitar = f"""<form class="form" method="post" action="/material/{p.id}/solicitar" novalidate style="margin-top:10px">
      <label>Cantidad (kg)<input id="sol-kg" name="kg" type="number" min="0.1" step="0.1" max="{p.kg}" value="{kg}"></label>
      <label>Mensaje para {e(vendedor.nombre)}<textarea name="mensaje" placeholder="Cuándo puedes recoger, preguntas sobre el material">{e(datos.get('mensaje', ''))}</textarea></label>
      <div id="sol-total" class="sub" data-precio="{p.precio_kg}">{e(total)}</div>{errores(mensajes_sol)}
      <button class="btn" type="submit">Enviar solicitud</button></form>
<script>(()=>{{const k=document.getElementById('sol-kg'),t=document.getElementById('sol-total'),pr=+t.dataset.precio;
k.oninput=()=>{{t.textContent=pr===0?'Donación: sin costo.':'Total estimado: $'+Math.round((+k.value||0)*pr).toLocaleString('es-CO')+' COP'}}}})()</script>"""
        return f"""<a href="/explorar">← Volver a resultados</a>
<div class="detail"><div class="panel">
  <div class="row"><span class="pill" style="background:{p.material.color};color:#fff">{e(p.material.etiqueta)}</span><span class="pill {clase_estado_material(p.estado)}">{p.estado.value}</span></div>
  <h1 style="margin-top:10px" id="det-titulo">{e(p.titulo)}</h1>
  <div class="price" style="font-size:26px;margin-top:6px">{precio(p)}</div>
  <dl class="kv"><dt>Disponible</dt><dd id="det-kg">{formato_kg(p.kg)} kg</dd><dt>Localidad</dt><dd>{e(p.localidad)}</dd>
    <dt>Distancia aprox.</dt><dd id="det-dist">{f"{distancia:.1f}".replace(".", ",")} km desde {e(origen)}</dd>
    <dt>Publicado</dt><dd>{fecha(p.fecha)}</dd><dt>Caneca</dt><dd>{p.material.caneca} (aprovechables)</dd></dl>
  <p>{e(p.descripcion)}</p>{fotos}
  <hr style="border:0;border-top:1px solid var(--line);margin:16px 0">
  <h3>Publicado por</h3>
  <div class="row" style="margin-top:6px"><b id="det-vendedor">{e(vendedor.nombre)}</b><span class="pill">{vendedor.tipo.value}</span><span class="star-static" id="det-rating">{rep.estrellas_texto()}</span><span class="sub" style="margin:0">{rep_txt}</span></div>
  {reporte}
</div>
<div style="display:grid;gap:14px;align-content:start">
  <div class="panel">{self.mapa([p], origen)}<p class="sub" style="font-size:12px">Ubicación por localidad. La dirección exacta se comparte al aceptar la solicitud.</p></div>
  <div class="panel" id="solicitar"><h3>Solicitar este material</h3>{solicitar}</div>
</div></div>"""

    # ------------------------------------------------------------------ HU-03
    def publicar(self, usuario: Usuario, datos: dict, mensajes: list[str], mias: list[Publicacion]) -> str:
        g = lambda k: e(datos.get(k, ""))
        filas = "".join(
            f'<tr><td><a href="/material/{p.id}">{e(p.titulo)}</a></td><td>{e(p.material.etiqueta)}</td>'
            f'<td class="num">{formato_kg(p.kg)}</td><td class="num">{"Donación" if p.es_donacion else formato_cop(p.precio_kg)}</td>'
            f'<td>{self._estado_publicacion(p)}</td><td>'
            + ("" if p.moderada else f'<form method="post" action="/publicaciones/{p.id}/pausar"><button class="btn ghost sm">'
               f'{"Pausar" if p.activa else "Reanudar"}</button></form>') + "</td></tr>" for p in mias)
        return f"""<div class="panel" style="max-width:680px">
  <h1>Publicar material</h1><p class="sub">Describe qué tienes, cuánto y dónde recogerlo. Usa precio 0 si es una donación.</p>
  <form class="form" method="post" action="/publicar" enctype="multipart/form-data" novalidate style="margin-top:16px;max-width:none">
    <div class="two">
      <label>Tipo de material<select name="material">{opciones([m.etiqueta for m in Material], datos.get('material', ''))}</select></label>
      <label>Estado del material<select name="estado">{opciones([x.value for x in EstadoMaterial], datos.get('estado', ''))}</select></label>
    </div>
    <label>Título de la publicación<input name="titulo" maxlength="70" value="{g('titulo')}" placeholder="Ej: Cajas de cartón aplanadas"></label>
    <div class="two">
      <label>Cantidad disponible (kg)<input name="kg" type="number" min="0.1" step="0.1" value="{g('kg')}"></label>
      <label>Precio por kg (COP)<input name="precio" type="number" min="0" step="10" value="{g('precio')}"></label>
    </div>
    <label>Localidad de recogida<select name="localidad">{opciones(self.localidades.nombres(), datos.get('localidad', usuario.localidad), None)}</select></label>
    <label>Fotos del material (hasta 3, JPG, PNG o WEBP, máx. 2 MB c/u)<input name="fotos" type="file" accept="image/png,image/jpeg,image/webp" multiple></label>
    <label>Descripción<textarea name="descripcion" placeholder="Horario de recogida, presentación, observaciones">{g('descripcion')}</textarea></label>
    {errores(mensajes)}
    <div class="row"><button class="btn" type="submit">Publicar</button><a href="/explorar" class="btn ghost">Cancelar</a></div>
  </form></div>
<h2 style="margin-top:28px">Mis publicaciones</h2>
<div class="tbl-wrap" style="margin-top:10px"><table id="mis-pubs"><thead><tr><th>Título</th><th>Material</th><th class="num">Kg disp.</th><th class="num">COP/kg</th><th>Estado</th><th></th></tr></thead>
<tbody>{filas or '<tr><td colspan="6">Aún no has publicado materiales.</td></tr>'}</tbody></table></div>"""

    @staticmethod
    def _estado_publicacion(p: Publicacion) -> str:
        if p.moderada:
            return '<span class="pill bad">En revisión</span>'
        if p.activa and p.kg > 0:
            return '<span class="pill ok">Activa</span>'
        return '<span class="pill">Pausada</span>' if p.kg > 0 else '<span class="pill">Agotada</span>'

    # ----------------------------------------------------------- HU-06, HU-07
    def solicitudes(self, pestana: str, enviadas, recibidas, pub_de, usuario_de) -> str:
        def fila(s, modo):
            p, otro = pub_de(s.publicacion_id), usuario_de(s.vendedor_id if modo == "env" else s.comprador_id)
            clase = {EstadoSolicitud.ACEPTADA: "ok", EstadoSolicitud.RECHAZADA: "bad"}.get(s.estado, "info")
            botones = ""
            if modo == "rec" and s.estado is EstadoSolicitud.PENDIENTE:
                botones = (f'<form method="post" action="/solicitudes/{s.id}/aceptar"><button class="btn sm">Aceptar</button></form>'
                           f'<form method="post" action="/solicitudes/{s.id}/rechazar"><button class="btn ghost sm">Rechazar</button></form>')
            if modo == "env" and s.estado is EstadoSolicitud.ACEPTADA:
                botones = (f'<form method="post" action="/solicitudes/{s.id}/confirmar">'
                           '<button class="btn sm">Confirmar entrega recibida</button></form>')
            total = "Donación" if s.precio_kg == 0 else formato_cop(s.total)
            mensaje = f'<p style="margin:6px 0 0">“{e(s.mensaje)}”</p>' if s.mensaje else ""
            return (f'<div class="item" data-sol="{s.id}"><div><h3>{e(p.titulo)}</h3><div class="meta">'
                    f'<span>{formato_kg(s.kg)} kg · {total}</span><span>{"Vendedor" if modo == "env" else "Comprador"}: '
                    f'{e(otro.nombre)}</span><span>{fecha(s.fecha)}</span></div>{mensaje}</div>'
                    f'<div class="row"><span class="pill {clase}">{s.estado.value}</span>{botones}</div></div>')

        if pestana == "recibidas":
            lista = "".join(fila(s, "rec") for s in recibidas) or '<div class="empty">Nadie ha solicitado tus materiales todavía.</div>'
        else:
            lista = "".join(fila(s, "env") for s in enviadas) or ('<div class="empty">No tienes solicitudes enviadas abiertas. '
                                                                  '<a href="/explorar">Explora materiales</a>.</div>')
        on = lambda t: "on" if pestana == t else ""
        return f"""<h1>Solicitudes</h1><p class="sub">Sigue tus solicitudes de compra y responde las que te llegan.</p>
<div class="tabs"><a class="btn ghost sm {on('enviadas')}" href="/solicitudes?pestana=enviadas">Enviadas ({len(enviadas)})</a>
<a class="btn ghost sm {on('recibidas')}" href="/solicitudes?pestana=recibidas">Recibidas ({len(recibidas)})</a></div>
<style>.tabs a.on{{background:var(--primary);color:var(--primary-fg)}} .item form{{display:inline}}</style>
<div class="list" id="sol-list">{lista}</div>"""

    @staticmethod
    def notificaciones(lista) -> str:
        items = "".join(
            f'<div class="item {"" if n.leida else "unread"}"><div><p style="margin:0">{e(n.texto)}</p>'
            f'<div class="meta">{fecha(n.fecha)} · {n.fecha:%H:%M}</div></div>'
            f'<a class="btn ghost sm" href="/notificaciones/{n.id}/ver">Ver</a></div>' for n in lista)
        return f"""<div class="spread"><div><h1>Notificaciones</h1><p class="sub">Avisos de solicitudes, respuestas y entregas.</p></div>
<form method="post" action="/notificaciones/leidas"><button class="btn ghost sm">Marcar todas como leídas</button></form></div>
<div class="list" id="notif-list" style="margin-top:14px">{items or '<div class="empty">No tienes notificaciones.</div>'}</div>"""

    # ------------------------------------------------------------- HU-08, HU-09
    @staticmethod
    def historial(resumen, valorando: int | None, mensajes: list[str]) -> str:
        filas = []
        for f in resumen.filas:
            s, compra = f.solicitud, f.rol == "Compra"
            if f.mi_valoracion:
                celda = f'<span class="star-static">{"★" * f.mi_valoracion.estrellas}{"☆" * (5 - f.mi_valoracion.estrellas)}</span>'
            else:
                celda = f'<a class="btn sm" href="/historial?valorar={s.id}">Valorar {"vendedor" if compra else "comprador"}</a>'
            total = "Donación" if s.precio_kg == 0 else formato_cop(s.total)
            filas.append(f'<tr><td>{fecha(s.fecha)}</td><td>{e(f.publicacion.titulo)}</td><td>{f.rol}</td>'
                         f'<td>{e(f.contraparte.nombre)}</td><td class="num">{formato_kg(s.kg)}</td><td class="num">{total}</td><td>{celda}</td></tr>')
            if valorando == s.id and not f.mi_valoracion:
                estrellas = "".join(f'<label style="flex-direction:row;gap:2px;font-size:20px"><input type="radio" name="estrellas" value="{i}" style="width:auto">{i}★</label>' for i in range(1, 6))
                filas.append(f"""<tr><td colspan="7"><form class="form" method="post" action="/historial/{s.id}/valorar" style="max-width:none" novalidate>
  <b>¿Cómo fue tu experiencia con {e(f.contraparte.nombre)}?</b><div class="row">{estrellas}</div>
  <label>Comentario (opcional)<textarea name="comentario" maxlength="280"></textarea></label>{errores(mensajes)}
  <div class="row"><button class="btn" type="submit">Enviar valoración</button><a class="btn ghost" href="/historial">Cancelar</a></div></form></td></tr>""")
        kg = formato_kg(resumen.kg_recuperados)
        tabla = (f'<div class="tbl-wrap"><table id="hist-table"><thead><tr><th>Fecha</th><th>Material</th><th>Rol</th>'
                 f'<th>Contraparte</th><th class="num">Kg</th><th class="num">Total COP</th><th>Valoración</th></tr></thead>'
                 f'<tbody>{"".join(filas)}</tbody></table></div>') if filas else '<div class="empty">Aún no tienes transacciones completadas.</div>'
        return f"""<h1>Historial de transacciones</h1><p class="sub">Compras y ventas completadas. Desde aquí valoras a la otra parte.</p>
<div class="stats"><div class="stat"><b id="h-count">{resumen.transacciones}</b><span>transacciones completadas</span></div>
<div class="stat"><b id="h-kg">{kg} kg</b><span>material reciclable recuperado</span></div>
<div class="stat"><b>{formato_cop(resumen.valor_movido)}</b><span>valor total movido (COP)</span></div></div>{tabla}"""
