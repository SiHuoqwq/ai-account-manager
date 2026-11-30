import { createBrowserRouter } from "react-router-dom";

import { HealthPage } from "../pages/HealthPage";
import { LoginPage } from "../pages/LoginPage";
import { ProtectedRoute, useAuth } from "../features/auth/AuthProvider";
import { DashboardPage, NotificationsPage } from "../features/dashboard/DashboardPage";
import { CostReportPage } from "../features/billing/CostReportPage";

export const router = createBrowserRouter([
  { path: "/login", element: <LoginPage /> },
  { path: "/", element: <ProtectedRoute><HomePage /></ProtectedRoute> },
  { path: "/billing", element: <ProtectedRoute><AdminCostReport /></ProtectedRoute> },
  { path: "/notifications", element: <ProtectedRoute><NotificationsPage /></ProtectedRoute> },
  { path: "/health", element: <ProtectedRoute><HealthPage /></ProtectedRoute> },
]);

function HomePage() {
  return useAuth().user?.role === "admin" ? <DashboardPage /> : <NotificationsPage />;
}

function AdminCostReport() {
  return useAuth().user?.role === "admin" ? <CostReportPage /> : <p>Administrator access required.</p>;
}
