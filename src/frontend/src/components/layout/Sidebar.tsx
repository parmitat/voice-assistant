import { NavLink } from "react-router-dom";
import { Cpu, Gauge, GitFork, Headphones, LayoutDashboard, ShieldAlert, ShieldCheck } from "lucide-react";
import { cn } from "@/lib/utils";

const NAV = [
  { label: "Overview", path: "/", icon: LayoutDashboard, testId: "nav-overview" },
  { label: "Call Audit Explorer", path: "/calls", icon: Headphones, testId: "nav-calls" },
  { label: "Policy Management", path: "/policies", icon: ShieldAlert, testId: "nav-policies" },
  { label: "Invariant Test Lab", path: "/invariants", icon: Cpu, testId: "nav-invariants" },
  { label: "Policy Mutation Lab", path: "/mutation-lab", icon: GitFork, testId: "nav-mutation-lab" },
  { label: "Performance Lab", path: "/performance-lab", icon: Gauge, testId: "nav-performance-lab" },
];

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Primary" className="flex h-full flex-col gap-1 bg-sidebar px-3 py-5 text-sidebar-foreground">
      <div className="mb-6 flex items-center gap-2.5 px-2" data-testid="brand">
        <span className="flex size-8 items-center justify-center rounded-md bg-primary text-primary-foreground">
          <ShieldCheck className="size-4.5" aria-hidden />
        </span>
        <div className="leading-tight">
          <p className="font-heading text-[15px] font-bold tracking-tight">SentinelTrace</p>
          <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">Audit Engine</p>
        </div>
      </div>
      <p className="px-2 pb-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">Workspace</p>
      {NAV.map((item) => (
        <NavLink
          key={item.path}
          to={item.path}
          end={item.path === "/"}
          onClick={onNavigate}
          data-testid={item.testId}
          className={({ isActive }) =>
            cn(
              "group flex items-center gap-3 rounded-md border-l-2 px-2.5 py-2 text-sm transition-[background-color,color,border-color] duration-150",
              isActive
                ? "border-primary bg-sidebar-accent font-medium text-sidebar-accent-foreground"
                : "border-transparent text-muted-foreground hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
            )
          }
        >
          <item.icon className="size-4 shrink-0" aria-hidden />
          {item.label}
        </NavLink>
      ))}
      <div className="mt-auto rounded-md border border-sidebar-border p-3 text-[11px] leading-relaxed text-muted-foreground">
        Simulated transcript auditing. Input is structured text — no live speech recognition.
      </div>
    </nav>
  );
}
