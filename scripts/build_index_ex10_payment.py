#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Signed services and technology agreements: payment period, late-payment interest, withholding
of disputed amounts, suspension for non-payment, taxes, withholding gross-up and fee increases,
read from every exhibit of the 275 EX-10 relationships.

Until 2026-12-19 the index carried payment terms, taxes and price indexation as known gaps: CUAD
has no payment category and no earlier rubric asked. This reading goes back to every exhibit of
every relationship, technology and other services alike, under one rubric fixed before reading
(references/ex10-payment-rubric.md). The steps are those of build_index_ex10_clauses.py.

  prepare   one-off: lays out every exhibit and a second copy of a random thirty (for an
            independent second reader of a different model), in batches, neutral names.
  collect   one-off: checks every quote and number against the text read and writes
            data/edgar-ex10-payment-readings.yaml.
  build     from the committed readings only (no network, no model): writes
            data/ex10-payment-audit.json and the corpus edgar-ex10-payment-2022.

    EDGAR_USER_AGENT="<name> <contact email>" \\
        python3 scripts/build_index_ex10_payment.py prepare --run <dir> [--cache DIR]
    python3 scripts/build_index_ex10_payment.py collect --run <dir> --default-model M --second-model M2 [--models FILE]
    python3 scripts/build_index_ex10_payment.py build [--into data/market-index.yaml]

Rules fixed on 2026-12-19, before any exhibit was read under this rubric (those of the clause
reading for a term with no expert label, unchanged):

  * QUOTES. A `true` whose quote is not found verbatim in the text read is not counted either
    way (present: null). A number not found in its quote is dropped; the call stands.
  * NO EXPERT LABEL EXISTS for any of these terms. Thirty exhibits, drawn at random (seed
    20261219), are read a second time by a reader of a different model that has not seen the
    first reading. A term is indexed only if the two readings agree on at least 90% of the
    exhibits where both calls count; the agreement, and the fact that it measures consistency
    and not accuracy, print in its caveat. A number is indexed with its presence term and its
    agreement published (no test below five pairs; below 90% on five or more it is withheld).
    `index_linked` is compared only where both readers found a fee increase, by the same rule.
  * The first reading of each exhibit is the one counted; the second is only a check.
  * A first reading found on review to break the rubric is corrected in the readings file, under
    `corrections` (what it was, what it now is, why), and the audit lists every correction.
  * The unit is the relationship of the first lens. A term is present if any exhibit of the
    relationship has it; unclear if none has it and any exhibit sends it to a document not on
    file or failed its quote check; otherwise absent. A number comes from the exhibit whose
    quote is used, else the first other exhibit that states one.
"""
import argparse
import collections
import datetime
import json
import os

import yaml

import build_index_ex10_clauses as clauses
import build_index_ex10_terms as terms

DATA = terms.DATA
CORPUS_ID = "edgar-ex10-payment-2022"
RUBRIC = "references/ex10-payment-rubric.md"
SEED = 20261219
READINGS = os.path.join(DATA, "edgar-ex10-payment-readings.yaml")
AUDIT = os.path.join(DATA, "ex10-payment-audit.json")
PASS_AGREEMENT = terms.PASS_AGREEMENT
MIN_PAIRS = terms.MIN_PAIRS

FIELDS = ("payment_period", "late_interest", "dispute_withhold", "suspension_for_nonpayment",
          "taxes_on_customer", "withholding_gross_up", "fee_increase")
# field -> (number key, test of the number against its quote)
NUMBERS = {
    "payment_period": ("days", lambda n, q: terms.plain_in(n, q)
                       or (n % 30 == 0 and terms.plain_in(n / 30, q) and "month" in q.lower())),
    "late_interest": ("annual_rate_pct", lambda n, q: terms.plain_in(n, q)
                      or (terms.plain_in(n / 12, q) and "month" in q.lower())),
}
MAGNITUDES = tuple(k for k, _t in NUMBERS.values())
SUB = ("fee_increase", "index_linked")      # a yes/no asked only where its term is present


def reading_of(raw, text):
    """One reader's JSON, checked against the text: quotes verbatim, numbers inside their quotes."""
    ntext = terms._norm(text)
    out, bad, dropped = {}, [], []
    for f in FIELDS:
        b = raw.get(f) if isinstance(raw.get(f), dict) else {}
        p, q = b.get("present"), b.get("quote")
        if p is True:
            if isinstance(q, str) and len(q) >= 20 and terms._norm(q) in ntext:
                out[f] = {"present": True, "quote": " ".join(q.split())}
            else:
                out[f] = {"present": None}
                bad.append(f)
        elif p is False:
            out[f] = {"present": False}
        else:
            out[f] = {"present": None}
            if p == "elsewhere":
                out[f]["elsewhere"] = True
        if f in NUMBERS and out[f]["present"] is True:
            key, test = NUMBERS[f]
            v = terms._num(b.get(key))
            if v is not None and v > 0:
                if test(v, out[f]["quote"]):
                    out[f][key] = terms._tidy(v)
                else:
                    dropped.append(f"{f}.{key}")
        if f == SUB[0] and out[f]["present"] is True:
            m = b.get(SUB[1])
            out[f][SUB[1]] = m if isinstance(m, bool) else None
    out["quotes_not_found"], out["dropped"] = bad, dropped
    return out


