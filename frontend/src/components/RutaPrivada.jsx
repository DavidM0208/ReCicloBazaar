import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

// Protege las rutas hijas: sin sesión, redirige a Ingresar y recuerda a dónde iba el usuario.
export default function RutaPrivada() {
  const { usuario, cargando } = useAuth();
  const ubicacion = useLocation();
  if (cargando) return <p className="aviso">Cargando…</p>;
  if (!usuario) return <Navigate to="/ingresar" replace state={{ desde: ubicacion.pathname }} />;
  return <Outlet />;
}
