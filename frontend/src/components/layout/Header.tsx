"use client";

import { Bell, ChevronRight, Search } from "lucide-react";
import { usePathname } from "next/navigation";

import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";

const routeConfig: Record<string, { title: string; breadcrumb: string[] }> = {
  "/dashboard": {
    title: "Dashboard",
    breadcrumb: ["SENTINEL", "Dashboard"],
  },
  "/inventory": {
    title: "Inventory Planner",
    breadcrumb: ["SENTINEL", "Operations", "Inventory Planner"],
  },
  "/decisions": {
    title: "Decision Cards",
    breadcrumb: ["SENTINEL", "Operations", "Decision Cards"],
  },
  "/suppliers": {
    title: "Supplier Risk Center",
    breadcrumb: ["SENTINEL", "Risk", "Supplier Risk Center"],
  },
};

export function Header() {
  const pathname = usePathname();
  const current = routeConfig[pathname] ?? {
    title: "Dashboard",
    breadcrumb: ["SENTINEL", "Dashboard"],
  };

  return (
    <header className="fixed left-60 right-0 top-0 z-30 border-b bg-background/90 backdrop-blur supports-[backdrop-filter]:bg-background/70">
      <div className="flex h-20 items-center justify-between gap-6 px-6">
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            {current.breadcrumb.map((segment, index) => (
              <div key={segment} className="flex items-center gap-2">
                {index > 0 ? <ChevronRight className="h-3.5 w-3.5" /> : null}
                <span>{segment}</span>
              </div>
            ))}
          </div>
          <div className="flex items-center gap-3">
            <h2 className="text-2xl font-semibold tracking-tight">{current.title}</h2>
            <Badge variant="outline" className="border-primary/30 bg-primary/10 text-primary">
              Live Demo
            </Badge>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <div className="relative hidden w-72 lg:block">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input className="pl-9" placeholder="Search SKUs, suppliers, alerts..." />
          </div>
          <button
            type="button"
            className="inline-flex h-10 w-10 items-center justify-center rounded-full border bg-card text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
            aria-label="Notifications"
          >
            <Bell className="h-4 w-4" />
          </button>
        </div>
      </div>
    </header>
  );
}
