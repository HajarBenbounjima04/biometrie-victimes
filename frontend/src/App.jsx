import { Route, Routes } from "react-router-dom";

export default function App() {
  return (
    <main>
      <h1>Plateforme Biométrique Multimodale</h1>
      <Routes>
        <Route path="/" element={<p>Initialisation du frontend (T07).</p>} />
      </Routes>
    </main>
  );
}
