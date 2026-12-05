import { describe, expect, it } from "vitest";
import { yearEndReminderYear } from "@/lib/year-end";

describe("yearEndReminderYear", () => {
  it("is on through November and December", () => {
    expect(yearEndReminderYear(new Date("2026-11-01T09:00:00+08:00"))).toBe(2026);
    expect(yearEndReminderYear(new Date("2026-12-31T23:59:00+08:00"))).toBe(2026);
  });
  it("is off the rest of the year", () => {
    expect(yearEndReminderYear(new Date("2026-10-31T23:59:00+08:00"))).toBeNull();
    expect(yearEndReminderYear(new Date("2027-06-15T12:00:00+08:00"))).toBeNull();
  });
  it("follows Singapore time, not the viewer's or UTC", () => {
    // 16:30 UTC on 31 Dec is already 1 Jan in Singapore.
    expect(yearEndReminderYear(new Date("2026-12-31T16:30:00Z"))).toBeNull();
    // 16:30 UTC on 31 Oct is already 1 Nov in Singapore.
    expect(yearEndReminderYear(new Date("2026-10-31T16:30:00Z"))).toBe(2026);
  });
});
