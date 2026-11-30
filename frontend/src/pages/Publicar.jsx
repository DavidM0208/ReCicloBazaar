import { useState } from "react";
import { useNavigate } from "react-router-dom";
import cliente, { mensajeDeError } from "../api/cliente.js";
import { useAuth } from "../context/AuthContext.jsx";
import { useLocalidades } from "../context/LocalidadesContext.jsx";
import { MATERIALES } from "./Explorar.jsx";

export default function Publicar() {
  const { usuario } = useAuth();
  const localidades = useLocalidades();
  const navegar = useNavigate();
  const [datos, setDatos] = useState({
    titulo: "", material: "carton", estado: "limpio", cantidad_kg: "", precio_kg: "0",
    localidad: usuario.localidad.id, descripcion: "",
  });
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  const cambiar = (e) => setDatos({ ...datos, [e.target.name]: e.target.value });

  const publicar = async (e) => {
    e.preventDefault();
    setEnviando(true);
    try {
      const { data } = await cliente.post("/publicaciones/", datos);
      navegar(`/publicaciones/${data.id}`); // al publicar se abre el detalle (HU-03)
    } catch (err) {
      setError(mensajeDeError(err));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <section>
      <h1>Publicar material</h1>
      <form className="formulario" onSubmit={publicar}>
        <label>Título<input name="titulo" minLength="5" required value={datos.titulo} onChange={cambiar} /></label>
        <label>Material
          <select name="material" value={datos.material} onChange={cambiar}>
            {MATERIALES.map(([v, n]) => <option key={v} value={v}>{n}</option>)}
          </select>
        </label>
        <label>Estado
          <select name="estado" value={datos.estado} onChange={cambiar}>
            <option value="limpio">Limpio y separado</option>
            <option value="mixto">Mezclado o por limpiar</option>
          </select>
        </label>
        <label>Cantidad (kg)<input name="cantidad_kg" type="number" min="0.1" step="0.1" required value={datos.cantidad_kg} onChange={cambiar} /></label>
        <label>Precio por kg en COP (0 = donación)<input name="precio_kg" type="number" min="0" required value={datos.precio_kg} onChange={cambiar} /></label>
        <label>Localidad de recogida
          <select name="localidad" value={datos.localidad} onChange={cambiar}>
            {localidades.map((l) => <option key={l.id} value={l.id}>{l.nombre}</option>)}
          </select>
        </label>
        <label>Descripción<textarea name="descripcion" rows="3" value={datos.descripcion} onChange={cambiar} /></label>
        {error && <p className="error">{error}</p>}
        <button className="boton" disabled={enviando}>{enviando ? "Publicando…" : "Publicar"}</button>
      </form>
    </section>
  );
}
