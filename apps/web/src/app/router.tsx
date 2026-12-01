import { createBrowserRouter, Navigate } from "react-router-dom";
import type { ReactNode } from "react";
import { ProtectedRoute, useAuth } from "../features/auth/AuthProvider";
import {
  DashboardPage,
  NotificationsPage,
} from "../features/dashboard/DashboardPage";
import { CostReportPage } from "../features/billing/CostReportPage";
import { AppLayout } from "../layouts/AppLayout";
import { LoginPage } from "../pages/LoginPage";
import { HealthPage } from "../pages/HealthPage";
import { AccountsPage } from "../pages/AccountsPage";
import { AccountDetailPage } from "../pages/AccountDetailPage";
import { PeoplePage } from "../pages/PeoplePage";
import { PersonDetailPage } from "../pages/PersonDetailPage";
import { DevicesPage } from "../pages/DevicesPage";

import ImportExportPage from "../features/settings/ImportExportPage";
import TaskCenterPage from "../features/workflows/TaskCenterPage";
import { ToolsPage } from "../pages/ToolsPage";

function Admin({ children }: { children: ReactNode }) {
  return useAuth().user?.role === "admin" ? (
    children
  ) : (
    <Navigate to="/accounts" replace />
  );
}
export const router = createBrowserRouter([
  { path: "/login", element: <LoginPage /> },
  {
    path: "/",
    element: (
      <ProtectedRoute>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      {
        index: true,
        element: (
          <Admin>
            <DashboardPage />
          </Admin>
        ),
      },
      {
        path: "billing",
        element: (
          <Admin>
            <CostReportPage />
          </Admin>
        ),
      },
      { path: "notifications", element: <NotificationsPage /> },
      { path: "health", element: <HealthPage /> },
      { path: "accounts", element: <AccountsPage /> },
      { path: "accounts/:id", element: <AccountDetailPage /> },
      { path: "devices", element: <DevicesPage /> },
      { path: "people/:personKey", element: <PersonDetailPage /> },
      { path: "tasks", element: <TaskCenterPage /> },
      {
        path: "settings",
        element: (
          <Admin>
            <ImportExportPage />
          </Admin>
        ),
      },
      {
        path: "tools",
        element: (
          <Admin>
            <ToolsPage />
          </Admin>
        ),
      },
      {
        path: "people",
        element: (
          <Admin>
            <PeoplePage />
          </Admin>
        ),
      },
      { path: "*", element: <Navigate to="/" replace /> },
    ],
  },
]);
