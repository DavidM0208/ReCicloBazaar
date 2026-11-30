import { Navigate, Route, Routes } from "react-router-dom";
import BarraNavegacion from "./components/BarraNavegacion.jsx";
import RutaPrivada from "./components/RutaPrivada.jsx";
import Explorar from "./pages/Explorar.jsx";
import DetallePublicacion from "./pages/DetallePublicacion.jsx";
import Publicar from "./pages/Publicar.jsx";
import Solicitudes from "./pages/Solicitudes.jsx";
import Ingresar from "./pages/Ingresar.jsx";
import Registro from "./pages/Registro.jsx";
import NoEncontrada from "./pages/NoEncontrada.jsx";

// Rutas y navegación de la aplicación (React Router).
export default function App() {
  return (
    <>
      <BarraNavegacion />
      <main className="contenedor">
        <Routes>
          <Route path="/" element={<Navigate to="/explorar" replace />} />
          <Route path="/explorar" element={<Explorar />} />
          <Route path="/publicaciones/:id" element={<DetallePublicacion />} />
          <Route path="/ingresar" element={<Ingresar />} />
          <Route path="/registro" element={<Registro />} />
          {/* Rutas protegidas: exigen sesión iniciada */}
          <Route element={<RutaPrivada />}>
            <Route path="/publicar" element={<Publicar />} />
            <Route path="/solicitudes" element={<Solicitudes />} />
          </Route>
          <Route path="*" element={<NoEncontrada />} />
        </Routes>
      </main>
      <footer className="pie">ReCicloBazaar · Bogotá D.C. · Proyecto académico</footer>
    </>
  );
}