def load():
    with open(READINGS) as fh:
        return yaml.safe_load(fh)


def _view(r, key):
    if key in FIELDS:
        return r[key]["present"]
    if key == SUB[1]:
        d = r[SUB[0]]
        return d.get(SUB[1]) if d["present"] is True else None
    f = next(f for f, (k, _t) in NUMBERS.items() if k == key)
    return r[f].get(key) if r[f]["present"] is True else None


def second_reader_check(rd):
    firsts = {r["id"]: r for r in rd["readings"]}
    pairs = [(firsts[s["id"]], s) for s in rd["second_readings"] if s["id"] in firsts]
    out = {}
    for key in list(FIELDS) + [SUB[1]] + list(MAGNITUDES):
        both = [(_view(a, key), _view(b, key)) for a, b in pairs]
        both = [(a, b) for a, b in both if a is not None and b is not None]
        row = terms._rate(sum(1 for a, b in both if a == b), len(both))
        if key in FIELDS:
            row["passed"] = bool(both) and row["agreement"] >= PASS_AGREEMENT
            row["both_present"] = sum(1 for a, b in both if a is True and b is True)
        else:
            row["passed"] = None if len(both) < MIN_PAIRS else row["agreement"] >= PASS_AGREEMENT
        out[key] = row
    return {"exhibits_read_twice": len(pairs), "fields": out}


def records(rd):
    units, _by_id = clauses.units_and_exhibits()
    by_id = {r["id"]: r for r in rd["readings"]}
    recs = []
    for u in units:
        rs = [by_id[e] for e in u["exhibits"] if e in by_id]
        if not rs:
            continue
        rec = {"lead": u["lead"], "filer": u["filer"], "filed": u["filed"], "type": u["type"],
               "signed_year": u["signed_year"],
               "exhibits": [r["id"] for r in rs]}
        for f in FIELDS:
            vals = [r[f]["present"] for r in rs]
            hit = next((r for r in rs if r[f]["present"] is True), None)
            rec[f] = {"present": True if hit else (None if None in vals else False),
                      "doc": hit["id"] if hit else None,
                      **({k: v for k, v in hit[f].items() if k != "present"} if hit else {})}
            if not hit and any(r[f].get("elsewhere") for r in rs):
                rec[f]["elsewhere"] = True
            if f in NUMBERS and hit and rec[f].get(NUMBERS[f][0]) is None:
                key = NUMBERS[f][0]
                other = next((r for r in rs if r[f]["present"] is True and r[f].get(key) is not None), None)
                if other:
                    rec[f][key] = other[f][key]
        recs.append(rec)
    return recs


POPULATION = clauses.POPULATION

