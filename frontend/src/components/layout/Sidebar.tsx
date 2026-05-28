import { NavLink } from "react-router-dom";
import {
  GitBranch,
  LayoutDashboard,
  ScrollText,
  Server,
} from "lucide-react";

const navItems = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/workflows", label: "Workflows", icon: GitBranch },
  { to: "/workers", label: "Workers", icon: Server },
  { to: "/logs", label: "Logs", icon: ScrollText },
];

export function Sidebar() {
  return (
    <aside className="fixed left-0 top-0 flex h-screen w-60 flex-col border-r border-border bg-card">
      <div className="border-b border-border px-6 py-5">
        <h1 className="text-lg font-bold text-primary">BrowserGrid AI</h1>
        <p className="mt-1 text-xs text-slate-400">Workflow Control Plane</p>
      </div>

      <nav className="flex-1 space-y-1 px-3 py-4">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-primary/15 text-primary"
                  : "text-slate-400 hover:bg-slate-700/50 hover:text-slate-100"
              }`
            }
          >
            <Icon className="h-4 w-4" />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-border px-6 py-4">
        <span className="inline-flex rounded-full bg-slate-700 px-2.5 py-1 text-xs text-slate-300">
          v1.0.0
        </span>
      </div>
    </aside>
  );
}
