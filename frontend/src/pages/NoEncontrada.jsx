import { Link } from "react-router-dom";

export default function NoEncontrada() {
  return (
    <section className="angosto">
      <h1>Página no encontrada</h1>
      <p>La dirección no existe. <Link to="/explorar">Volver a explorar</Link></p>
    </section>
  );
}
