import { useEffect } from "react";
import { Route, Routes } from "react-router-dom";
import { Sidebar } from "./components/layout/Sidebar";
import { Dashboard } from "./pages/Dashboard";
import { Logs } from "./pages/Logs";
import { Workers } from "./pages/Workers";
import { Workflows } from "./pages/Workflows";
import { useHealth } from "./hooks/useWorkflows";
import { useAppStore } from "./store/useAppStore";

export function App() {
  const { data: health, isError } = useHealth();
  const setSystemOnline = useAppStore((s) => s.setSystemOnline);

  useEffect(() => {
    setSystemOnline(Boolean(health?.status === "ok" && !isError));
  }, [health, isError, setSystemOnline]);

  return (
    <div className="min-h-screen bg-surface">
      <Sidebar />
      <main className="ml-60 min-h-screen">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/workflows" element={<Workflows />} />
          <Route path="/workers" element={<Workers />} />
          <Route path="/logs" element={<Logs />} />
        </Routes>
      </main>
    </div>
  );
}
