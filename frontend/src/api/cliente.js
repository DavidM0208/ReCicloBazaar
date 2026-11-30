import axios from "axios";

// Instancia de Axios con la URL base de la API REST de Django.
const cliente = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000/api",
  timeout: 10000,
});

// Interceptor de petición: agrega el token de la sesión a cada llamada.
cliente.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) config.headers.Authorization = `Token ${token}`;
  return config;
});

// Convierte los errores de validación de Django REST Framework en un texto legible.
export function mensajeDeError(error) {
  const datos = error.response?.data;
  if (!datos) return "No hay conexión con el servidor. Intenta de nuevo.";
  if (typeof datos === "string") return datos;
  if (datos.detail) return datos.detail;
  return Object.values(datos).flat().join(" ");
}

export default cliente;