# field -> (position id, short description, hypothesis, see_also)
PRESENCE = {
    "payment_period": (
        "edgar-ex10-payment-period", "Payment period counted from the invoice",
        "The agreement states a number of days within which the customer must pay the supplier's invoices or "
        "fees, counted from the invoice, its receipt or the end of a period. Fees payable only in advance or on "
        "fixed dates are absent.", None),
    "late_interest": (
        "edgar-ex10-late-payment-interest", "Interest or a late charge on overdue amounts",
        "Overdue amounts bear interest, a finance charge or a late fee.", None),
    "dispute_withhold": (
        "edgar-ex10-withhold-disputed-amounts", "Customer may withhold amounts disputed in good faith",
        "The customer may withhold, or need not pay, an amount it disputes in good faith until the dispute is "
        "resolved. A bare deadline for contesting an invoice is absent.", None),
    "suspension_for_nonpayment": (
        "edgar-ex10-suspension-for-non-payment", "Supplier may suspend the services for non-payment",
        "The supplier may suspend, withhold or stop the services, access or deliveries because the customer has "
        "not paid, without terminating the agreement.", "vendor-suspension-right"),
    "taxes_on_customer": (
        "edgar-ex10-taxes-on-customer", "Fees exclude taxes; the customer bears sales, use and similar taxes",
        "The fees exclude taxes and the customer bears sales, use, value added or similar taxes on what it buys "
        "(taxes on the supplier's income apart).", None),
    "withholding_gross_up": (
        "edgar-ex10-withholding-gross-up", "Gross-up where the customer must withhold tax from a payment",
        "Where the customer must by law withhold tax from a payment, it must pay an additional amount so that "
        "the supplier receives what it would have received with no withholding.", "edgar-ex10-taxes-on-customer"),
    "fee_increase": (
        "edgar-ex10-fee-increase", "A stated mechanism for raising fees during the term or on renewal",
        "The fees or rates may rise during the term or on renewal by a mechanism the agreement states: on the "
        "supplier's notice, by a stated percentage, or by a published index. Fees that change only by agreement "
        "or with volume are absent.", "vendor-renewal-price-increase-cap"),
}
SUB_POSITION = ("edgar-ex10-fee-increase-index-linked", "Fee increases tied to or capped by a published index (CPI)",
                "Of agreements with a stated mechanism for raising fees: the rise is tied to, or capped by, a "
                "published index such as the CPI.")
# number key -> (position id, presence field, short, hypothesis, unit, see_also)
DISTRIBUTIONS = {
    "days": ("edgar-ex10-payment-period-magnitude", "payment_period",
             "Payment period — magnitude (days from invoice)",
             "Of agreements stating a payment period: the days allowed for an ordinary undisputed invoice, where "
             "one number is stated (a month counted as 30 days).", "days", None),
    "annual_rate_pct": ("edgar-ex10-late-payment-interest-magnitude", "late_interest",
                        "Late-payment interest — magnitude (percent per year)",
                        "Of agreements charging interest on overdue amounts: the rate as a percentage per year, "
                        "where a fixed percentage is stated (a monthly rate times twelve; floating rates and 'the "
                        "maximum the law allows' alone are not counted).", "percent per year", None),
}


