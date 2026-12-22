"""Draft a balanced double-entry journal (integer pence) from an extracted document.

Purchases:  Dr expense (per VAT code) net, Dr 2200 VAT control VAT, Cr bank/cash/creditors.
Sales:      Dr 1100 Debtors gross, Cr 4000 Sales net (per VAT code), Cr 2200 VAT control VAT.
Supplier credit notes: the purchase journal of the same amounts (sign ignored: credit notes are often printed
            negative) with every line on the other side: Dr creditors/bank, Cr expense, Cr 2200 VAT control.
            app/approve.py posts it as a reversal, so the VAT return counts it against purchases.

VAT codes: 20%->S, 5%->R, 0%->Z, rate null or no supplier VAT number->N, non-GBP->O.
For N and O the VAT is not reclaimable, so on purchases it is folded into the expense.

The balancing leg is computed from the debit/credit legs, so the draft always balances
even when the printed totals do not; ARITH_* checks flag that case for review.
"""

from __future__ import annotations

from collections import defaultdict
from enum import StrEnum

from app.checks import normalise_vat_number, p
from app.region import UK_RULES, TaxRules
from app.schemas import MILEAGE_CATEGORY, ExtractedDoc, ExtractedLine, JournalLine

try:
    from accnomos_ledger.events import VatCode  # pyright: ignore[reportAssignmentType]  (same members as the fallback)
except ImportError:  # runtime used without packages/ledger on sys.path

    class VatCode(StrEnum):  # type: ignore[no-redef]
        S = "S"
        R = "R"
        Z = "Z"
        E = "E"
        O = "O"  # noqa: E741
        N = "N"


VAT_CONTROL = "2200 VAT control"
#: Sole trader's Drawings (equity): where personal spending goes when the books belong to a sole trader.
DRAWINGS = "3000 Drawings"
BANK = "1200 Bank"
CASH = "1210 Cash"
#: Money taken through a payment link sits here until the provider pays it out to the bank (net of its fees, often
#: several payments at once). 1210 is Cash, so the two clearing accounts are 1230 and 1240.
STRIPE_CLEARING = "1230 Stripe clearing"
PAYPAL_CLEARING = "1240 PayPal clearing"
#: eBay sales, refunds and fees (app/ebay_sync.py) sit here until eBay pays out to the bank, net, in batches.
EBAY_CLEARING = "1250 eBay clearing"
CLEARING: dict[str, str] = {"stripe": STRIPE_CLEARING, "paypal": PAYPAL_CLEARING, "ebay": EBAY_CLEARING}
#: eBay's selling fees (final value, per-order, listing, advertising), as imported from eBay (app/ebay_sync.py).
MARKETPLACE_FEES = "5400 Marketplace fees"
#: eBay's advertising fees (Promoted Listings: AD_FEE, PREMIUM_AD_FEES, offsite ads), kept apart from selling fees.
#: Its own account rather than 6200 Advertising, so marketplace ads can be read on their own.
MARKETPLACE_ADS = "6210 Marketplace advertising"
#: What a ride app or operator (Uber, Bolt, Addison Lee) keeps from a driver's fares (app/driver.py). A direct cost:
#: SA103F box 17 takes commissions.
PLATFORM_COMMISSION = "5410 Platform commission"
CREDITORS = "2100 Creditors"
DEBTORS = "1100 Debtors"
SALES = "4000 Sales"
#: The business owes the owner/director the mileage allowance: they paid for the journeys themselves.
OWNER_LOAN = "2300 Owner / director loan"

CATEGORY_ACCOUNTS: dict[str, str] = {
    "Materials": "5000 Materials",
    "Tools & small equipment": "5100 Tools & small equipment",
    "Office supplies": "7500 Office supplies",
    "Motor expenses": "7300 Motor expenses",
    MILEAGE_CATEGORY: "7310 Motor — mileage allowance",
    "Travel": "7400 Travel",
    "Subsistence": "7410 Subsistence",
    "Software & subscriptions": "7510 Software & subscriptions",
    "Telephone & internet": "7550 Telephone & internet",
    "Rent": "7100 Rent",
    "Utilities": "7200 Utilities",
    "Insurance": "7700 Insurance",
    "Professional fees": "7600 Professional fees",
    "Advertising": "6200 Advertising",
    "Postage": "7520 Postage",
    "Bank charges": "7900 Bank charges",
}
SUNDRY = "7999 Sundry expenses"
RECLAIMABLE = {"S", "R", "Z"}


def _code(code: str) -> str:
    """Ledger value for a VatCode letter (S/R/Z/E/O/N); validates it against the enum."""
    return str(VatCode(code).value)


