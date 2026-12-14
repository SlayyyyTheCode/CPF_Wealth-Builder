import type { MemberSummary, Member, NewMember, SimRun, Analysis, IngestResult, SnapshotListItem, MemberUpdate, TaxEstimate, TaxRelief, Residency, SrsWithdrawal } from "@/lib/types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const TOKEN_KEY = "cpf_token";

// localStorage so the admin session survives tab close / refresh (sessionStorage
// dropped it, forcing re-login and "can't save").
export const getToken = (): string | null =>
  typeof window === "undefined" ? null : localStorage.getItem(TOKEN_KEY);

// The token is external state that React components render from, so expose it
// as a subscribable store (consumed via useSyncExternalStore in useIsAdmin).
// Reading it in an effect instead meant a component only noticed a login on its
// next render pass — the nav tabs, for instance, stayed locked until the user
// navigated. localStorage's own `storage` event only fires in OTHER tabs, so
// same-tab writes must notify explicitly.
const _tokenListeners = new Set<() => void>();
const _notifyToken = () => _tokenListeners.forEach((l) => l());

export function subscribeToken(cb: () => void): () => void {
  _tokenListeners.add(cb);
  if (typeof window !== "undefined") window.addEventListener("storage", cb);
  return () => {
    _tokenListeners.delete(cb);
    if (typeof window !== "undefined") window.removeEventListener("storage", cb);
  };
}

export const setToken = (t: string) => { localStorage.setItem(TOKEN_KEY, t); _notifyToken(); };
export const clearToken = () => { localStorage.removeItem(TOKEN_KEY); _notifyToken(); };

// Per-client access tokens (issued on a correct member password). Held only in
// memory — wiped on a page refresh/reload, so a protected client must re-enter
// its password every time the page is reloaded.
const _memberTokens = new Map<number, string>();
export const setMemberToken = (id: number, t: string) => { _memberTokens.set(id, t); };
export const getMemberToken = (id: number): string | null => _memberTokens.get(id) ?? null;

// ── inactivity auto-lock ──────────────────────────────────────────────────────
// After 30 minutes without any API activity, drop BOTH the admin session and
// every unlocked member token, forcing a re-login. Checked lazily on the next
// call: the first request after the idle window goes out unauthenticated, the
// server 401s, and the existing login / password gates take over. The member
// tokens themselves also expire server-side after 30 minutes as a backstop.
const INACTIVITY_LIMIT_MS = 30 * 60 * 1000;
const LAST_ACTIVITY_KEY = "cpf_last_activity";

function enforceInactivityLock() {
  if (typeof window === "undefined") return;
  const now = Date.now();
  try {
    const last = Number(sessionStorage.getItem(LAST_ACTIVITY_KEY) ?? 0);
    if (last > 0 && now - last > INACTIVITY_LIMIT_MS) {
      clearToken();            // admin must sign in again
      _memberTokens.clear();   // protected clients re-lock
    }
    sessionStorage.setItem(LAST_ACTIVITY_KEY, String(now));
  } catch { /* sessionStorage unavailable — skip; server-side expiry still applies */ }
}

// ── tiny client cache: reuse one projection/member/policy across tab switches ──
const _cache = new Map<string, Promise<unknown>>();
// Resolved values kept alongside the promise so a tab can read warm data
// *synchronously* on mount (no skeleton flash when switching tabs).
const _settled = new Map<string, unknown>();

// A page reload wipes this whole in-memory cache — every "first re-open"
// pays a fresh round-trip even mid-session. Rehydrate from sessionStorage,
// but ONLY for keys that are safe to persist unauthenticated: the roster
// (server already masks protected members' balances for non-admins — see
// list_members in member.py) and policy (public reference data). Per-member
// profile/simulation/analysis are gated server-side by a memory-only token
// that's deliberately wiped on reload (auto-lock security requirement) —
// persisting those would let a reload skip re-entering the client password.
const SS_PREFIX = "cpf_cache:";
const persistable = (key: string) => key === "members" || key.startsWith("policy:");

function loadPersisted() {
  if (typeof window === "undefined") return;
  try {
    for (const k of Object.keys(sessionStorage)) {
      if (!k.startsWith(SS_PREFIX)) continue;
      const key = k.slice(SS_PREFIX.length);
      const raw = sessionStorage.getItem(k);
      if (raw == null) continue;
      const v = JSON.parse(raw);
      _settled.set(key, v);
      _cache.set(key, Promise.resolve(v));
    }
  } catch { /* sessionStorage unavailable/corrupt — skip, falls back to network */ }
}
loadPersisted();

function persist(key: string, v: unknown) {
  if (typeof window === "undefined" || !persistable(key)) return;
  try { sessionStorage.setItem(SS_PREFIX + key, JSON.stringify(v)); } catch { /* quota — skip */ }
}

