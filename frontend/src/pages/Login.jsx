// frontend/src/pages/Login.jsx
import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { loginStep1, verifyTotpStep2 } from "../api/auth.js";

export default function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from?.pathname || "/";

  const [step, setStep] = useState(1);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [preToken, setPreToken] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleStep1Submit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);

    const submittedPassword = password;
    setPassword("");

    try {
      const res = await loginStep1(username.trim(), submittedPassword);
      setPreToken(res.pre_token);
      setStep(2);
    } catch (err) {
      if (err?.status === 429) {
        setError("Trop de tentatives. Réessayez dans un instant.");
      } else {
        setError("Identifiants invalides.");
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleStep2Submit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      await verifyTotpStep2(preToken, totpCode.trim());
      setTotpCode("");
      setPreToken("");
      navigate(redirectTo, { replace: true });
    } catch (err) {
      if (err?.status === 429) {
        setError("Trop de tentatives. Réessayez dans un instant.");
      } else {
        setError("Code de vérification invalide ou expiré.");
      }
    } finally {
      setLoading(false);
    }
  }

  function handleReset() {
    setStep(1);
    setPreToken("");
    setTotpCode("");
    setPassword("");
    setError("");
  }

  return (
    <main>
      <h1>Plateforme Biométrique Multimodale</h1>
      <h2>Connexion opérateur</h2>

      {error && (
        <p role="alert" style={{ color: "#b91c1c", fontWeight: "bold" }}>
          {error}
        </p>
      )}

      {step === 1 ? (
        <form onSubmit={handleStep1Submit}>
          <div>
            <label htmlFor="username">Identifiant</label>
            <input
              id="username"
              name="username"
              type="text"
              autoComplete="username"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="password">Mot de passe</label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button type="submit" disabled={loading}>
            {loading ? "Vérification..." : "Continuer"}
          </button>
        </form>
      ) : (
        <form onSubmit={handleStep2Submit}>
          <p>Saisissez le code à 6 chiffres de votre application d&apos;authentification.</p>
          <div>
            <label htmlFor="totp">Code TOTP</label>
            <input
              id="totp"
              name="totp"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              required
              value={totpCode}
              onChange={(e) => setTotpCode(e.target.value)}
            />
          </div>
          <button type="submit" disabled={loading}>
            {loading ? "Validation..." : "Se connecter"}
          </button>
          <button type="button" onClick={handleReset} disabled={loading}>
            Retour
          </button>
        </form>
      )}
    </main>
  );
}