def line_vat_code(doc: ExtractedDoc, line: ExtractedLine | None, rules: TaxRules = UK_RULES) -> str:
    """VatCode member name for a line (or for the whole doc when `line` is None).

    Outside the UK (`rules`) there is no VAT-number test: tax charged in the books' own currency is the business's to
    claim back when it charges tax itself (S, or Z at 0%), and part of the cost when it charges none (N)."""
    if doc.currency != rules.currency:
        return "O"
    if not rules.uk:
        rate = line.vat_rate if line is not None else _doc_rate(doc)
        if not rules.charges_tax:
            return "N"
        if rate is None:
            return "S" if (line.vat if line is not None else doc.vat_total) else "Z"
        return "S" if rate > 0 else "Z"
    if normalise_vat_number(doc.supplier_vat_number) is None:
        return "N"
    rate = line.vat_rate if line is not None else _doc_rate(doc)
    return {20: "S", 5: "R", 0: "Z"}.get(int(rate), "N") if rate is not None else "N"


def _doc_rate(doc: ExtractedDoc) -> float | None:
    if doc.vat_total <= 0:
        return 0 if doc.lines and all(ln.vat_rate == 0 for ln in doc.lines) else None
    rates = [ln.vat_rate for ln in doc.lines if ln.vat_rate]
    return max(rates, key=rates.count) if rates else 20


def _settlement_account(doc: ExtractedDoc) -> str:
    if doc.category_guess == MILEAGE_CATEGORY:
        return OWNER_LOAN
    match doc.payment_method:
        case "cash":
            return CASH
        case "card" | "bank_transfer" | "direct_debit" | "cheque":
            return BANK
        case _:
            return CREDITORS


