"use client";
import Link from "next/link";
import { useState, useSyncExternalStore } from "react";
import { confirmPasswordReset } from "@/lib/api";

// The token travels in the #fragment, which is never sent to a server.
const subscribe = (cb: () => void) => {
  window.addEventListener("hashchange", cb);
  return () => window.removeEventListener("hashchange", cb);
};
const readToken = () => new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "";

export default function ResetPasswordPage() {
  const token = useSyncExternalStore(subscribe, readToken, () => null);
  const [pw, setPw] = useState("");
  const [again, setAgain] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [memberId, setMemberId] = useState<number | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (pw !== again) { setErr("The two passwords don't match."); return; }
    setBusy(true); setErr(null);
    try {
      const r = await confirmPasswordReset(token ?? "", pw);
      setMemberId(r.member_id);
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const field = "mt-1 w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col items-center justify-center px-4">
      <div className="w-full rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-[var(--shadow-card)]">
        <h1 className="text-lg font-bold">Reset password</h1>
        {memberId !== null ? (
          <p role="status" className="mt-2 text-sm">
            Password changed.{" "}
            <Link href={`/clients/${memberId}`} className="font-semibold text-[var(--color-primary)] underline">
              Sign in with your new password
            </Link>
          </p>
        ) : token === "" ? (
          <p role="alert" className="mt-2 text-sm text-[var(--color-error)]">
            This page needs the link from your reset email.
          </p>
        ) : (
          <form onSubmit={submit}>
            <label className="mt-3 block text-sm">
              New password (at least 8 characters)
              <input type="password" autoComplete="new-password" minLength={8} maxLength={72} required
                className={field} value={pw} onChange={(e) => setPw(e.target.value)} />
            </label>
            <label className="mt-3 block text-sm">
              Repeat new password
              <input type="password" autoComplete="new-password" minLength={8} maxLength={72} required
                className={field} value={again} onChange={(e) => setAgain(e.target.value)} />
            </label>
            {err && <p role="alert" className="mt-2 text-sm text-[var(--color-error)]">{err}</p>}
            <button type="submit" disabled={busy || !token}
              className="mt-4 rounded-full bg-[var(--color-primary)] px-5 py-2 text-sm font-semibold text-white disabled:opacity-50">
              {busy ? "Saving…" : "Set new password"}
            </button>
          </form>
        )}
        <p className="mt-4 text-sm">
          <Link href="/" className="text-[var(--color-muted)] hover:underline">← Back to clients</Link>
        </p>
      </div>
    </div>
  );
}
