import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const YEAR = new Date().getFullYear();
const boot = (over: Record<string, unknown> = {}) => ({
  year: YEAR,
  member: { id: 1, name: "A" },
  simulation: { id: 0, result: { years: [] } },
  analysis: { scenarios: {}, strategies: [] },
  policy: { effective_year: YEAR, frs: 1 },
  ...over,
});
const json = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  vi.resetModules(); // api.ts keeps its cache at module scope
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

const urls = () => fetchMock.mock.calls.map((c) => String(c[0]));

describe("warmClient", () => {
  it("fills member, projection, policy and analysis from ONE request", async () => {
    fetchMock.mockImplementation(() => json(boot()));
    const api = await import("@/lib/api");
    api.warmClient(1);

    const [m, s, p, a] = await Promise.all([
      api.getMember(1), api.simulate(1, 91), api.getActivePolicy(YEAR),
      api.getAnalysis(1, api.DEFAULT_ANALYSIS_PARAMS),
    ]);
    expect(m).toEqual({ id: 1, name: "A" });
    expect(s).toEqual(boot().simulation);
    expect(p).toEqual(boot().policy);
    expect(a).toEqual(boot().analysis);
    expect(urls()).toHaveLength(1);
    expect(urls()[0]).toContain("/members/1/bootstrap");
  });

  it("falls back to the individual call for a projection the server couldn't run", async () => {
    fetchMock.mockImplementation((u: string) =>
      String(u).includes("/bootstrap")
        ? json(boot({ simulation: null }))
        : json({ id: 0, result: { years: [1] } }));
    const api = await import("@/lib/api");
    api.warmClient(1);
    expect((await api.simulate(1, 91) as unknown as { result: unknown }).result).toEqual({ years: [1] });
    expect(urls().filter((u) => u.includes("/simulate"))).toHaveLength(1);
  });

  it("does not re-request keys a tab already fetched", async () => {
    fetchMock.mockImplementation(() => json({ id: 0, result: { years: [] } }));
    const api = await import("@/lib/api");
    const first = api.simulate(1, 91); // a tab got there first
    api.warmClient(1);
    await first;
    expect(urls().filter((u) => u.includes("/simulate"))).toHaveLength(1);
    expect(urls().some((u) => u.includes("/bootstrap"))).toBe(false);
  });

  it("surfaces a 401 from the gate on the member key so the layout can lock", async () => {
    fetchMock.mockImplementation(() => json({ detail: "protected" }, 401));
    const api = await import("@/lib/api");
    api.warmClient(1);
    await expect(api.getMember(1)).rejects.toThrow(/401/);
  });
});
