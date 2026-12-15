"""Singapore resident income-tax brackets (2026 / YA2024+) and RSTU caps.
Seed source; stored in PolicySnapshot and read by the tax engine."""

# Ordered progressive bands. `upper` is the band's upper bound of chargeable
# income (None = no upper bound). `rate` applies to income within the band.
INCOME_TAX_2026 = [
    {"upper": 20000, "rate": 0.0},
    {"upper": 30000, "rate": 0.02},
    {"upper": 40000, "rate": 0.035},
    {"upper": 80000, "rate": 0.07},
    {"upper": 120000, "rate": 0.115},
    {"upper": 160000, "rate": 0.15},
    {"upper": 200000, "rate": 0.18},
    {"upper": 240000, "rate": 0.19},
    {"upper": 280000, "rate": 0.195},
    {"upper": 320000, "rate": 0.20},
    {"upper": 500000, "rate": 0.22},
    {"upper": 1000000, "rate": 0.23},
    {"upper": None, "rate": 0.24},
]

# self/family/combined: yearly tax-relief caps for cash top-ups (CPF "How much tax
# relief can I enjoy when I make cash top-ups"). annual_limit: the CPF Annual
# Limit, which caps mandatory contributions + all top-ups per recipient per
# calendar year (CPF "Top up your OA, SA and MediSave"; = 37% x $102,000).
RSTU_CAPS_2026 = {"self": 8000, "family": 8000, "combined": 16000, "annual_limit": 37740}

# Supplementary Retirement Scheme. Foreigners get the higher $35,700 cap
# *because* they receive no CPF (and thus no CPF relief) — this asymmetry is
# intentional policy, not a bug. Do not "normalise" the two caps.
SRS_2026 = {
    "cap_citizen_pr": 15300,
    "cap_foreigner": 35700,
    "personal_relief_cap": 80000,   # YA2026+ ceiling on total personal reliefs
    "taxable_fraction": 0.5,        # fraction of each SRS withdrawal that is taxable
    "premature_penalty": 0.05,      # 5% penalty on withdrawals before retirement age
    "withdrawal_years": 10,         # tax-free spread window from first withdrawal
    # Raised 63 -> 64 on 1 Jul 2026 (next step: 65 by 2030). NOTE: an SRS
    # account locks its penalty-free withdrawal age to the statutory retirement
    # age prevailing at the member's FIRST contribution, and keeps it for life —
    # so accounts opened before 1 Jul 2026 stay at 63. This is the default for a
    # NEW account; the UI lets the member override it.
    "statutory_retirement_age": 64,
}
