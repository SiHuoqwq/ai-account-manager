import { createBrowserRouter } from "react-router-dom";

import { HealthPage } from "../pages/HealthPage";
import { LoginPage } from "../pages/LoginPage";
import { ProtectedRoute } from "../features/auth/AuthProvider";

export const router = createBrowserRouter([
  { path: "/login", element: <LoginPage /> },
  { path: "/", element: <ProtectedRoute><HealthPage /></ProtectedRoute> },
]);
