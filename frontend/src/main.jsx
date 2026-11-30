import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { AuthProvider } from "./context/AuthContext.jsx";
import { LocalidadesProvider } from "./context/LocalidadesContext.jsx";
import "./estilos.css";

// Los proveedores de contexto envuelven toda la aplicación para compartir
// la sesión y la lista de localidades sin pasar props de componente en componente.
ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <LocalidadesProvider>
          <App />
        </LocalidadesProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>
);
