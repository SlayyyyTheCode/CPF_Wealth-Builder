/** Matched Retirement Savings Scheme (MRSS): CPF matches cash top-ups to a
 *  low-income Singapore Citizen's RA/SA dollar for dollar.
 *  Source: cpf.gov.sg "Matching grant for retirement", updated 20 Nov 2026.
 *  Eligibility is assessed by CPF each year from the previous year's data, so
 *  this is an indication, not a decision. */
export const MRSS = {
  maxGrantPerYear: 2_000,
  lifetimeLimit: 20_000,
  maxAvgMonthlyIncome: 4_000,
  maxAnnualValue: 21_000,
  minAge: 55,
} as const;

export type CheckStatus = "met" | "not-met" | "unknown";
export interface MrssCheck { label: string; status: CheckStatus; detail: string }

export interface MrssInput {
  year: number;
  dobYear: number;
  residency: "citizen" | "pr" | "foreigner";
  /** RA + SA balance. The SA is closed from 55, so for the 55+ this is the RA. */
  retirementSavings: number;
  monthlyIncome: number;
  /** Basic Retirement Sum for the year (from policy). */
  brs: number;
}

export function mrssChecks(i: MrssInput): MrssCheck[] {
  const age = i.year - i.dobYear; // age as at 31 December
  return [
    {
      label: "Singapore Citizen",
      status: i.residency === "citizen" ? "met" : "not-met",
      detail: "PRs and foreigners are not eligible.",
    },
    {
      label: `Aged ${MRSS.minAge}+ at 31 Dec ${i.year}`,
      status: age >= MRSS.minAge ? "met" : "not-met",
      detail: age >= MRSS.minAge ? `Age ${age}.` : `Age ${age}. Under 55 only with an MSF-verified disability.`,
    },
    {
      label: "RA/SA savings below the Basic Retirement Sum",
      status: i.retirementSavings < i.brs ? "met" : "not-met",
      detail: `Needs under $${i.brs.toLocaleString("en-SG")}; you have $${Math.round(i.retirementSavings).toLocaleString("en-SG")}.`,
    },
    {
      label: `Average monthly income not above $${MRSS.maxAvgMonthlyIncome.toLocaleString("en-SG")}`,
      status: i.monthlyIncome <= MRSS.maxAvgMonthlyIncome ? "met" : "not-met",
      detail: `Your monthly wage is $${Math.round(i.monthlyIncome).toLocaleString("en-SG")}. CPF uses the previous year's data.`,
    },
    {
      label: `Home with an annual value up to $${MRSS.maxAnnualValue.toLocaleString("en-SG")}`,
      status: "unknown",
      detail: "Not held by this app. Check your property's annual value.",
    },
    {
      label: "Owns no more than one property",
      status: "unknown",
      detail: "Not held by this app.",
    },
  ];
}

export type MrssVerdict = "unlikely" | "possible";
/** "unlikely" as soon as any check we can run fails; otherwise "possible"
 *  (the property checks always need confirming with CPF). */
export const mrssVerdict = (checks: MrssCheck[]): MrssVerdict =>
  checks.some((c) => c.status === "not-met") ? "unlikely" : "possible";

/** Grant for a cash top-up in a year: dollar for dollar up to the yearly cap and
 *  what is left of the lifetime limit. */
export const mrssGrant = (topup: number, receivedSoFar = 0): number =>
  Math.max(0, Math.min(topup, MRSS.maxGrantPerYear, MRSS.lifetimeLimit - receivedSoFar));
