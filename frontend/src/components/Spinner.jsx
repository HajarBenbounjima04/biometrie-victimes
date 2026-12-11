// frontend/src/components/Spinner.jsx

export default function Spinner({ label = "Chargement en cours..." }) {
  return (
    <span role="status" aria-live="polite">
      ⏳ {label}
    </span>
  );
}
