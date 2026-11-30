import { createContext, useContext, useEffect, useState } from "react";
import cliente from "../api/cliente.js";

const LocalidadesContext = createContext([]);

// Las localidades se piden una sola vez a la API y quedan disponibles
// para los filtros de búsqueda, el registro y el formulario de publicación.
export function LocalidadesProvider({ children }) {
  const [localidades, setLocalidades] = useState([]);

  useEffect(() => {
    cliente.get("/localidades/").then(({ data }) => setLocalidades(data)).catch(() => setLocalidades([]));
  }, []);

  return <LocalidadesContext.Provider value={localidades}>{children}</LocalidadesContext.Provider>;
}

export const useLocalidades = () => useContext(LocalidadesContext);
