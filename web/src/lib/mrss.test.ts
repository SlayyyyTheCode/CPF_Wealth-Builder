import { describe, expect, it } from "vitest";
import { MRSS, mrssChecks, mrssGrant, mrssVerdict, type MrssInput } from "@/lib/mrss";

const base: MrssInput = {
  year: 2026, dobYear: 1968, residency: "citizen",
  retirementSavings: 60_000, monthlyIncome: 3_000, brs: 110_200,
};
const status = (i: MrssInput, startsWith: string) =>
  mrssChecks(i).find((c) => c.label.startsWith(startsWith))!.status;

describe("MRSS eligibility indication", () => {
  it("passes every check it can run for a low-income citizen aged 58", () => {
    const checks = mrssChecks(base);
    expect(checks.filter((c) => c.status === "not-met")).toEqual([]);
    expect(mrssVerdict(checks)).toBe("possible");
  });
  it("leaves the two property checks for the member to confirm", () => {
    expect(mrssChecks(base).filter((c) => c.status === "unknown")).toHaveLength(2);
  });
  it("rejects PRs and foreigners", () => {
    for (const r of ["pr", "foreigner"] as const) {
      expect(status({ ...base, residency: r }, "Singapore Citizen")).toBe("not-met");
      expect(mrssVerdict(mrssChecks({ ...base, residency: r }))).toBe("unlikely");
    }
  });
  it("age is judged at 31 December of the year", () => {
    expect(status({ ...base, dobYear: 1971 }, "Aged 55")).toBe("met");     // 55 this year
    expect(status({ ...base, dobYear: 1972 }, "Aged 55")).toBe("not-met"); // 54
  });
  it("savings must be below the BRS, not equal to it", () => {
    expect(status({ ...base, retirementSavings: 110_199 }, "RA/SA")).toBe("met");
    expect(status({ ...base, retirementSavings: 110_200 }, "RA/SA")).toBe("not-met");
  });
  it("income of $4,000 passes, $4,001 does not", () => {
    expect(status({ ...base, monthlyIncome: 4_000 }, "Average monthly")).toBe("met");
    expect(status({ ...base, monthlyIncome: 4_001 }, "Average monthly")).toBe("not-met");
  });
});

describe("MRSS grant", () => {
  it("matches dollar for dollar up to $2,000 a year", () => {
    expect(mrssGrant(500)).toBe(500);
    expect(mrssGrant(2_000)).toBe(2_000);
    expect(mrssGrant(8_000)).toBe(MRSS.maxGrantPerYear);
  });
  it("never exceeds what is left of the $20,000 lifetime limit", () => {
    expect(mrssGrant(2_000, 19_000)).toBe(1_000);
    expect(mrssGrant(2_000, 20_000)).toBe(0);
  });
  it("is never negative", () => {
    expect(mrssGrant(-50)).toBe(0);
  });
});
