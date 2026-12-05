"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useIsAdmin } from "@/lib/admin";
import { ThemeToggle } from "./theme-toggle";
import { YearEndReminder } from "./year-end-reminder";

interface TabDef {
  label: string;
  href: string | null; // null = locked / no link
  locked?: boolean;    // true = gated (CPF Millionaire without access)
}

function buildTabs(clientId: string, millionaire: boolean): TabDef[] {
  return [
    { label: "Overview",            href: `/clients/${clientId}` },
    { label: "Milestones",          href: `/clients/${clientId}/milestones` },
    { label: "Ordinary Account (OA)", href: `/clients/${clientId}/oa` },
    { label: "Special Account (SA)", href: `/clients/${clientId}/sa` },
    { label: "Medisave (MA)",       href: `/clients/${clientId}/medisave` },
    { label: "SRS",                 href: `/clients/${clientId}/srs` },
    { label: "Tax Relief Strategies", href: `/clients/${clientId}/optimisation` },
    { label: "CPF Millionaire",     href: millionaire ? `/clients/${clientId}/millionaire` : null, locked: !millionaire },
    { label: "Settings",            href: `/clients/${clientId}/settings` },
  ];
}

export function AppShell({
  clientId,
  clientName,
  specialAccess = false,
  children,
}: {
  clientId?: string;
  clientName?: string;
  specialAccess?: boolean;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  // CPF Millionaire is unlocked for the admin or members granted special access.
  // useIsAdmin subscribes to the token store, so the tab unlocks the moment the
  // admin signs in — the old effect only re-checked on a route change.
  const isAdmin = useIsAdmin();
  const millionaire = isAdmin || specialAccess;
  const tabs = clientId ? buildTabs(clientId, millionaire) : [];

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 bg-gradient-to-r from-[var(--color-primary)] to-[var(--color-accent)] text-white shadow-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-4 py-3 sm:px-6">
          <div className="min-w-0 truncate font-bold text-white">
            <Link href="/" className="hover:opacity-90 transition-opacity">CPF Builder</Link>
            {clientName && (
              <span className="text-white/80"> · {clientName}</span>
            )}
          </div>
          <div className="flex shrink-0 items-center gap-3">
            <Link
              href="/admin/policy"
              className="whitespace-nowrap text-sm text-white/80 hover:text-white transition-colors"
            >
              Policy admin
            </Link>
            <ThemeToggle />
          </div>
        </div>
        {clientId && (
          <nav
            className="mx-auto max-w-6xl overflow-x-auto px-4 sm:px-6"
            aria-label="Dashboard sections"
          >
            <ul className="flex gap-1 pb-2 text-sm">
              {tabs.map((tab) => {
                // Overview is exact match; others also exact
                const isActive = tab.href !== null && pathname === tab.href;
                return (
                  <li key={tab.label}>
                    {tab.href !== null ? (
                      <Link
                        href={tab.href}
                        aria-current={isActive ? "page" : undefined}
                        className={`inline-block whitespace-nowrap rounded-full px-4 py-1.5 transition-colors ${
                          isActive
                            ? "bg-white text-[var(--color-primary)] font-semibold"
                            : "text-white/80 hover:bg-white/15"
                        }`}
                      >
                        {tab.label}
                      </Link>
                    ) : (
                      <span
                        className="inline-block whitespace-nowrap rounded-full px-4 py-1.5 text-white/50 cursor-default select-none"
                        title={tab.locked ? "Granted access required — ask the administrator" : undefined}
                      >
                        {tab.label} {tab.locked ? "🔒" : "(soon)"}
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
          </nav>
        )}
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        <YearEndReminder clientId={clientId} />
        {children}
      </main>
    </div>
  );
}
