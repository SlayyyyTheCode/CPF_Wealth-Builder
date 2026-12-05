/** Year-end tax reminder window. Contributions and donations count for the
 *  calendar year they're made in, so the reminder runs November–December,
 *  judged on Singapore time, and disappears by itself on 1 January. */
export function yearEndReminderYear(now: Date): number | null {
  const parts = new Intl.DateTimeFormat("en-SG", {
    timeZone: "Asia/Singapore",
    year: "numeric",
    month: "numeric",
  }).formatToParts(now);
  const get = (type: string) => Number(parts.find((p) => p.type === type)?.value);
  return get("month") >= 11 ? get("year") : null;
}
