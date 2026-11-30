import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import cliente, { mensajeDeError } from "../api/cliente.js";
import { useAuth } from "../context/AuthContext.jsx";
import { useLocalidades } from "../context/LocalidadesContext.jsx";

export default function Registro() {
  const { iniciarSesion } = useAuth();
  const localidades = useLocalidades();
  const navegar = useNavigate();
  const [datos, setDatos] = useState({
    nombre: "", correo: "", contrasena: "", tipo: "hogar", localidad: "", acepta_datos: false,
  });
  const [error, setError] = useState("");

  const cambiar = (e) => {
    const { name, value, type, checked } = e.target;
    setDatos({ ...datos, [name]: type === "checkbox" ? checked : value });
  };

  const registrar = async (e) => {
    e.preventDefault();
    try {
      const { data } = await cliente.post("/auth/registro/", datos);
      iniciarSesion(data); // al registrarse la sesión queda iniciada (HU-01)
      navegar("/explorar");
    } catch (err) {
      setError(mensajeDeError(err));
    }
  };

  return (
    <section className="angosto">
      <h1>Crear cuenta</h1>
      <form className="formulario" onSubmit={registrar}>
        <label>Nombre o razón social<input name="nombre" required value={datos.nombre} onChange={cambiar} /></label>
        <label>Correo<input name="correo" type="email" required value={datos.correo} onChange={cambiar} /></label>
        <label>Contraseña (mínimo 8 caracteres)<input name="contrasena" type="password" minLength="8" required value={datos.contrasena} onChange={cambiar} /></label>
        <label>Tipo de usuario
          <select name="tipo" value={datos.tipo} onChange={cambiar}>
            <option value="hogar">Hogar</option>
            <option value="tienda">Tienda</option>
            <option value="comercio">Comercio</option>
            <option value="reciclador">Reciclador de oficio</option>
          </select>
        </label>
        <label>Localidad
          <select name="localidad" required value={datos.localidad} onChange={cambiar}>
            <option value="">Selecciona tu localidad</option>
            {localidades.map((l) => <option key={l.id} value={l.id}>{l.nombre}</option>)}
          </select>
        </label>
        <label className="casilla">
          <input name="acepta_datos" type="checkbox" checked={datos.acepta_datos} onChange={cambiar} />
          Acepto la política de tratamiento de datos personales (Ley 1581 de 2012)
        </label>
        {error && <p className="error">{error}</p>}
        <button className="boton">Crear cuenta</button>
      </form>
      <p>¿Ya tienes cuenta? <Link to="/ingresar">Ingresar</Link></p>
    </section>
  );
}