function cached<T>(key: string, fn: () => Promise<T>): Promise<T> {
  if (!_cache.has(key)) {
    _cache.set(
      key,
      fn()
        .then((v) => { _settled.set(key, v); persist(key, v); return v; })
        .catch((e) => { _cache.delete(key); throw e; }),
    );
  }
  return _cache.get(key) as Promise<T>;
}
/** Synchronously read an already-resolved cached value, else null. */
function peek<T>(key: string): T | null {
  return (_settled.get(key) as T) ?? null;
}
function invalidate(prefix: string) {
  for (const k of _cache.keys()) if (k.startsWith(prefix)) _cache.delete(k);
  for (const k of _settled.keys()) if (k.startsWith(prefix)) _settled.delete(k);
  if (typeof window !== "undefined") {
    try {
      for (const k of Object.keys(sessionStorage)) {
        if (k.startsWith(SS_PREFIX) && k.slice(SS_PREFIX.length).startsWith(prefix)) sessionStorage.removeItem(k);
      }
    } catch { /* ignore */ }
  }
}
function invalidateMember(id: number) {
  invalidate(`member:${id}`);
  invalidate(`sim:${id}:`);
  invalidate(`analysis:${id}:`);
  invalidate("members");
}

// Prefer the admin token (superuser); else fall back to the member-access token
// for the client being addressed, so protected-profile calls carry their token.
function authHeaders(json = false, memberId?: number): Record<string, string> {
  enforceInactivityLock();
  const h: Record<string, string> = {};
  if (json) h["Content-Type"] = "application/json";
  const t = getToken() ?? (memberId != null ? getMemberToken(memberId) : null);
  if (t) h["Authorization"] = `Bearer ${t}`;
  return h;
}

export async function apiGet<T>(path: string, memberId?: number): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { cache: "no-store", headers: authHeaders(false, memberId) });
  if (!res.ok) throw new Error(`GET ${path} failed: ${res.status}`);
  return res.json() as Promise<T>;
}

export async function apiPost<T>(path: string, body: unknown, memberId?: number): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: authHeaders(true, memberId),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`POST ${path} failed: ${res.status}`);
  return res.json() as Promise<T>;
}

export async function apiPut<T>(path: string, body: unknown, memberId?: number): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: "PUT",
    headers: authHeaders(true, memberId),
    body: JSON.stringify(body),
  });
  if (res.status === 401) { clearToken(); throw new Error("Session expired — sign in as administrator again."); }
  if (!res.ok) throw new Error(`PUT ${path} failed: ${res.status}`);
  return res.json() as Promise<T>;
}

export async function apiDelete(path: string): Promise<void> {
  const res = await fetch(`${BASE}${path}`, { method: "DELETE", headers: authHeaders() });
  if (res.status === 401) { clearToken(); throw new Error("Session expired — sign in as administrator again."); }
  if (!res.ok) throw new Error(`DELETE ${path} failed: ${res.status}`);
}

