import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import cliente, { mensajeDeError } from "../api/cliente.js";
import { useAuth } from "../context/AuthContext.jsx";

export default function Ingresar() {
  const { iniciarSesion } = useAuth();
  const navegar = useNavigate();
  const ubicacion = useLocation();
  const [correo, setCorreo] = useState("");
  const [contrasena, setContrasena] = useState("");
  const [error, setError] = useState("");

  const ingresar = async (e) => {
    e.preventDefault();
    try {
      const { data } = await cliente.post("/auth/ingreso/", { correo, contrasena });
      iniciarSesion(data);
      navegar(ubicacion.state?.desde || "/explorar", { replace: true });
    } catch (err) {
      setError(mensajeDeError(err));
    }
  };

  return (
    <section className="angosto">
      <h1>Ingresar</h1>
      <form className="formulario" onSubmit={ingresar}>
        <label>Correo<input type="email" required value={correo} onChange={(e) => setCorreo(e.target.value)} /></label>
        <label>Contraseña<input type="password" required value={contrasena} onChange={(e) => setContrasena(e.target.value)} /></label>
        {error && <p className="error">{error}</p>}
        <button className="boton">Ingresar</button>
      </form>
      <p>¿No tienes cuenta? <Link to="/registro">Crear cuenta</Link></p>
      <p className="nota">Cuenta de prueba: demo@reciclobazaar.co / reciclo123</p>
    </section>
  );
}