def build_positions(recs, audit):
    second = audit["second_reader"]["fields"]
    positions, withheld = {}, {}

    def caveat(key, extra=""):
        a = second[key]
        note = (f"two independent readers agreed on {a['agreement']:.0%} of the {a['compared']} exhibits read "
                f"twice where both calls count")
        rare = (f" They both found it present in {'none' if not a['both_present'] else 'only ' + str(a['both_present'])} "
                "of them, so agreement mostly reflects agreed absences." if a.get("both_present", 99) < 5 else "")
        return (f"MODEL-READ, AND NO EXPERT LABEL EXISTS FOR THIS TERM. The only check is consistency: {note}."
                f"{rare} That is not a measure of accuracy. {extra}Every 'present' rests on a quote found verbatim "
                "in the filed text, and every number on its appearing in that quote; 'absent' has no quote behind "
                "it and is the weaker call. Payment terms often sit in an order form or fee schedule that was not "
                "filed: a relationship whose exhibits send the subject there is unclear and left out of the "
                "figure. Figures omitted under Item 601(b)(10)(iv) cannot be read. " + POPULATION)

    def pos(kind, short, hyp, strata, key, see, extra=""):
        p = {"corpus": CORPUS_ID, "kind": kind,
             "short_description": f"{short} (signed services and technology agreements, filed 2022 onward)",
             "hypothesis": hyp, "strata": strata, "caveat": caveat(key, extra),
             "reader_check": {"kind": "second-reader", "agreement": second[key]["agreement"],
                              "compared": second[key]["compared"]}}
        if see:
            p["see_also"] = see
        return p

    for f, (pid, short, hyp, see) in PRESENCE.items():
        if second[f]["passed"] is False:
            withheld[pid] = [f]
            continue
        if see and see.startswith("edgar-ex10-") and see not in positions:
            see = None
        p = pos("presence", short, hyp, clauses.presence(recs, lambda r, f=f: r[f]["present"]), f, see)
        exs = clauses.exemplars(recs, f)
        if exs:
            p["exemplars"] = exs
        positions[pid] = p
    if PRESENCE[SUB[0]][0] in positions:
        pid, short, hyp = SUB_POSITION
        a = second[SUB[1]]
        if a["passed"] is False:
            withheld[pid] = [SUB[1]]
        else:
            on = lambda r: r[SUB[0]]["present"] is True and r[SUB[0]].get(SUB[1]) is not None  # noqa: E731
            p = pos("presence", short, hyp, clauses.presence(recs, lambda r: r[SUB[0]].get(SUB[1]), on), SUB[0],
                    PRESENCE[SUB[0]][0],
                    "CONDITIONAL: a share of the agreements with a stated mechanism for raising fees, never of "
                    "all. The index link: "
                    + (f"the two readers agreed in {a['agree']} of {a['compared']} exhibits where both found a "
                       "mechanism" + ("" if a["passed"] is not None else " (too few to test)") + ". "
                       if a["compared"] else "too few exhibits read twice to compare. "))
            exs = clauses.exemplars(recs, SUB[0], when=lambda r: r[SUB[0]].get(SUB[1]) is True)
            if exs:
                p["exemplars"] = exs
            positions[pid] = p
    for key, (pid, f, short, hyp, unit, see) in DISTRIBUTIONS.items():
        if PRESENCE[f][0] not in positions or second[key]["passed"] is False:
            withheld[pid] = [k for k in (f, key) if second[k]["passed"] is False]
            continue
        a = second[key]
        extra = (f"The number: the two readers gave the same one in {a['agree']} of {a['compared']} exhibits where "
                 "both gave one" + ("" if a["passed"] is not None else " (too few to test)") + ". ")
        p = pos("distribution", short, hyp,
                clauses.distribution(recs, lambda r, f=f, key=key: r[f].get(key),
                                     lambda r, f=f: r[f]["present"] is True, unit), f, see, extra)
        p["source_presence_position"] = PRESENCE[f][0]
        positions[pid] = p
    return positions, withheld


