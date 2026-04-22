"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AlertTriangle, LayoutDashboard, ListChecks, Package, Settings2, ShieldCheck, UserCircle2 } from "lucide-react";

import { cn } from "@/lib/utils";

const navigation = [
  {
    href: "/dashboard",
    label: "Dashboard",
    icon: LayoutDashboard,
  },
  {
    href: "/inventory",
    label: "Inventory Planner",
    icon: Package,
  },
  {
    href: "/decisions",
    label: "Decision Cards",
    icon: ListChecks,
  },
  {
    href: "/suppliers",
    label: "Supplier Risk Center",
    icon: AlertTriangle,
  },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="fixed left-0 top-0 z-40 flex h-screen w-60 flex-col border-r bg-card/95 px-4 py-5 backdrop-blur">
      <div className="mb-8 flex items-center gap-3 px-2">
        <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-primary/15 text-primary">
          <ShieldCheck className="h-6 w-6" />
        </div>
        <div>
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-muted-foreground">SENTINEL</p>
          <p className="text-base font-semibold">Supply Chain AI</p>
        </div>
      </div>

      <nav className="flex flex-1 flex-col gap-2">
        {navigation.map((item) => {
          const isActive = pathname === item.href;

          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-full px-4 py-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground",
                isActive && "bg-primary text-primary-foreground hover:bg-primary/90 hover:text-primary-foreground",
              )}
            >
              <item.icon className="h-4 w-4" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="space-y-4 border-t border-border/80 pt-4">
        <button
          type="button"
          className="flex w-full items-center gap-3 rounded-full px-4 py-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
        >
          <Settings2 className="h-4 w-4" />
          <span>Settings</span>
        </button>
        <div className="flex items-center gap-3 rounded-2xl border bg-background/60 px-3 py-3">
          <UserCircle2 className="h-9 w-9 text-muted-foreground" />
          <div>
            <p className="text-sm font-semibold">AI Trainee Engineer</p>
            <p className="text-xs text-muted-foreground">sentinel@enterprise.ai</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
