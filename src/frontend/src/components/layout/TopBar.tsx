import { useEffect, useState } from "react";
import { Menu, Moon, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useEngineInfo, useTestHistory } from "@/hooks/useSentinel";
import type { Theme } from "@/hooks/useTheme";

function UtcClock() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);
  return (
    <span data-testid="topbar-clock" className="font-mono text-xs tabular-nums text-muted-foreground">
      {now.toISOString().slice(11, 19)} UTC
    </span>
  );
}

interface TopBarProps {
  theme: Theme;
  onToggleTheme: () => void;
  onOpenNav: () => void;
}

export function TopBar({ theme, onToggleTheme, onOpenNav }: TopBarProps) {
  const engine = useEngineInfo();
  const history = useTestHistory();
  const lastRun = history.isError ? undefined : history.data?.items[0];

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b bg-background/85 px-4 backdrop-blur-md lg:px-8">
      <Button variant="ghost" size="icon-sm" className="lg:hidden" aria-label="Open navigation" onClick={onOpenNav} data-testid="topbar-open-nav">
        <Menu />
      </Button>
      <div className="flex min-w-0 items-center gap-2 text-xs">
        <span className="hidden font-semibold uppercase tracking-[0.18em] text-muted-foreground sm:inline">Engine</span>
        <span data-testid="topbar-engine-version" className="rounded border px-1.5 py-0.5 font-mono text-[11px]">
          {engine.data && !engine.isError ? `v${engine.data.engine_version} · registry ${engine.data.registry_version}` : "engine offline"}
        </span>
      </div>
      <div className="ml-auto flex items-center gap-4">
        <span data-testid="topbar-invariant-status" className="hidden items-center gap-1.5 text-xs md:flex">
          <span
            aria-hidden
            className={`size-2 rounded-full ${lastRun ? (lastRun.failed === 0 ? "bg-ok" : "bg-sev-critical") : "bg-muted-foreground"}`}
          />
          {lastRun ? `Last suite ${lastRun.passed}/${lastRun.total} passed` : "No suite run yet"}
        </span>
        <UtcClock />
        <Button
          variant="outline"
          size="icon-sm"
          onClick={onToggleTheme}
          aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          data-testid="theme-toggle"
        >
          {theme === "dark" ? <Sun /> : <Moon />}
        </Button>
      </div>
    </header>
  );
}
