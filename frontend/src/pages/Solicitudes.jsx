import { useEffect, useState } from "react";
import cliente, { mensajeDeError } from "../api/cliente.js";
import { pesos } from "../components/TarjetaPublicacion.jsx";

export default function Solicitudes() {
  const [rol, setRol] = useState("enviadas");
  const [solicitudes, setSolicitudes] = useState([]);
  const [error, setError] = useState("");

  const cargar = () =>
    cliente.get("/solicitudes/", { params: { rol } })
      .then(({ data }) => setSolicitudes(data))
      .catch((e) => setError(mensajeDeError(e)));

  useEffect(() => { cargar(); }, [rol]); // eslint-disable-line react-hooks/exhaustive-deps

  const accion = async (id, nombre) => {
    try {
      await cliente.post(`/solicitudes/${id}/${nombre}/`);
      cargar();
    } catch (e) {
      setError(mensajeDeError(e));
    }
  };

  return (
    <section>
      <h1>Solicitudes</h1>
      <div className="pestanas">
        <button className={rol === "enviadas" ? "activa" : ""} onClick={() => setRol("enviadas")}>Enviadas</button>
        <button className={rol === "recibidas" ? "activa" : ""} onClick={() => setRol("recibidas")}>Recibidas</button>
      </div>
      {error && <p className="error">{error}</p>}
      {solicitudes.length === 0 ? (
        <p className="aviso">No tienes solicitudes {rol}.</p>
      ) : (
        <table className="tabla">
          <thead>
            <tr><th>Material</th><th>{rol === "enviadas" ? "Vendedor" : "Comprador"}</th><th>Kg</th><th>Total</th><th>Estado</th><th></th></tr>
          </thead>
          <tbody>
            {solicitudes.map((s) => (
              <tr key={s.id}>
                <td>{s.publicacion_titulo}</td>
                <td>{rol === "enviadas" ? s.vendedor_nombre : s.comprador_nombre}</td>
                <td>{Number(s.cantidad_kg)}</td>
                <td>{pesos(s.total_estimado)}</td>
                <td><span className={`estado estado-${s.estado}`}>{s.estado}</span></td>
                <td>
                  {rol === "recibidas" && s.estado === "pendiente" && (
                    <>
                      <button className="boton-pequeno" onClick={() => accion(s.id, "aceptar")}>Aceptar</button>{" "}
                      <button className="boton-pequeno secundario" onClick={() => accion(s.id, "rechazar")}>Rechazar</button>
                    </>
                  )}
                  {rol === "enviadas" && s.estado === "aceptada" && (
                    <button className="boton-pequeno" onClick={() => accion(s.id, "confirmar_entrega")}>Confirmar entrega</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
