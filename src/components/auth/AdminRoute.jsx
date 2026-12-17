import { Navigate, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../context/AuthContext";

function AdminRoute({ children }) {
  const location = useLocation();
  const { t } = useTranslation();
  const { user, loading, sessionExpired } = useAuth();

  if (loading) {
    return (
      <div className="goalx-auth-loading">
        <span /> {t("adminMatches.authLoading")}
      </div>
    );
  }

  if (!user) {
    const next = encodeURIComponent(`${location.pathname}${location.search}`);

    return <Navigate to={`/login?next=${next}${sessionExpired ? "&expired=1" : ""}`} replace />;
  }

  if (user.role !== "ADMIN") {
    return <Navigate to="/" replace />;
  }

  return children;
}

export default AdminRoute;
