// frontend/src/routes.jsx
import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import ProtectedRoute from "./components/ProtectedRoute.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Enroll from "./pages/Enroll.jsx";
import Forbidden from "./pages/Forbidden.jsx";
import Identify from "./pages/Identify.jsx";
import Login from "./pages/Login.jsx";
import NotFound from "./pages/NotFound.jsx";
import Verify from "./pages/Verify.jsx";

function PlaceholderPage({ title }) {
  return (
    <section>
      <h2>{title}</h2>
      <p>Page en cours de construction (T16).</p>
    </section>
  );
}

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/forbidden" element={<Forbidden />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Dashboard />} />
        <Route
          path="enroll"
          element={
            <ProtectedRoute allowedRoles={["ENROLLER"]}>
              <Enroll />
            </ProtectedRoute>
          }
        />
        <Route
          path="verify"
          element={
            <ProtectedRoute allowedRoles={["IDENTIFIER"]}>
              <Verify />
            </ProtectedRoute>
          }
        />
        <Route
          path="identify"
          element={
            <ProtectedRoute allowedRoles={["IDENTIFIER"]}>
              <Identify />
            </ProtectedRoute>
          }
        />
        <Route
          path="admin"
          element={
            <ProtectedRoute allowedRoles={["ADMIN"]}>
              <PlaceholderPage title="Administration" />
            </ProtectedRoute>
          }
        />
        <Route
          path="audit"
          element={
            <ProtectedRoute allowedRoles={["AUDITOR"]}>
              <PlaceholderPage title="Journal d'audit" />
            </ProtectedRoute>
          }
        />
      </Route>

      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
