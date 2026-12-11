// frontend/src/components/ZoneBadge.jsx

const ZONE_CONFIG = {
  ACCEPT: {
    label: "ACCEPT",
    text: "Zone acceptée",
    bg: "#dcfce7",
    color: "#166534",
  },
  REVIEW: {
    label: "REVIEW",
    text: "Zone de revue",
    bg: "#fef3c7",
    color: "#92400e",
  },
  REJECT: {
    label: "REJECT",
    text: "Zone rejetée",
    bg: "#fee2e2",
    color: "#991b1b",
  },
};

export default function ZoneBadge({ zone, showHumanNotice = true }) {
  const cfg = ZONE_CONFIG[zone] || {
    label: zone || "INCONNU",
    text: "Zone inconnue",
    bg: "#e5e7eb",
    color: "#374151",
  };

  return (
    <div style={{ display: "inline-flex", alignItems: "center", gap: "0.5rem" }}>
      <span
        style={{
          backgroundColor: cfg.bg,
          color: cfg.color,
          padding: "0.2rem 0.6rem",
          borderRadius: "4px",
          fontWeight: "bold",
        }}
      >
        {cfg.label} — {cfg.text}
      </span>
      {showHumanNotice && (zone === "ACCEPT" || zone === "REVIEW") && (
        <span>Validation humaine requise</span>
      )}
    </div>
  );
}
