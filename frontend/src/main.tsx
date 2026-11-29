import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import Layout from "./components/Layout";
import { Loading, ToastProvider } from "./components/ui";
import Alerts from "./pages/Alerts";
import Dashboard from "./pages/Dashboard";
import DocTypes from "./pages/DocTypes";
import Documents from "./pages/Documents";
import Employees from "./pages/Employees";
import Login from "./pages/Login";
import Settings from "./pages/Settings";
import "./styles.css";

function App() {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (!user) return <Login />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="documentos" element={<Documents />} />
        <Route path="colaboradores" element={<Employees />} />
        <Route path="tipos" element={<DocTypes />} />
        <Route path="alertas" element={<Alerts />} />
        <Route path="configuracoes" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <App />
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
