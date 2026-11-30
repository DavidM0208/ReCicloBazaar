import { useEffect, useState } from "react";
import cliente, { mensajeDeError } from "../api/cliente.js";
import TarjetaPublicacion from "../components/TarjetaPublicacion.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useLocalidades } from "../context/LocalidadesContext.jsx";

export const MATERIALES = [
  ["carton", "Cartón"], ["pet", "Plástico PET"], ["tapas", "Tapas plásticas"],
  ["vidrio", "Vidrio"], ["aluminio", "Aluminio"], ["papel", "Papel"],
];

export default function Explorar() {
  const { usuario } = useAuth();
  const localidades = useLocalidades();
  // useState guarda los filtros que escribe el usuario y el resultado de la búsqueda.
  const [filtros, setFiltros] = useState({ q: "", material: "", localidad: "", precio_max: "", orden: "" });
  const [publicaciones, setPublicaciones] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");

  // useEffect vuelve a consultar la API cada vez que cambian los filtros o la sesión.
  useEffect(() => {
    const params = Object.fromEntries(Object.entries(filtros).filter(([, v]) => v !== ""));
    if (usuario) params.desde = usuario.localidad.id;
    setCargando(true);
    const temporizador = setTimeout(() => {
      cliente
        .get("/publicaciones/", { params })
        .then(({ data }) => { setPublicaciones(data); setError(""); })
        .catch((e) => setError(mensajeDeError(e)))
        .finally(() => setCargando(false));
    }, 300); // espera a que el usuario termine de escribir
    return () => clearTimeout(temporizador);
  }, [filtros, usuario]);

  const cambiar = (e) => setFiltros({ ...filtros, [e.target.name]: e.target.value });

  return (
    <section>
      <h1>Explorar materiales</h1>
      <form className="filtros" onSubmit={(e) => e.preventDefault()}>
        <input name="q" placeholder="Buscar (ej. latas, cartón)" value={filtros.q} onChange={cambiar} />
        <select name="material" value={filtros.material} onChange={cambiar}>
          <option value="">Todos los materiales</option>
          {MATERIALES.map(([v, n]) => <option key={v} value={v}>{n}</option>)}
        </select>
        <select name="localidad" value={filtros.localidad} onChange={cambiar}>
          <option value="">Todas las localidades</option>
          {localidades.map((l) => <option key={l.id} value={l.id}>{l.nombre}</option>)}
        </select>
        <input name="precio_max" type="number" min="0" placeholder="Precio máx. por kg" value={filtros.precio_max} onChange={cambiar} />
        <select name="orden" value={filtros.orden} onChange={cambiar} disabled={!usuario}
                title={usuario ? "" : "Ingresa para ordenar por cercanía a tu localidad"}>
          <option value="">Más recientes</option>
          <option value="cercania">Más cercanos</option>
        </select>
      </form>

      {error && <p className="error">{error}</p>}
      {cargando ? (
        <p className="aviso">Buscando materiales…</p>
      ) : publicaciones.length === 0 ? (
        <p className="aviso">No hay materiales con esos filtros. Prueba con otra localidad o quita el precio máximo.</p>
      ) : (
        <div className="rejilla">
          {publicaciones.map((p) => <TarjetaPublicacion key={p.id} publicacion={p} />)}
        </div>
      )}
    </section>
  );
}
