// frontend/src/components/ProtectedRoute.jsx
import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { getSession, subscribe } from "../state/session.js";

export default function ProtectedRoute({ allowedRoles, children }) {
  const location = useLocation();
  const [session, setSession] = useState(() => getSession());

  useEffect(() => subscribe(setSession), []);

  if (!session.isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (allowedRoles && !allowedRoles.includes(session.operator?.role)) {
    return <Navigate to="/forbidden" replace />;
  }

  return children;
}