def build(into):
    rd = load()
    recs = records(rd)
    audit = {
        "what": "checks on the payment-terms reading of the signed services and technology agreements (" + RUBRIC + ")",
        "rules": "fixed 2026-12-19 before reading; see the docstring of scripts/build_index_ex10_payment.py",
        "second_reader": second_reader_check(rd),
        "corpus": {"exhibits_read": len(rd["readings"]), "relationships": len(recs),
                   "quotes_not_found": sum(len(r["quotes_not_found"]) for r in rd["readings"]),
                   "numbers_dropped": dict(collections.Counter(
                       d for r in rd["readings"] for d in r["dropped"]).most_common()),
                   "sent_elsewhere": {f: sum(1 for r in recs if r[f].get("elsewhere")) for f in FIELDS},
                   "corrections": rd.get("corrections", [])},
        "limits": ["Second-reader agreement shows two readers of different models read alike. It cannot show "
                   "that either is right, and a shared habit of misreading would not appear.",
                   f"{clauses.SECOND_READS} exhibits read twice: each agreement rate carries a wide interval, and "
                   "for a rare term most agreed calls are agreed absences."],
    }
    positions, withheld = build_positions(recs, audit)
    audit["indexed"], audit["withheld"] = sorted(positions), withheld
    with open(AUDIT, "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    st = clauses._strata(recs)
    corpus = {
        "name": "EDGAR signed services and technology agreements, filed 2022 onward: payment, taxes and fee increases",
        "measurement": "model-extracted",
        "citation": ("The relationships of the edgar-ex10-2022 corpus (EX-10 exhibits filed on SEC EDGAR since "
                     "2022-01-01), every exhibit read again under " + RUBRIC + "; checked by a second reader "
                     "of a different model on a random thirty"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": len(recs),
        "contract_type": "signed services and technology agreements filed as material contracts (US filers)",
        "exhibits_read": len(rd["readings"]),
        "positions_withheld": withheld,
        "strata_definitions": {
            "all": f"All {len(recs)} commercial relationships with governing terms on file",
            "technology": f"Software, cloud, data, compute, platform or outsourced technology services, n={len(st['technology'])}",
            "other-services": f"Other services (clinical, logistics, administration, marketing), n={len(st['other-services'])}",
            **clauses.first.sample_definitions(recs)},
        "calibration_notes": [
            "MODEL-READ: a model read each exhibit in full under a fixed rubric. Every 'present' rests on a quote "
            "found verbatim in the filed text and every number on its appearing inside that quote; a call that "
            "failed either check is not counted. 'Absent' has no quote behind it.",
            f"NO EXPERT LABEL EXISTS for any of these terms. {audit['second_reader']['exhibits_read_twice']} "
            "exhibits were read twice by readers of different models, the second blind to the first; a term is "
            "indexed only at 90% agreement between them. That shows consistency, not accuracy. Withheld: "
            f"{', '.join(sorted(withheld)) or 'none'}.",
            "Payment terms are often set in an order form, statement of work or fee schedule that the filer did "
            "not file. Where no exhibit of a relationship has a term and one sends the subject to such a "
            "document, the relationship is unclear and excluded from that term's denominator; the count is "
            "printed on each position.",
            "CONDITIONAL positions (the index link: of agreements with a mechanism for raising fees; magnitudes: "
            "of agreements with the term) must be quoted as a share of those agreements, never of all.",
            "Late-payment interest is counted as a percentage per year only where a fixed percentage is stated; "
            "floating rates and 'the maximum the law allows' are present without a number.",
            "Population: what public companies filed as material and what the searches found; exhibits over "
            "45,000 words were never read. The unit is a relationship between two parties.",
            *clauses.first.sample_notes(recs)
        ],
    }
    if into:
        with open(into) as fh:
            index = yaml.safe_load(fh)
        index["positions"] = {k: v for k, v in index["positions"].items() if v["corpus"] != CORPUS_ID}
        index["corpora"].pop(CORPUS_ID, None)
        index["corpora"][CORPUS_ID] = corpus
        index["positions"].update(positions)
        index["built"] = datetime.date.today().isoformat()
        with open(into, "w") as fh:
            yaml.safe_dump(index, fh, sort_keys=False, allow_unicode=True, width=110)
    print(f"{len(recs)} relationships; {len(positions)} positions; withheld: {withheld}")
    return recs, audit, positions


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("prepare")
    pr.add_argument("--run", required=True)
    pr.add_argument("--cache", default=".edgar-cache")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--default-model", required=True, help="model of a first-reading batch not named in --models")
    c.add_argument("--second-model", required=True, help="model of a second-reading batch not named in --models")
    c.add_argument("--models", help="lines of '<batch> <model>' for batches read by another model")
    b = sub.add_parser("build")
    b.add_argument("--into")
    args = ap.parse_args()
    if args.cmd == "prepare":
        clauses.prepare(args.run, args.cache, seed=SEED)
    elif args.cmd == "collect":
        clauses.collect(args.run, args.default_model, args.second_model, args.models, reading_of=reading_of,
                        out=READINGS, seed=SEED, rubric=RUBRIC)
    else:
        build(args.into)
