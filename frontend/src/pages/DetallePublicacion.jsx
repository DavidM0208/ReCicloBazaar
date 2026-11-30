import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import cliente, { mensajeDeError } from "../api/cliente.js";
import { pesos } from "../components/TarjetaPublicacion.jsx";
import { useAuth } from "../context/AuthContext.jsx";

export default function DetallePublicacion() {
  const { id } = useParams(); // parámetro dinámico de la ruta /publicaciones/:id
  const { usuario } = useAuth();
  const navegar = useNavigate();
  const [publicacion, setPublicacion] = useState(null);
  const [cantidad, setCantidad] = useState("");
  const [mensaje, setMensaje] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    cliente.get(`/publicaciones/${id}/`).then(({ data }) => setPublicacion(data))
      .catch((e) => setError(mensajeDeError(e)));
  }, [id]);

  if (error && !publicacion) return <p className="error">{error}</p>;
  if (!publicacion) return <p className="aviso">Cargando…</p>;

  const p = publicacion;
  const esPropia = usuario?.id === p.vendedor_id;
  const total = Number(cantidad || 0) * p.precio_kg;

  const solicitar = async (e) => {
    e.preventDefault();
    try {
      await cliente.post("/solicitudes/", { publicacion: p.id, cantidad_kg: cantidad, mensaje });
      navegar("/solicitudes");
    } catch (err) {
      setError(mensajeDeError(err));
    }
  };

  return (
    <section className="detalle-publicacion">
      <Link to="/explorar">← Volver a explorar</Link>
      <h1>{p.titulo}</h1>
      <dl className="ficha">
        <dt>Material</dt><dd>{p.material_nombre}</dd>
        <dt>Estado</dt><dd>{p.estado_nombre}</dd>
        <dt>Disponible</dt><dd>{Number(p.cantidad_kg)} kg</dd>
        <dt>Precio</dt><dd>{p.precio_kg === 0 ? "Donación" : `${pesos(p.precio_kg)} por kg`}</dd>
        <dt>Localidad</dt><dd>{p.localidad_nombre}</dd>
        <dt>Vendedor</dt><dd>{p.vendedor}</dd>
      </dl>
      {p.descripcion && <p>{p.descripcion}</p>}

      {esPropia ? (
        <p className="aviso">Esta es tu publicación. Las solicitudes llegan a la sección Solicitudes.</p>
      ) : !usuario ? (
        <p className="aviso"><Link to="/ingresar" state={{ desde: `/publicaciones/${p.id}` }}>Ingresa</Link> para solicitar este material.</p>
      ) : (
        <form className="formulario" onSubmit={solicitar}>
          <h2>Solicitar material</h2>
          <label>Cantidad (kg)
            <input type="number" min="0.1" step="0.1" max={p.cantidad_kg} required value={cantidad}
                   onChange={(e) => setCantidad(e.target.value)} />
          </label>
          <label>Mensaje para el vendedor
            <textarea rows="3" value={mensaje} onChange={(e) => setMensaje(e.target.value)} />
          </label>
          <p className="total">Total estimado: {pesos(total)}</p>
          {error && <p className="error">{error}</p>}
          <button className="boton">Enviar solicitud</button>
        </form>
      )}
    </section>
  );
}
