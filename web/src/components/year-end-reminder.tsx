"use client";
import Link from "next/link";
import { useSyncExternalStore } from "react";
import { yearEndReminderYear } from "@/lib/year-end";

const noSubscribe = () => () => {};

export function YearEndReminder({ clientId }: { clientId?: string }) {
  // Server snapshot is null so a build or cache from another month can't leak
  // the banner into the HTML; the browser decides after hydration.
  const year = useSyncExternalStore(noSubscribe, () => yearEndReminderYear(new Date()), () => null);
  if (year === null) return null;
  return (
    <div
      role="note"
      className="mb-4 rounded-xl border border-[var(--color-primary)] bg-[var(--color-surface-raised)] p-3 text-sm"
    >
      <p className="font-semibold">Act before 31 December {year} to save tax</p>
      <p className="mt-1 text-[var(--color-muted)]">
        Top up your SRS account, make a CPF cash top-up (SA/RA or MediSave), or donate to an
        approved charity (IPC) before the year ends so it counts for this year&apos;s tax. Your SRS
        bank may have an earlier cut-off.{" "}
        {clientId && (
          <Link
            href={`/clients/${clientId}/optimisation`}
            className="font-semibold text-[var(--color-primary)] underline"
          >
            See Tax Relief Strategies
          </Link>
        )}
      </p>
    </div>
  );
}
