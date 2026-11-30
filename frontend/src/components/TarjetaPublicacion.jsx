import { Link } from "react-router-dom";

export const pesos = (valor) =>
  new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 }).format(valor);

export default function TarjetaPublicacion({ publicacion }) {
  const p = publicacion;
  return (
    <article className="tarjeta">
      <span className={`etiqueta material-${p.material}`}>{p.material_nombre}</span>
      <h3>{p.titulo}</h3>
      <p className="detalle">
        {Number(p.cantidad_kg)} kg · {p.localidad_nombre}
        {p.distancia_km != null && ` · ${p.distancia_km} km`}
      </p>
      <p className="precio">{p.precio_kg === 0 ? "Donación" : `${pesos(p.precio_kg)} / kg`}</p>
      <p className="vendedor">{p.vendedor}</p>
      <Link to={`/publicaciones/${p.id}`} className="boton">Ver detalle</Link>
    </article>
  );
}
