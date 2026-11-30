import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

export default function BarraNavegacion() {
  const { usuario, cerrarSesion } = useAuth();
  const navegar = useNavigate();

  const salir = () => {
    cerrarSesion();
    navegar("/explorar");
  };

  return (
    <header className="barra">
      <NavLink to="/explorar" className="marca">♻ ReCicloBazaar</NavLink>
      <nav>
        <NavLink to="/explorar">Explorar</NavLink>
        {usuario ? (
          <>
            <NavLink to="/publicar">Publicar</NavLink>
            <NavLink to="/solicitudes">Solicitudes</NavLink>
            <span className="saludo">Hola, {usuario.nombre}</span>
            <button className="enlace" onClick={salir}>Salir</button>
          </>
        ) : (
          <>
            <NavLink to="/ingresar">Ingresar</NavLink>
            <NavLink to="/registro" className="boton-pequeno">Crear cuenta</NavLink>
          </>
        )}
      </nav>
    </header>
  );
}
