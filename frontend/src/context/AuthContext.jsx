import { createContext, useContext, useEffect, useReducer } from "react";
import cliente from "../api/cliente.js";

const AuthContext = createContext(null);

const estadoInicial = { usuario: null, token: localStorage.getItem("token"), cargando: true };

// useReducer centraliza todas las transiciones de la sesión en una sola función pura.
function authReducer(estado, accion) {
  switch (accion.type) {
    case "INGRESAR":
      return { usuario: accion.usuario, token: accion.token, cargando: false };
    case "SALIR":
      return { usuario: null, token: null, cargando: false };
    case "LISTO":
      return { ...estado, cargando: false };
    default:
      throw new Error(`Acción desconocida: ${accion.type}`);
  }
}

export function AuthProvider({ children }) {
  const [estado, dispatch] = useReducer(authReducer, estadoInicial);

  // useEffect: al abrir la aplicación, si hay un token guardado, se valida contra la API.
  useEffect(() => {
    if (!estado.token) {
      dispatch({ type: "LISTO" });
      return;
    }
    cliente
      .get("/auth/yo/")
      .then(({ data }) => dispatch({ type: "INGRESAR", usuario: data, token: estado.token }))
      .catch(() => {
        localStorage.removeItem("token");
        dispatch({ type: "SALIR" });
      });
    // Solo debe correr una vez, al montar el proveedor.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const iniciarSesion = ({ token, usuario }) => {
    localStorage.setItem("token", token);
    dispatch({ type: "INGRESAR", token, usuario });
  };

  const cerrarSesion = () => {
    localStorage.removeItem("token");
    dispatch({ type: "SALIR" });
  };

  return (
    <AuthContext.Provider value={{ ...estado, iniciarSesion, cerrarSesion }}>
      {children}
    </AuthContext.Provider>
  );
}

// Hook personalizado: cualquier componente obtiene la sesión con useAuth().
export function useAuth() {
  const contexto = useContext(AuthContext);
  if (!contexto) throw new Error("useAuth debe usarse dentro de <AuthProvider>");
  return contexto;
}