def _groups(doc: ExtractedDoc, rules: TaxRules = UK_RULES) -> dict[str, tuple[int, int]]:
    """Net and VAT pence per VatCode name. Uses lines when they reconcile to totals."""
    groups: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    lines_ok = doc.lines and abs(sum(p(ln.net) for ln in doc.lines) - p(doc.net_total)) <= 1
    if lines_ok:
        for ln in doc.lines:
            g = groups[line_vat_code(doc, ln, rules)]
            g[0] += p(ln.net)
            g[1] += p(ln.vat)
        # Use the printed VAT total, put any rounding difference on the largest VAT group.
        diff = p(doc.vat_total) - sum(g[1] for g in groups.values())
        if diff and abs(diff) <= max(1, len(doc.lines) // 2):
            biggest = max(groups, key=lambda k: groups[k][1])
            groups[biggest][1] += diff
    else:
        groups[line_vat_code(doc, None, rules)] = [p(doc.net_total), p(doc.vat_total)]
    return {k: (v[0], v[1]) for k, v in groups.items()}


def _positive(doc: ExtractedDoc) -> ExtractedDoc:
    """The same document with every amount as a positive number (a credit note printed with minus signs)."""
    return doc.model_copy(
        update={
            "net_total": abs(doc.net_total),
            "vat_total": abs(doc.vat_total),
            "gross_total": abs(doc.gross_total),
            "lines": [
                ln.model_copy(update={"net": abs(ln.net), "vat": abs(ln.vat), "unit_price": abs(ln.unit_price)})
                for ln in doc.lines
            ],
        }
    )


def draft_journal(doc: ExtractedDoc, rules: TaxRules = UK_RULES) -> list[JournalLine]:
    """Return a balanced journal draft for `doc` (sum debits == sum credits). `rules`: the books' country
    (app/region.py); UK books are drafted exactly as before."""
    if doc.doc_type == "credit_note":
        bill = draft_journal(_positive(doc).model_copy(update={"doc_type": "purchase_invoice"}), rules)
        return [j.model_copy(update={"debit_pence": j.credit_pence, "credit_pence": j.debit_pence}) for j in bill]
    groups = _groups(doc, rules)
    out: list[JournalLine] = []

    if doc.doc_type == "sales_invoice":
        vat_total = 0
        for name, (net, vat) in groups.items():
            out.append(JournalLine(account=SALES, credit_pence=net, vat_code=_code(name)))
            vat_total += vat
        if vat_total:
            out.append(
                JournalLine(
                    account=VAT_CONTROL, credit_pence=vat_total, vat_code=_code(max(groups, key=lambda k: groups[k][1]))
                )
            )
        credits = sum(j.credit_pence for j in out)
        out.insert(0, JournalLine(account=DEBTORS, debit_pence=credits, vat_code=None))
        return out

    expense = CATEGORY_ACCOUNTS.get(doc.category_guess, SUNDRY)
    reclaim: dict[str, int] = defaultdict(int)
    for name, (net, vat) in groups.items():
        if name in RECLAIMABLE:
            out.append(JournalLine(account=expense, debit_pence=net, vat_code=_code(name)))
            reclaim[name] += vat
        else:  # not reclaimable: VAT is part of the cost
            out.append(JournalLine(account=expense, debit_pence=net + vat, vat_code=_code(name)))
    for name, vat in reclaim.items():
        if vat:
            out.append(JournalLine(account=VAT_CONTROL, debit_pence=vat, vat_code=_code(name)))
    debits = sum(j.debit_pence for j in out)
    out.append(JournalLine(account=_settlement_account(doc), credit_pence=debits, vat_code=None))
    return out


def is_balanced(journal: list[JournalLine]) -> bool:
    return sum(j.debit_pence for j in journal) == sum(j.credit_pence for j in journal)


def private_account(company_number: str | None) -> str:
    """Where personal spending goes: a company's Director's loan when its company number is set in the
    invoice profile (the business settings the runtime already keeps), else a sole trader's Drawings."""
    return OWNER_LOAN if (company_number or "").strip() else DRAWINGS


def _shares(amounts: list[int], percent: int) -> list[int]:
    """Business share of each amount at `percent` %, in whole pence. Largest remainder, so the shares
    add up exactly to the rounded share of the total."""
    target = (sum(amounts) * percent + 50) // 100
    out = [(a * percent) // 100 for a in amounts]
    short = target - sum(out)
    order = sorted(range(len(amounts)), key=lambda i: ((amounts[i] * percent) % 100, i), reverse=True)
    for i in order[: max(0, short)]:
        out[i] += 1
    return out


def split_business_use(journal: list[JournalLine], percent: int, account: str) -> list[JournalLine]:
    """Purchase journal with only `percent` % of the cost claimed: the business share stays on the expense
    account (and VAT is reclaimed on that share only); the rest, private spending plus its unreclaimed VAT,
    goes to `account` (Drawings, or the Director's loan) with no VAT code. Pence, so the parts add up
    exactly to the totals and the draft still balances. `percent` 100 returns the journal unchanged."""
    if not 0 <= percent <= 100:
        raise ValueError(f"Business use is a whole percent from 0 to 100, not {percent!r}")
    if percent == 100:
        return journal
    expense = [j for j in journal if j.debit_pence and j.account != VAT_CONTROL]
    reclaim = [j for j in journal if j.debit_pence and j.account == VAT_CONTROL]
    business_expense = _shares([j.debit_pence for j in expense], percent)
    business_vat = _shares([j.debit_pence for j in reclaim], percent)
    out: list[JournalLine] = []
    for j, share in zip(expense, business_expense, strict=True):
        if share:
            out.append(j.model_copy(update={"debit_pence": share}))
    for j, share in zip(reclaim, business_vat, strict=True):
        if share:
            out.append(j.model_copy(update={"debit_pence": share}))
    private_pence = sum(j.debit_pence for j in journal) - sum(business_expense) - sum(business_vat)
    if private_pence:
        out.append(JournalLine(account=account, debit_pence=private_pence, vat_code=None))
    out.extend(j for j in journal if j.credit_pence)
    return out


#: The legs draft_journal settles a document through; with_settlement moves them to another account.
SETTLEMENT_ACCOUNTS = frozenset({DEBTORS, BANK, CASH, CREDITORS})


def with_settlement(journal: list[JournalLine], account: str) -> list[JournalLine]:
    """The journal with its settlement leg (1100 Debtors on a sale, 1200 Bank / 1210 Cash / 2100 Creditors on a
    purchase) moved to `account`, e.g. 1250 eBay clearing: money that reached a marketplace, not the bank."""
    return [j.model_copy(update={"account": account}) if j.account in SETTLEMENT_ACCOUNTS else j for j in journal]


def swap_sides(journal: list[JournalLine]) -> list[JournalLine]:
    """Every debit as a credit and every credit as a debit (a refund of a sale is the sale turned round)."""
    return [j.model_copy(update={"debit_pence": j.credit_pence, "credit_pence": j.debit_pence}) for j in journal]


def with_expense_account(journal: list[JournalLine], account: str, credit_note: bool = False) -> list[JournalLine]:
    """Purchase journal with every expense debit moved to `account` (VAT and settlement untouched); on a supplier's
    credit note (`credit_note`), every expense credit."""
    if any(j.account == DEBTORS for j in journal):  # sales: no expense leg to override
        return journal
    if credit_note:
        return [
            j.model_copy(update={"account": account}) if j.credit_pence and j.account != VAT_CONTROL else j
            for j in journal
        ]
    return [
        j.model_copy(update={"account": account}) if j.debit_pence and j.account != VAT_CONTROL else j for j in journal
    ]