/** Admin login — stores JWT on success, throws on bad credentials. */
export async function adminLogin(username: string, password: string): Promise<void> {
  const res = await fetch(`${BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) throw new Error(res.status === 401 ? "Invalid ID or password." : `Login failed: ${res.status}`);
  const data = (await res.json()) as { access_token: string };
  setToken(data.access_token);
}

export const listMembers = () => cached("members", () => apiGet<MemberSummary[]>("/members"));
/** Synchronous warm-cache read for the roster — survives a reload via
 *  sessionStorage (see `persist`/`loadPersisted` above), so the home page
 *  can paint the client grid on its first frame instead of a skeleton. */
export const peekMembers = () => peek<MemberSummary[]>("members");
export const deleteMember = (id: number) =>
  apiDelete(`/members/${id}`).then(() => invalidateMember(id));
export const getMember = (id: number) =>
  cached(`member:${id}`, () => apiGet<Member>(`/members/${id}`, id));
export const createMember = (m: NewMember) =>
  apiPost<Member>("/members", m).then((r) => { invalidate("members"); return r; });
// Dashboard projections are read-only — persist:false skips the DB write. Cached
// so switching tabs (Overview/Milestones/Medisave/SA) reuses one result.
export const simulate = (id: number, end_age = 90) =>
  cached(`sim:${id}:${end_age}`, () =>
    apiPost<SimRun>(`/members/${id}/simulate`, { end_age, persist: false }, id));
// Optimisation tab's default analysis params — shared so warmClient's
// prefetch lands under the same cache key the page itself requests.
export const DEFAULT_ANALYSIS_PARAMS = { annual_assessable_income: 0, payout_age: 65, end_age: 90 };
export const getAnalysis = (id: number, body: Record<string, unknown> = {}) =>
  cached(`analysis:${id}:${JSON.stringify(body)}`, () =>
    apiPost<Analysis>(`/members/${id}/analysis`, body, id));

// Synchronous warm-cache reads — let a page render with data already on its
// first frame (set by warmClient on entering the client), skipping the loading
// skeleton on tab switches.
export const peekSim = (id: number, end_age = 91) => peek<SimRun>(`sim:${id}:${end_age}`);
export const peekMember = (id: number) => peek<Member>(`member:${id}`);
export const peekPolicy = (year: number) => peek<Record<string, unknown>>(`policy:${year}`);
export const peekAnalysis = (id: number, body: Record<string, unknown> = DEFAULT_ANALYSIS_PARAMS) =>
  peek<Analysis>(`analysis:${id}:${JSON.stringify(body)}`);

interface Bootstrap {
  year: number;
  member: Member;
  simulation: SimRun | null;
  analysis: Analysis | null;
  policy: Record<string, unknown> | null;
}

// Kick off every read-only cross-tab call as early as possible (on entering a
// client) so every tab reuses one cached result instead of paying its own
// round-trip on first visit.
//
// Cold path: ONE request (/members/{id}/bootstrap) fills the member, projection,
// analysis and policy cache entries. Four parallel requests each pay their own
// serverless cold start and DB connect; one pays it once. If any of those keys
// is already cached or in flight (a tab got there first, or a prior warm), fall
// back to topping up the missing ones individually so nothing is fetched twice.
export function warmClient(id: number) {
  const year = new Date().getFullYear();
  const analysisKey = `analysis:${id}:${JSON.stringify(DEFAULT_ANALYSIS_PARAMS)}`;
  const keys = [`member:${id}`, `sim:${id}:91`, `policy:${year}`, analysisKey];
  if (keys.some((k) => _cache.has(k))) {
    getMember(id).catch(() => {});
    simulate(id, 91).catch(() => {});
    getActivePolicy(year).catch(() => {});
    getAnalysis(id, DEFAULT_ANALYSIS_PARAMS).catch(() => {});
    return;
  }
  const boot = apiGet<Bootstrap>(`/members/${id}/bootstrap`, id);
  // A null slot (that projection couldn't run, or the server's calendar year
  // differs from the browser's) falls back to the normal individual request.
  cached(keys[0], () => boot.then((b) => b.member)).catch(() => {});
  cached(keys[1], () => boot.then((b) => b.simulation ?? apiPost<SimRun>(
    `/members/${id}/simulate`, { end_age: 91, persist: false }, id))).catch(() => {});
  cached(keys[2], () => boot.then((b) => (b.year === year && b.policy) ||
    apiGet<Record<string, unknown>>(`/policy/active?year=${year}`))).catch(() => {});
  cached(keys[3], () => boot.then((b) => b.analysis ?? apiPost<Analysis>(
    `/members/${id}/analysis`, DEFAULT_ANALYSIS_PARAMS, id))).catch(() => {});
}

export async function ingestPolicy(file: File): Promise<IngestResult> {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(`${BASE}/policy/ingest`, { method: "POST", body: fd });
  if (!res.ok) throw new Error(`Ingest failed: ${res.status}`);
  return res.json() as Promise<IngestResult>;
}
export const listSnapshots = () => apiGet<SnapshotListItem[]>("/policy/snapshots");
export const getActivePolicy = (year: number) =>
  cached(`policy:${year}`, () => apiGet<Record<string, unknown>>(`/policy/active?year=${year}`));
export const createSnapshot = (body: Record<string, unknown>) =>
  apiPost<{ id: number }>("/policy/snapshots", body);
export const approveSnapshot = (id: number) =>
  apiPost<{ id: number; status: string }>(`/policy/snapshots/${id}/approve`, {});

// These two surface the server's own wording ("link expired", "not set up yet").
async function postForMessage<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = await res.json().then((j: { detail?: unknown }) => j.detail).catch(() => null);
    throw new Error(typeof detail === "string" ? detail : `Request failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}
export const forgotPassword = (id: number) =>
  postForMessage<{ sent: boolean }>(`/members/${id}/forgot-password`, {});
export const confirmPasswordReset = (token: string, password: string) =>
  postForMessage<{ reset: boolean; member_id: number }>("/password-reset/confirm", { token, password });

export const verifyMemberPassword = async (id: number, password: string) => {
  const r = await apiPost<{ ok: boolean; token?: string | null }>(`/members/${id}/verify-password`, { password });
  if (r.ok && r.token) setMemberToken(id, r.token);  // unlock subsequent calls
  return r;
};
export const updateMember = (id: number, body: MemberUpdate) =>
  apiPut<Member>(`/members/${id}`, body, id).then((r) => { invalidateMember(id); return r; });
export const simulateWhatIf = (id: number, body: Record<string, unknown>) =>
  apiPost<SimRun>(`/members/${id}/simulate`, body, id);
export const taxEstimate = (income: number, deduction: number) =>
  apiPost<TaxEstimate>("/tax/estimate", { income, deduction });
export const taxReliefCalc = (body: { income: number; rstu_self?: number; rstu_family?: number; voluntary_cpf?: number; srs_contribution?: number; residency?: Residency }) =>
  apiPost<TaxRelief>("/tax/relief", body);
export const srsWithdrawal = (body: { balance: number; annual_income?: number }) =>
  apiPost<SrsWithdrawal>("/srs/withdrawal", body);
