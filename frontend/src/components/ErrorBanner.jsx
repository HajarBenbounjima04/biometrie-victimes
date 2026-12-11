// frontend/src/components/ErrorBanner.jsx

const ERROR_CATALOG = {
  FACE_DECODE_ERROR: {
    message: "Image visage illisible ou corrompue.",
    advice: "Importez une photo JPEG ou PNG valide.",
  },
  FACE_TOO_LARGE: {
    message: "Image visage trop grande.",
    advice: "Réduisez la résolution ou la taille du fichier.",
  },
  FACE_TOO_SMALL: {
    message: "Visage trop petit dans l'image.",
    advice: "Rapprochez la prise de vue pour que le visage soit nettement visible.",
  },
  FACE_NONE: {
    message: "Aucun visage détecté sur l'image.",
    advice: "Utilisez une photo de face bien éclairée.",
  },
  FACE_MULTIPLE: {
    message: "Plusieurs visages détectés sur l'image.",
    advice: "Fournissez une photo contenant une seule personne.",
  },
  FACE_BLURRY: {
    message: "L'image du visage est trop floue.",
    advice: "Reprenez une photo nette avec un éclairage suffisant.",
  },
  FACE_LOW_CONFIDENCE: {
    message: "Confiance de détection du visage insuffisante.",
    advice: "Recadrez le visage de face sans occultation.",
  },
  FINGER_DECODE_ERROR: {
    message: "Image d'empreinte illisible ou format non supporté.",
    advice: "Utilisez une empreinte en niveaux de gris (TIFF/PNG/BMP).",
  },
  FINGER_QUALITY_LOW: {
    message: "Qualité d'empreinte insuffisante (trop peu de minuties/détails).",
    advice: "Reprenez l'acquisition avec un appui centré et propre.",
  },
  TOO_MANY_REQUESTS: {
    message: "Trop de tentatives. Réessayez dans un instant.",
    advice: "Attendez quelques secondes avant de relancer l'opération.",
  },
  NETWORK_UNAVAILABLE: {
    message: "Serveur inaccessible. Vérifiez votre connexion.",
    advice: "Vérifiez que l'API et le proxy sont démarrés.",
  },
};

const HTTP_STATUS_MESSAGES = {
  401: "Session expirée ou non authentifiée : veuillez vous reconnecter.",
  403: "Accès refusé : droits insuffisants pour cette action.",
  413: "Fichier trop volumineux pour le serveur.",
  429: "Trop de tentatives. Réessayez dans un instant.",
  0: "Serveur inaccessible. Vérifiez votre connexion.",
};

export default function ErrorBanner({ error }) {
  if (!error) return null;

  const isString = typeof error === "string";
  const status = isString ? null : error.status ?? null;
  const code = isString ? null : error.code || null;
  const entry = code ? ERROR_CATALOG[code] : null;
  const statusMsg = status !== null ? HTTP_STATUS_MESSAGES[status] : null;
  const displayMessage = isString
    ? error
    : entry?.message || statusMsg || error.message || "Une erreur est survenue.";
  const advice = entry?.advice || null;

  return (
    <div
      role="alert"
      style={{
        border: "1px solid #ef4444",
        backgroundColor: "#fef2f2",
        color: "#991b1b",
        padding: "0.75rem",
        margin: "0.75rem 0",
      }}
    >
      <div>
        <strong>{displayMessage}</strong>
        {code && <span> ({code})</span>}
      </div>
      {advice && <p style={{ margin: "0.25rem 0 0" }}>Conseil : {advice}</p>}
    </div>
  );
}
