#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The terms people fight over, read from the signed technology agreements of the EX-10 lens.

build_index_ex10_edgar.py answers nineteen yes/no questions about each agreement. This second
reading goes back to the technology relationships it found and records how the liability cap
is built (ceiling or exclusion only, its basis, period and multiple, what is carved out, any
super-cap), who indemnifies whom for what, the security-incident notice deadline and the
service levels, under one fixed rubric (references/ex10-terms-rubric.md).

  prepare   one-off, before the reading run: lays out the exhibits of the technology
            relationships, a fresh blind CUAD draw, and a second copy of a random thirty of
            the exhibits (for a second, independent reader), in batches under neutral names.
  collect   one-off, after the run: checks every quote and every number against the text
            that was read and writes the committed readings files.
  build     from the committed files only (no network, no model): scores the checks
            (data/ex10-terms-audit.json) and writes index positions for what passes.

    python3 scripts/build_index_ex10_terms.py prepare --run <dir> --cuad-json CUADv1.json
    python3 scripts/build_index_ex10_terms.py collect --run <dir> --cuad-json CUADv1.json
    python3 scripts/build_index_ex10_terms.py build [--into data/market-index.yaml]

Rules fixed on 2026-12-03, before any document was read under this rubric:

  * QUOTES. A "present" (or a cap type) whose quote is not found verbatim in the document is
    not counted either way. A recorded number (months, multiple, dollars, hours or days,
    uptime percentage) that cannot be found in its quote is dropped and counted; the
    presence call stands. A carve-out or super-cap category with no supporting word in its
    quote is dropped and counted.
  * CAP STRUCTURE is checked against the existing CUAD cap layer (build_index_cap_classes.py:
    CUAD's expert "Cap On Liability" spans, classed by pattern, about 95% correct on its own
    audit). Fifty CUAD contracts are read blind in the same batches. The reader's
    "ceiling: yes or no" is compared with the layer's (a ceiling class, ceiling-unclassified
    or redacted-amount = yes; anything else, or no expert span, = no). The cap positions are
    indexed if agreement is at least 90%. Because the reference is itself pattern-read, if
    raw agreement falls between 80% and 90% every disagreement is read against CUAD's text,
    the verdict on each is published, and the positions are indexed only if agreement with
    the corrected reference is at least 90%. Under 80% they are withheld outright.
    Basis and period are compared where both say "ceiling" and published; too few contracts
    for a gate of their own.
  * CUAD's "Uncapped Liability" label is compared with the reader's carve-outs and published.
    It is not a gate: the label also covers agreements with no cap at all, and the first
    reading's reader agreed with it on only 80%.
  * EVERYTHING ELSE (carve-outs, super-cap, indemnities, breach notice, service levels) has
    no expert label anywhere. Thirty exhibits, drawn at random, are read a second time by a
    reader that has not seen the first reading. A field is indexed only if the two readings
    agree on at least 90% of the exhibits where both calls count, and both the agreement and
    the fact that it measures consistency, not accuracy, print in its caveat. A magnitude
    (period, multiple, hours, uptime) is indexed only with its presence field, and its
    agreement between the two readers is published (no gate below five pairs).
    The first reading of each exhibit is the one counted; the second is only a check.
  * The cap "ceiling: yes or no" is also compared between the two readers and with the first
    rubric's cap-on-liability answer for the same exhibit; both are published.
  * The unit is the commercial relationship of the first reading, technology relationships
    only. A presence term is present if any exhibit of the relationship has it; the cap is
    described from the first exhibit, governing terms first, that sets a ceiling.
"""
import argparse
import collections
import datetime
import json
import os
import random
import re
import sys
import textwrap

import yaml

from personal_data import names_a_person  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
sys.path.insert(0, HERE)
import build_index_ex10_edgar as first      # noqa: E402  (the first reading: units, batching rules)

CORPUS_ID = "edgar-ex10-tech-terms-2022"
RUBRIC = "references/ex10-terms-rubric.md"
SEED = 20261203
CALIBRATION = 50
SECOND_READS = 30
PASS_AGREEMENT = 0.90
ADJUDICATE_FLOOR = 0.80
MIN_PAIRS = 5
READINGS = os.path.join(DATA, "edgar-ex10-terms-readings.yaml")
CALIB = os.path.join(DATA, "ex10-terms-calibration-readings.yaml")
AUDIT = os.path.join(DATA, "ex10-terms-audit.json")

PRESENCE = ("supplier_ip_indemnity", "supplier_data_indemnity", "supplier_general_indemnity",
            "customer_indemnity", "sla_credits", "sla_credits_sole_remedy", "sla_termination_right")
THREE_VALUED = ("breach_notification", "sla_commitment")       # true | "elsewhere" | false
CATEGORIES = {
    "indemnification": r"indemn|defen[sc]e|defend",
    "confidentiality": r"confiden|non-?disclosure",
    "data-protection-security": r"\bdata\b|privacy|security|personal information|personally identifiable|\bPII\b|\bPHI\b",
    "gross-negligence-wilful-misconduct": r"gross|wil+ful|intentional|fraud|reckless|bad faith",
    "ip": r"intellectual property|infring|misappropriat|licen[sc]e|proprietary rights|\bIP\b",
    "payment-obligations": r"\bpay|fees\b|amounts? (?:due|owed|owing)|charges",
    "death-injury-property": r"death|injur|property",
    "non-excludable-by-law": r"\blaw\b|legally|statut",
    "other": r".",
}
BASES = ("fees-period", "fees-total", "fixed-amount", "greater-of", "lesser-of", "other", "redacted")
NUM_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
             9: "nine", 10: "ten", 12: "twelve", 15: "fifteen", 18: "eighteen", 20: "twenty",
             24: "twenty-four", 30: "thirty", 36: "thirty-six", 48: "forty-eight", 60: "sixty",
             72: "seventy-two", 90: "ninety"}

_norm = first._norm
wilson_ci = first.wilson_ci


# ------------------------------------------------------------------------------------ prepare

def tech_exhibits():
    """Exhibits of the first reading's technology relationships, with the unit each belongs to."""
    with open(os.path.join(DATA, "edgar-ex10-readings.yaml")) as fh:
        readings = yaml.safe_load(fh)["readings"]
    units = [u for u in first.relationships(readings) if u["type"] == "technology"]
    by_id = {r["id"]: r for r in readings}
    return units, by_id


def prepare(run, cuad_json, cache):
    import edgar_client
    import harvest_edgar
    units, by_id = tech_exhibits()
    rng = random.Random(SEED)
    items = []
    for u in units:
        for eid in u["exhibits"]:
            text = harvest_edgar.to_text(edgar_client.get(by_id[eid]["url"], cache))
            items.append({"src": "edgar", "key": eid, "words": len(text.split()), "text": text})
    edgar = list(items)
    with open(cuad_json) as fh:
        cuad = sorted((d for d in json.load(fh)["data"] if re.search(first.CUAD_TITLES, d["title"], re.I)),
                      key=lambda d: d["title"])
    for d in rng.sample(cuad, CALIBRATION):
        text = d["paragraphs"][0]["context"]
        items.append({"src": "cuad", "key": d["title"], "words": len(text.split()), "text": text})
    seconds = [dict(it, src="edgar-second") for it in rng.sample(edgar, SECOND_READS)]
    rng.shuffle(items)
    # second copies go in batches of their own, after every first reading, so no reader holds
    # the same exhibit twice
    rng.shuffle(seconds)
    keymap, batch, load, n = {}, 0, None, 0
    for group in (items, seconds):
        load = None
        for it in group:
            if load is None or load[0] >= first.BATCH_DOCS or load[1] + it["words"] > first.BATCH_WORDS:
                batch, load = batch + 1, [0, 0]
            load = [load[0] + 1, load[1] + it["words"]]
            n += 1
            b, name = f"b{batch:03d}", f"doc_{n:03d}"
            os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
            os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
            with open(os.path.join(run, b, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                                   for ln in it["text"].split("\n")))
            keymap[name] = {"src": it["src"], "key": it["key"], "words": it["words"], "batch": b}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    c = collections.Counter(v["src"] for v in keymap.values())
    print(f"{run}: {dict(c)} in {batch} batches, {sum(v['words'] for v in keymap.values())} words")



# ------------------------------------------------------------------------------------ collect

def _words_to_99():
    ones = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen " \
           "fifteen sixteen seventeen eighteen nineteen".split()
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    out = {w: i for i, w in enumerate(ones)}
    for t, tw in enumerate(tens, 2):
        out[tw] = t * 10
        for o in range(1, 10):
            out[f"{tw}-{ones[o]}"] = out[f"{tw} {ones[o]}"] = t * 10 + o
    return out


WORDS = _words_to_99()
RE_WORDNUM = re.compile(r"\b(" + "|".join(sorted(map(re.escape, WORDS), key=len, reverse=True)) + r")\b")


def numbers_in(quote):
    """Every number a quote states, as digits or as words (one to ninety-nine, twice, half)."""
    q = _norm(quote)
    nums = {float(m.replace(",", "")) for m in re.findall(r"\d[\d,]*(?:\.\d+)?", q)}
    nums |= {float(WORDS[m]) for m in RE_WORDNUM.findall(q)}
    for word, v in (("twice", 2), ("double", 2), ("half", 0.5), ("triple", 3), ("thrice", 3)):
        if re.search(rf"\b{word}\b", q):
            nums.add(float(v))
    return nums, q


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _tidy(v):
    return int(v) if v is not None and float(v).is_integer() else v


def period_in(n, quote):
    nums, q = numbers_in(quote)
    return (n in nums or (n % 12 == 0 and n / 12 in nums and "year" in q)
            or (n == 12 and re.search(r"annual|year|per annum", q) is not None)
            or (n == 1 and "month" in q) or (n == 3 and "quarter" in q))


def multiple_in(m, quote):
    nums, _q = numbers_in(quote)
    return m == 1 or m in nums or m * 100 in nums


def amount_in(a, quote):
    nums, q = numbers_in(quote)
    return (a in nums or ("million" in q and a / 1e6 in nums) or ("thousand" in q and a / 1e3 in nums)
            or ("hundred thousand" in q and a / 1e5 in nums) or ("billion" in q and a / 1e9 in nums))


def plain_in(n, quote):
    return n in numbers_in(quote)[0]


def reading_of(raw, text):
    """One reader's JSON, checked against the text: quotes verbatim, numbers inside quotes."""
    ntext = _norm(text)
    bad, dropped = [], []

    def quote_ok(q):
        return isinstance(q, str) and len(q) >= 20 and _norm(q) in ntext

    def clean(q):
        return re.sub(r"\s+", " ", q).strip()

    def checked(field, key, value, test, quote):
        v = _num(value)
        if v is None:
            return None
        if test(v, quote):
            return _tidy(v)
        dropped.append(f"{field}.{key}")
        return None

    def cats(field, block, quote):
        keep = []
        for c in block.get("categories") or []:
            if c in CATEGORIES and re.search(CATEGORIES[c], quote, re.I):
                keep.append(c)
            else:
                dropped.append(f"{field}.{c}")
        return sorted(set(keep))

    out = {"supplier": raw.get("supplier"), "customer": raw.get("customer")}
    cap = raw.get("cap") or {}
    typ = cap.get("type")
    if typ == "none":
        out["cap"] = {"type": "none"}
    elif typ in ("ceiling", "exclusion-only") and quote_ok(cap.get("quote")):
        q = clean(cap["quote"])
        out["cap"] = {"type": typ, "quote": q}
        if typ == "ceiling":
            out["cap"].update({
                "general": cap.get("general") is not False,
                "basis": cap.get("basis") if cap.get("basis") in BASES else "other",
                "period_months": checked("cap", "period_months", cap.get("period_months"), period_in, q),
                "multiple": checked("cap", "multiple", cap.get("multiple"), multiple_in, q),
                "fixed_amount_usd": checked("cap", "fixed_amount_usd", cap.get("fixed_amount_usd"), amount_in, q),
                "figure_redacted": bool(cap.get("figure_redacted")),
                "protects": cap.get("protects") if cap.get("protects") in ("both", "supplier", "customer") else None})
    else:
        out["cap"] = {"type": None}
        if typ in ("ceiling", "exclusion-only"):
            bad.append("cap")
    ceiling = out["cap"]["type"] == "ceiling"
    for field in ("carveouts", "supercap"):
        b = raw.get(field) or {}
        if b.get("present") is True and not ceiling:
            out[field] = {"present": None if out["cap"]["type"] is None else False}
            if out["cap"]["type"] is not None:
                dropped.append(f"{field}.without-ceiling")
        elif b.get("present") is True:
            if quote_ok(b.get("quote")):
                q = clean(b["quote"])
                out[field] = {"present": True, "quote": q, "categories": cats(field, b, q)}
                if field == "supercap":
                    out[field].update({
                        "multiple": checked(field, "multiple", b.get("multiple"), multiple_in, q),
                        "period_months": checked(field, "period_months", b.get("period_months"), period_in, q),
                        "fixed_amount_usd": checked(field, "fixed_amount_usd", b.get("fixed_amount_usd"), amount_in, q),
                        "figure_redacted": bool(b.get("figure_redacted"))})
            else:
                out[field] = {"present": None}
                bad.append(field)
        elif b.get("present") is False:
            out[field] = {"present": False}
        else:
            out[field] = {"present": None}
    for field in PRESENCE + THREE_VALUED:
        b = raw.get(field) or {}
        pres = b.get("present")
        if pres is True or (pres == "elsewhere" and field in THREE_VALUED):
            if quote_ok(b.get("quote")):
                out[field] = {"present": pres, "quote": clean(b["quote"])}
            else:
                out[field] = {"present": None}
                bad.append(field)
        elif pres is False:
            out[field] = {"present": False}
        else:
            out[field] = {"present": None}
    bn, braw = out["breach_notification"], raw.get("breach_notification") or {}
    if bn["present"] is True:
        unit = braw.get("deadline_unit")
        bn["deadline_unit"] = unit if unit in ("hours", "days", "business-days", "no-number", "redacted") else None
        bn["deadline_number"] = checked("breach_notification", "deadline_number", braw.get("deadline_number"),
                                        plain_in, bn["quote"])
        if bn["deadline_unit"] in ("hours", "days", "business-days") and bn["deadline_number"] is None:
            bn["deadline_unit"] = None
    sla, sraw = out["sla_commitment"], raw.get("sla_commitment") or {}
    if sla["present"] is True:
        sla["kind"] = "availability" if sraw.get("kind") == "availability" else "other"
        sla["uptime_percent"] = checked("sla_commitment", "uptime_percent", sraw.get("uptime_percent"),
                                        plain_in, sla["quote"])
        sla["figure_redacted"] = bool(sraw.get("figure_redacted"))
    out["quotes_not_found"], out["dropped"] = bad, dropped
    return out


def cuad_reference(doc):
    """What the CUAD cap layer and CUAD's own labels say about one contract."""
    import build_index_cap_classes as layer
    qas = {qa["id"].split("__")[-1]: qa["answers"] for qa in doc["paragraphs"][0]["qas"]}
    best, best_lb, best_span = None, None, None
    for a in qas[layer.CAP_CAT]:
        cls, lb = layer.classify_span(a["text"])
        if best is None or layer.rank(cls) < layer.rank(best):
            best, best_lb, best_span = cls, lb, a["text"]
        elif cls == best and lb and best_lb is None:
            best_lb = lb
    return {"cap_layer_class": best or "not-capped",
            "cap_layer_ceiling": best in layer.CEILING_CLASSES + ("ceiling-unclassified", "redacted-amount"),
            "cap_layer_lookback_months": best_lb if best == "fees-lookback" else None,
            "cap_layer_span": " ".join(best_span.split())[:400] if best_span else None,
            "expert_cap_on_liability": bool(qas["Cap On Liability"]),
            "expert_uncapped_liability": bool(qas["Uncapped Liability"])}


def collect(run, cuad_json):
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    with open(cuad_json) as fh:
        cuad = {d["title"]: d for d in json.load(fh)["data"]}
    _units, by_id = tech_exhibits()
    firsts, seconds, calib, missing = [], [], [], []
    today = datetime.date.today().isoformat()
    for name, meta in sorted(keymap.items()):
        path = os.path.join(run, meta["batch"], "out", name + ".json")
        try:
            with open(path) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt")) as fh:
            rd = reading_of(raw, fh.read())
        if meta["src"] == "cuad":
            calib.append({"title": meta["key"], **rd, "reference": cuad_reference(cuad[meta["key"]])})
        else:
            m = by_id[meta["key"]]
            (firsts if meta["src"] == "edgar" else seconds).append(
                {"id": m["id"], "read": today, "filer": m["filer"], "filed": m["filed"], "url": m["url"],
                 "title": m["title"], "words": meta["words"], **rd})
    head = {"rubric": RUBRIC, "read": today,
            "reader": "a general-purpose model, one batch of up to three documents per reader, CUAD "
                      "calibration contracts mixed in under neutral file names",
            "checks": "every quote was found verbatim in the text read; a number not found in its quote, "
                      "and a category with no supporting word in its quote, were dropped and are listed "
                      "under 'dropped'; a 'present' whose quote was not found has present: null"}
    with open(READINGS, "w") as fh:
        yaml.safe_dump(head | {"exhibits": len(firsts), "readings": firsts,
                               "second_readings_note": "the same exhibit read again by a reader that had "
                                                       "not seen the first reading; a check, never counted",
                               "second_readings": seconds},
                       fh, sort_keys=False, width=110, allow_unicode=True)
    with open(CALIB, "w") as fh:
        yaml.safe_dump(head | {"source": f"CUAD v1 (CC BY 4.0): {CALIBRATION} contracts drawn at random (seed "
                                         f"{SEED}) from those whose title names services, outsourcing, "
                                         "maintenance, support, hosting, software or development; 'reference' "
                                         "is the CUAD cap layer's class (scripts/build_index_cap_classes.py) "
                                         "and CUAD's own labels",
                               "contracts": len(calib), "readings": calib},
                       fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(firsts)} first and {len(seconds)} second readings, {len(calib)} calibration; missing: {missing}")


# -------------------------------------------------------------------------------------- build

VENDOR_BASIS = {"fees-period": "fees-lookback", "fees-total": "fees-paid", "fixed-amount": "fixed",
                "greater-of": "greater-of", "lesser-of": "lesser-of", "other": "other",
                "redacted": "redacted"}
LAYER_OF_BASIS = {"fees-period": "fees-lookback", "fees-total": "fees-paid-total",
                  "fixed-amount": "fixed-amount"}
INDEXED_CATEGORIES = ("indemnification", "confidentiality", "data-protection-security",
                      "gross-negligence-wilful-misconduct", "ip", "payment-obligations",
                      "death-injury-property")


def _rate(agree, n):
    lo, hi = wilson_ci(agree, n)
    return {"compared": n, "agree": agree, "agreement": round(agree / n, 4) if n else None,
            "wilson95": [round(lo, 4), round(hi, 4)]}


def cuad_check(calib, verdicts):
    """The reader's 'monetary ceiling: yes or no' beside the CUAD cap layer's."""
    t, rows, basis, months = collections.Counter(), [], collections.Counter(), []
    for r in calib:
        typ, ref = r["cap"]["type"], r["reference"]
        if typ is None:
            t["quote_not_found"] += 1
            continue
        a, g = typ == "ceiling", ref["cap_layer_ceiling"]
        t[("T" if a == g else "F") + ("P" if a else "N")] += 1
        if a != g:
            v = verdicts.get(r["title"]) or {}
            rows.append({"title": r["title"], "reader": typ, "reader_quote": r["cap"].get("quote"),
                         "layer_class": ref["cap_layer_class"], "layer_span": ref["cap_layer_span"],
                         "verdict": v.get("verdict"), "note": v.get("note")})
        elif a:
            basis[f"{r['cap']['basis']} / {ref['cap_layer_class']}"] += 1
            if r["cap"]["period_months"] and ref["cap_layer_lookback_months"]:
                months.append(r["cap"]["period_months"] == ref["cap_layer_lookback_months"])
    n = t["TP"] + t["TN"] + t["FP"] + t["FN"]
    out = _rate(t["TP"] + t["TN"], n)
    raw = out["agreement"] or 0.0
    out.update({"reader_ceiling_layer_ceiling": t["TP"], "reader_none_layer_none": t["TN"],
                "reader_ceiling_layer_none": t["FP"], "reader_none_layer_ceiling": t["FN"],
                "quote_not_found": t["quote_not_found"], "disagreements": rows})
    judged = all(r["verdict"] in ("reader", "layer", "unclear") for r in rows)
    if raw >= PASS_AGREEMENT:
        out.update({"passed": True, "passed_on": "raw agreement"})
    elif raw >= ADJUDICATE_FLOOR and rows and judged:
        fixed = t["TP"] + t["TN"] + sum(1 for r in rows if r["verdict"] == "reader")
        out["agreement_with_corrected_reference"] = round(fixed / n, 4)
        out["verdicts"] = dict(collections.Counter(r["verdict"] for r in rows))
        out.update({"passed": fixed / n >= PASS_AGREEMENT,
                    "passed_on": "agreement after every disagreement was read against CUAD's text"})
    else:
        out.update({"passed": False, "passed_on": None})
    same_basis = sum(v for k, v in basis.items()
                     if LAYER_OF_BASIS.get(k.split(" / ")[0]) == k.split(" / ")[1])
    out["both_ceiling"] = {"n": t["TP"], "reader_basis_by_layer_class": dict(sorted(basis.items())),
                           "same_structure": same_basis,
                           "period_pairs": len(months), "period_same": sum(months)}
    u = collections.Counter()
    for r in calib:
        if r["carveouts"]["present"] is None or r["cap"]["type"] is None:
            continue
        a, g = r["carveouts"]["present"], r["reference"]["expert_uncapped_liability"]
        u[("T" if a == g else "F") + ("P" if a else "N")] += 1
    out["uncapped_label"] = dict(_rate(u["TP"] + u["TN"], sum(u.values())),
                                 reader_carveout_expert_uncapped=u["TP"], neither=u["TN"],
                                 reader_carveout_expert_not=u["FP"], reader_none_expert_uncapped=u["FN"],
                                 note="published only; CUAD's label also covers agreements with no cap")
    return out


def _views(r):
    """Every call a reading makes, flattened so two readings of one exhibit can be compared.
    A value of None means the call does not count (quote not found, or not applicable)."""
    cap = r["cap"]
    v = {"cap_type": cap["type"], "cap_ceiling": None if cap["type"] is None else cap["type"] == "ceiling"}
    ceiling = cap["type"] == "ceiling"
    v["cap_general"] = cap.get("general") if ceiling else None
    v["cap_basis"] = cap.get("basis") if ceiling else None
    v["cap_protects"] = cap.get("protects") if ceiling and cap.get("general") else None
    v["cap_period_months"] = cap.get("period_months") if ceiling else None
    v["cap_multiple"] = cap.get("multiple") if ceiling else None
    v["carveouts"] = r["carveouts"]["present"] if ceiling else None
    for c in INDEXED_CATEGORIES:
        v[f"carveout:{c}"] = (None if not ceiling or r["carveouts"]["present"] is None
                              else c in (r["carveouts"].get("categories") or []))
    v["supercap"] = r["supercap"]["present"] if ceiling else None
    for f in PRESENCE[:4]:
        v[f] = r[f]["present"]
    v["indemnity_direction"] = indemnity_direction(r)
    bn = r["breach_notification"]
    v["breach_notification"] = bn["present"]
    v["breach_deadline_hours"] = _hours(bn) if bn["present"] is True else None
    sla = r["sla_commitment"]
    has = sla["present"] is True
    v["sla_commitment"] = sla["present"]
    v["sla_availability"] = None if sla["present"] is None else (has and sla.get("kind") == "availability")
    v["sla_uptime_percent"] = sla.get("uptime_percent") if has else None
    for f in PRESENCE[4:]:
        v[f] = r[f]["present"] if has else None
    return v


MAGNITUDES = ("cap_period_months", "cap_multiple", "breach_deadline_hours", "sla_uptime_percent",
              "data_deletion_days")


def _hours(bn):
    n, unit = bn.get("deadline_number"), bn.get("deadline_unit")
    if n is None or unit not in ("hours", "days", "business-days"):
        return None
    return n if unit == "hours" else n * 24


def second_reader_check(firsts, seconds):
    by_id = {r["id"]: r for r in firsts}
    pairs = [(_views(by_id[s["id"]]), _views(s)) for s in seconds if s["id"] in by_id]
    out = {}
    for key in pairs[0][0] if pairs else ():
        both = [(a[key], b[key]) for a, b in pairs if a[key] is not None and b[key] is not None]
        row = _rate(sum(1 for a, b in both if a == b), len(both))
        if key in MAGNITUDES:
            row["passed"] = None if len(both) < MIN_PAIRS else row["agreement"] >= PASS_AGREEMENT
        else:
            row["passed"] = bool(both) and row["agreement"] >= PASS_AGREEMENT
        out[key] = row
    return {"exhibits_read_twice": len(pairs), "fields": out}


def units_of(units, by_id):
    """One record per technology relationship, from the first readings of its exhibits."""
    out = []
    for u in units:
        rs = [by_id[e] for e in u["exhibits"] if e in by_id]
        if not rs:
            continue
        caps = [r for r in rs if r["cap"]["type"] == "ceiling"]
        lead = (next((r for r in caps if r["cap"].get("general")), None) or (caps[0] if caps else None))
        types = [r["cap"]["type"] for r in rs]
        if lead:
            structure = "ceiling" if lead["cap"].get("general") else "ceiling-narrow-only"
        elif "exclusion-only" in types:
            structure = "exclusion-only"
        else:
            structure = None if None in types else "none"
        rec = {"lead": u["lead"], "filer": u["filer"], "filed": u["filed"], "frame": u["frame"], "signed_year": u["signed_year"],
               "supplier": u["supplier"], "customer": u["customer"], "exhibits": [r["id"] for r in rs],
               "structure": structure, "cap": lead["cap"] if lead else None,
               "cap_doc": lead["id"] if lead else None,
               "carveouts": lead["carveouts"] if lead else None,
               "supercap": lead["supercap"] if lead else None}
        for f in PRESENCE[:4] + THREE_VALUED:
            vals = [r[f]["present"] for r in rs]
            hit = next((r for r in rs if r[f]["present"] is True), None)
            rec[f] = {"present": True if hit else (None if any(v in (None, "elsewhere") for v in vals) else False),
                      "doc": hit["id"] if hit else None, **({k: v for k, v in hit[f].items() if k != "present"} if hit else {})}
        slas = [r for r in rs if r["sla_commitment"]["present"] is True]
        sla = next((r for r in slas if r["sla_commitment"].get("kind") == "availability"), slas[0] if slas else None)
        if sla:
            rec["sla_commitment"] = {"present": True, "doc": sla["id"],
                                     **{k: v for k, v in sla["sla_commitment"].items() if k != "present"}}
        for f in PRESENCE[4:]:
            hit = next((r for r in slas if r[f]["present"] is True), None)
            vals = [r[f]["present"] for r in slas]
            rec[f] = {"present": None if not slas else (True if hit else (None if None in vals else False)),
                      "doc": hit["id"] if hit else None, "quote": hit[f]["quote"] if hit else None}
        out.append(rec)
    return out


def _pct(vals, q):
    i = (len(vals) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(vals) - 1)
    return round(vals[lo] * (1 - (i - lo)) + vals[hi] * (i - lo), 3)


def _strata(recs):
    return {"all": recs, "found-by-dpa": [r for r in recs if r["frame"] == "dpa"],
            "found-by-title": [r for r in recs if r["frame"] == "title"],
            **first.sample_strata(recs)}


def presence(recs, value, applies=lambda r: True):
    """Strata for a presence position; `applies` makes it conditional."""
    per = {}
    for s, rs in _strata(recs).items():
        on = [r for r in rs if applies(r)]
        yes = sum(1 for r in on if value(r) is True)
        no = sum(1 for r in on if value(r) is False)
        lo, hi = wilson_ci(yes, yes + no)
        per[s] = {"n": yes + no, "present": yes, "absent": no, "unclear_excluded": len(on) - yes - no,
                  "prevalence": round(yes / (yes + no), 4) if yes + no else None,
                  "wilson95": [round(lo, 4), round(hi, 4)]}
        if len(on) != len(rs):
            per[s]["not_applicable"] = len(rs) - len(on)
    return per


def categorical(recs, value, applies=lambda r: True):
    per = {}
    for s, rs in _strata(recs).items():
        counts = collections.Counter(value(r) for r in rs if applies(r) and value(r) is not None)
        per[s] = {"n": sum(counts.values()), "counts": dict(counts.most_common())}
        if sum(counts.values()) != len(rs):
            per[s]["not_applicable"] = len(rs) - sum(counts.values())
    return per


def distribution(recs, value, applies, unit):
    per = {}
    for s, rs in _strata(recs).items():
        on = [r for r in rs if applies(r)]
        vals = sorted(value(r) for r in on if value(r) is not None)
        d = {"n_present": len(on), "n_parsed": len(vals),
             "coverage": round(len(vals) / len(on), 4) if on else None, "unit": unit}
        if vals:
            d.update({"p25": _pct(vals, .25), "p50": _pct(vals, .5), "p75": _pct(vals, .75),
                      "min": vals[0], "max": vals[-1]})
            top = [[v, k] for v, k in sorted(collections.Counter(vals).items(), key=lambda kv: (-kv[1], kv[0]))
                   if k >= 2][:6]
            if top:
                d["top_values"] = top
        per[s] = d
    return per


PROTECTS = {"both": "mutual", "supplier": "supplier-only", "customer": "customer-only"}


def cap_protects(r):
    """Whose liability the general ceiling limits, in the index's words; None where the reader
    did not say."""
    return PROTECTS.get((r.get("cap") or {}).get("protects"))


def indemnity_direction(r):
    """Which way the indemnities run, from the four indemnity calls: 'mutual' (the supplier gives
    at least one and the customer gives one), 'supplier-only', 'customer-only' or 'none'. None
    where a call that would settle it does not count (its quote was not found)."""
    sup = [r[f]["present"] for f in PRESENCE[:3]]
    cus = r[PRESENCE[3]]["present"]
    s = True if True in sup else (None if None in sup else False)
    if s is None or cus is None:
        return None
    return "mutual" if s and cus else "supplier-only" if s else "customer-only" if cus else "none"


def annual_multiple(r):
    """The ceiling as a multiple of twelve months' fees, where the agreement lets it be told."""
    cap = r["cap"]
    if cap["basis"] in ("fixed-amount", "other"):
        return "not-fee-based"
    if cap["basis"] == "fees-total":
        return "fees-no-period"
    if cap["basis"] == "redacted" or not cap.get("period_months") or not cap.get("multiple"):
        return "figure-withheld-or-unstated"
    m = cap["multiple"] * cap["period_months"] / 12
    return ("under-12-months-fees" if m < 1 else "12-months-fees" if m == 1 else
            "over-12-up-to-24-months-fees" if m <= 2 else "over-24-months-fees")


def exemplars(recs, quote_of, limit=3):
    exs = []
    for r in sorted(recs, key=lambda r: r["filed"], reverse=True):
        q = quote_of(r)
        if q and q[1] and len(exs) < limit and not names_a_person(q[1]):
            exs.append({"doc_id": q[0], "stratum": "found-by-dpa" if r["frame"] == "dpa" else "found-by-title",
                        "filer": r["filer"], "text": q[1]})
    return exs


POPULATION = ("Technology agreements a public company filed as material since 2022, found by a "
              "data-processing-addendum search or by the name of a technology agreement: not a sample of "
              "all negotiated paper.")


def build_positions(recs, audit):
    cu, second = audit["cuad_cap_check"], audit["second_reader"]["fields"]
    general = lambda r: r["structure"] == "ceiling"                      # noqa: E731
    has_sla = lambda r: r["sla_commitment"]["present"] is True            # noqa: E731
    positions, withheld = {}, {}

    data = audit.get("data_terms")       # the third reading (build_index_ex10_data_terms.py), if committed
    if data:
        second = {**second, **data["second_reader"]["fields"]}

    def second_note(key):
        a = second[key]
        return (f"two independent readers agreed on {a['agreement']:.0%} of the {a['compared']} exhibits "
                f"read twice where both calls count")

    def add(pid, kind, short, hyp, strata, gate_keys, cuad_gated=False, twin=None, exs=None, **extra):
        failed = [k for k in gate_keys if second[k]["passed"] is False]
        if cuad_gated and not cu["passed"]:
            failed.append("cuad_cap_check")
        if failed:
            withheld[pid] = failed
            return
        if cuad_gated:
            rate = cu.get("agreement_with_corrected_reference", cu["agreement"])
            caveat = (f"MODEL-READ. Checked against the CUAD cap layer: on {cu['compared']} CUAD contracts read "
                      f"blind, the reader's 'monetary ceiling: yes or no' agreed with it on {cu['agreement']:.0%}"
                      + (f" ({rate:.0%} after every disagreement was read against CUAD's text)"
                         if "agreement_with_corrected_reference" in cu else "")
                      + f"; {second_note('cap_ceiling')}. ")
            check = {"kind": "cuad-cap-layer", "agreement": cu["agreement"], "compared": cu["compared"]}
        else:
            k = gate_keys[0]
            caveat = (f"MODEL-READ, AND NO EXPERT LABEL EXISTS FOR THIS TERM. The only check is consistency: "
                      f"{second_note(k)}. That is not a measure of accuracy. ")
            check = {"kind": "second-reader", "agreement": second[k]["agreement"], "compared": second[k]["compared"]}
        for k in gate_keys:
            if k in MAGNITUDES:
                a = second[k]
                what = {"cap_period_months": "The fee period", "cap_multiple": "The multiplier",
                        "breach_deadline_hours": "The deadline", "sla_uptime_percent": "The percentage",
                        "data_deletion_days": "The number of days"}[k]
                caveat += (f"{what}: the two readers gave the same one in {a['agree']} of "
                           f"{a['compared']} exhibits where both gave one"
                           + ("" if a["passed"] is not None else " (too few to test)") + ". ")
        if "cap_protects" in gate_keys:
            a = second["cap_protects"]
            caveat += (f"Whose liability the ceiling limits: the two readers agreed in {a['agree']} of "
                       f"{a['compared']} exhibits where both found a general ceiling. ")
        caveat += ("Every 'present' rests on a quote found verbatim in the filed text, and every number on "
                   "its appearing in that quote; 'absent' has no quote behind it and is the weaker call. "
                   "Figures omitted under Item 601(b)(10)(iv) cannot be read. " + POPULATION)
        pos = {"corpus": CORPUS_ID, "kind": kind, "short_description": f"{short} (signed technology agreements, filed 2022 onward)",
               "hypothesis": hyp, "strata": strata, "caveat": caveat, "reader_check": check, **extra}
        if twin:
            pos["see_also"] = twin
        if exs:
            pos["exemplars"] = exs
        positions[pid] = pos

    capq = lambda r: (r["cap_doc"], r["cap"]["quote"]) if general(r) else None    # noqa: E731
    add("edgar-tech-cap-structure", "categorical", "Liability cap structure",
        "How the agreement limits liability: a monetary ceiling on liability generally ('ceiling'), a ceiling "
        "confined to one kind of claim ('ceiling-narrow-only'), an exclusion of kinds of damages with no "
        "ceiling ('exclusion-only'), or no limitation at all ('none').",
        categorical(recs, lambda r: r["structure"]), [], cuad_gated=True, twin="cuad-cap-structure",
        exs=exemplars(recs, capq),
        ceiling_protects=dict(collections.Counter(r["cap"].get("protects") or "unstated"
                                                  for r in recs if general(r)).most_common()))
    add("edgar-tech-cap-basis", "categorical", "Liability cap basis",
        "Of agreements with a general monetary ceiling: what the ceiling is measured by. 'redacted' means "
        "the measure itself was omitted from the filing.",
        categorical(recs, lambda r: VENDOR_BASIS[r["cap"]["basis"]], general), ["cap_basis"], cuad_gated=True,
        twin="vendor-cap-basis", exs=exemplars(recs, capq))
    add("edgar-tech-cap-protects", "categorical", "Whose liability the cap limits: mutual or one party's",
        "Of agreements with a general monetary ceiling: whether the same ceiling limits each party's "
        "liability ('mutual') or only the supplier's ('supplier-only') or only the customer's ('customer-only').",
        categorical(recs, cap_protects, general), ["cap_protects"], cuad_gated=True,
        exs=exemplars(recs, lambda r: capq(r) if general(r) and cap_protects(r) == "supplier-only" else None))
    add("edgar-tech-cap-multiple", "categorical", "Liability cap as a multiple of annual fees",
        "Of agreements with a general monetary ceiling: the ceiling's fee measure as a multiple of twelve "
        "months' fees (multiplier times period). 'figure-withheld-or-unstated' counts ceilings whose "
        "period or multiplier is redacted or not stated; a greater-of or lesser-of ceiling is placed by its fee limb.",
        categorical(recs, annual_multiple, general), ["cap_period_months", "cap_multiple"], cuad_gated=True,
        exs=exemplars(recs, lambda r: capq(r) if general(r) and annual_multiple(r).startswith("over") else None))
    add("edgar-tech-cap-lookback-magnitude", "distribution", "Liability cap fee period — magnitude (months)",
        "Of agreements with a general monetary ceiling: the period of the fee measure in months, where one "
        "is stated and not redacted.",
        distribution(recs, lambda r: r["cap"].get("period_months"), general, "months"), ["cap_period_months"],
        cuad_gated=True, twin="vendor-cap-lookback-magnitude", source_presence_position=None)
    add("edgar-tech-cap-carveouts", "presence", "Carve-outs from the liability cap",
        "Of agreements with a general monetary ceiling: at least one kind of liability is excepted from it and left unlimited.",
        presence(recs, lambda r: r["carveouts"]["present"], general), ["carveouts"], twin="cuad-uncapped-liability",
        exs=exemplars(recs, lambda r: (r["cap_doc"], r["carveouts"].get("quote")) if general(r) else None))
    labels = {"indemnification": "indemnification obligations", "confidentiality": "breach of confidentiality",
              "data-protection-security": "data-protection or security breach",
              "gross-negligence-wilful-misconduct": "gross negligence, wilful misconduct or fraud",
              "ip": "infringement or misuse of the other party's IP", "payment-obligations": "payment obligations",
              "death-injury-property": "death, personal injury or property damage"}
    for c in INDEXED_CATEGORIES:
        add(f"edgar-tech-cap-carveout-{c}", "presence", f"Cap carve-out: {labels[c]}",
            f"Of agreements with a general monetary ceiling: liability for {labels[c]} is excepted from the "
            "ceiling and left unlimited (a higher ceiling for it is counted separately, not here).",
            presence(recs, lambda r, c=c: (None if r["carveouts"]["present"] is None else
                                           c in (r["carveouts"].get("categories") or [])), general),
            [f"carveout:{c}"],
            exs=exemplars(recs, lambda r, c=c: (r["cap_doc"], r["carveouts"].get("quote"))
                          if general(r) and c in (r["carveouts"].get("categories") or []) else None, 2))
    covers = collections.Counter(c for r in recs if general(r) and r["supercap"]["present"] is True
                                 for c in r["supercap"].get("categories") or [])
    add("edgar-tech-supercap", "presence", "Super-cap: a higher ceiling for named claims",
        "Of agreements with a general monetary ceiling: a distinct, higher ceiling applies to a named class "
        "of claims such as data protection, security, confidentiality or indemnities.",
        presence(recs, lambda r: r["supercap"]["present"], general), ["supercap"], twin="vendor-liability-supercap",
        exs=exemplars(recs, lambda r: (r["cap_doc"], r["supercap"].get("quote")) if general(r) else None),
        supercap_covers=dict(covers.most_common()))
    for key, short, hyp, twin in (
            ("supplier_ip_indemnity", "Supplier IP indemnity",
             "The supplier must defend or indemnify the customer against third-party intellectual-property claims.",
             "vendor-vendor-ip-indemnity"),
            ("supplier_data_indemnity", "Supplier indemnity for data breach or confidentiality breach",
             "The supplier must indemnify the customer for a security incident or data breach, or for breach of "
             "its confidentiality or data-protection obligations.", None),
            ("supplier_general_indemnity", "Supplier indemnity for breach, negligence or violation of law",
             "The supplier must indemnify the customer for its breach of the agreement generally, its negligence "
             "or misconduct, or its violation of law.", None),
            ("customer_indemnity", "Customer indemnity",
             "The customer must defend or indemnify the supplier against third-party claims.", None)):
        add(f"edgar-tech-{key.replace('_', '-')}", "presence", short, hyp,
            presence(recs, lambda r, key=key: r[key]["present"]), [key], twin=twin,
            exs=exemplars(recs, lambda r, key=key: (r[key]["doc"], r[key].get("quote"))))
    add("edgar-tech-indemnity-direction", "categorical", "Which way the indemnities run: mutual or one party's",
        "Whether the supplier and the customer each give an indemnity ('mutual': the supplier gives at least "
        "one of the IP, data or general indemnities and the customer gives one), only the supplier does "
        "('supplier-only'), only the customer does ('customer-only'), or neither ('none'). Derived from the "
        "four indemnity calls; it says nothing of how wide each indemnity is.",
        categorical(recs, indemnity_direction), ["indemnity_direction", *PRESENCE[:4]])
    add("edgar-tech-breach-notification", "presence", "Security-incident notice to the customer",
        "The supplier must notify the customer of a security incident, data breach or unauthorised "
        "access affecting the customer's data. Agreements that send the duty to a data processing agreement "
        "or policy not in the filing are unclear, not absent.",
        presence(recs, lambda r: r["breach_notification"]["present"]), ["breach_notification"],
        twin="vendor-breach-notification",
        exs=exemplars(recs, lambda r: (r["breach_notification"]["doc"], r["breach_notification"].get("quote"))))
    add("edgar-tech-breach-notification-magnitude", "distribution", "Security-incident notice deadline — magnitude (hours)",
        "Of agreements with a security-incident notice duty: the deadline in hours where a number is stated "
        "(days counted as 24 hours each, business days included); 'promptly' and 'without undue delay' carry no number.",
        distribution(recs, lambda r: _hours(r["breach_notification"]),
                     lambda r: r["breach_notification"]["present"] is True, "hours"),
        ["breach_notification", "breach_deadline_hours"], twin="vendor-breach-notification-magnitude",
        source_presence_position="edgar-tech-breach-notification")
    slaq = lambda r: (r["sla_commitment"]["doc"], r["sla_commitment"].get("quote")) if has_sla(r) else None  # noqa: E731
    add("edgar-tech-sla-commitment", "presence", "Quantified service level of any kind",
        "The agreement commits the supplier to a quantified service level (availability, response or "
        "resolution times, processing accuracy). Agreements that send service levels to a schedule or page "
        "not in the filing are unclear, not absent.",
        presence(recs, lambda r: r["sla_commitment"]["present"]), ["sla_commitment"], exs=exemplars(recs, slaq))
    add("edgar-tech-sla-availability", "presence", "Availability or uptime commitment",
        "The agreement commits the supplier to an availability or uptime percentage.",
        presence(recs, lambda r: (None if r["sla_commitment"]["present"] is None else
                                  has_sla(r) and r["sla_commitment"].get("kind") == "availability")),
        ["sla_availability"], twin="vendor-sla-commitment",
        exs=exemplars(recs, lambda r: slaq(r) if has_sla(r) and r["sla_commitment"].get("kind") == "availability" else None))
    add("edgar-tech-sla-uptime-magnitude", "distribution", "Availability commitment — magnitude (percent)",
        "Of agreements with an availability commitment: the percentage committed, where it is not redacted.",
        distribution(recs, lambda r: r["sla_commitment"].get("uptime_percent"),
                     lambda r: has_sla(r) and r["sla_commitment"].get("kind") == "availability", "percent"),
        ["sla_availability", "sla_uptime_percent"], twin="vendor-sla-uptime-magnitude",
        source_presence_position="edgar-tech-sla-availability")
    for key, short, hyp, twin in (
            ("sla_credits", "Service credits for missed service levels",
             "Of agreements with a quantified service level: missing it entitles the customer to service "
             "credits, a fee reduction or a refund.", None),
            ("sla_credits_sole_remedy", "Service credits as the sole remedy",
             "Of agreements with a quantified service level: credits (or the stated SLA remedies) are the "
             "customer's sole or exclusive remedy for missing it.", "vendor-sla-credits-sole-remedy"),
            ("sla_termination_right", "Termination right for repeated service-level failure",
             "Of agreements with a quantified service level: the customer may terminate for repeated, "
             "sustained or severe failure to meet it.", "vendor-sla-termination-right")):
        add(f"edgar-tech-{key.replace('_', '-')}", "presence", short, hyp,
            presence(recs, lambda r, key=key: r[key]["present"], has_sla), [key], twin=twin,
            exs=exemplars(recs, lambda r, key=key: (r[key]["doc"], r[key].get("quote"))))
    if data:
        dq = lambda key: (lambda r: (r[key]["doc"], r[key].get("quote")))   # noqa: E731
        for key, pid, short, hyp, twin in (
                ("subprocessor_control", "edgar-tech-subprocessor-control",
                 "Consent or notice before the supplier uses a subcontractor or subprocessor",
                 "The supplier must obtain the customer's consent, or give advance notice, before it uses a "
                 "subcontractor, subprocessor or other third party to perform the services or handle the "
                 "customer's data. Free subcontracting with the supplier staying responsible is absent.",
                 "vendor-subprocessor-notice"),
                ("data_return_deletion", "edgar-tech-data-return-deletion",
                 "Return or deletion of the customer's data at exit",
                 "At or after expiry or termination the supplier must return, make available for export, "
                 "delete or destroy the customer's data. A return-or-destroy clause for confidential "
                 "information that does not name the customer's data is absent.",
                 "vendor-data-deletion-at-exit"),
                ("security_audit_right", "edgar-tech-security-audit-right",
                 "Customer's right to audit the supplier's security or compliance",
                 "The customer, its auditor or its regulator may audit, inspect or assess the supplier's "
                 "security, data handling, facilities, systems or compliance with the agreement. An audit of "
                 "fees or licence usage only, or the supplier's audit of the customer, is absent.",
                 "vendor-customer-audit-right"),
                ("audit_reports", "edgar-tech-audit-reports",
                 "Third-party audit reports or certifications given to the customer",
                 "The supplier must provide or make available a third-party audit report, attestation or "
                 "certification of its controls (SOC 1 or 2, ISO 27001 and the like), or maintain one and give "
                 "evidence of it. A bare statement that it holds one is absent.",
                 "vendor-audit-reports")):
            add(pid, "presence", short,
                hyp + " Agreements that send the subject to a document not in the filing are unclear, not absent.",
                presence(recs, lambda r, key=key: r[key]["present"]), [key], twin=twin,
                exs=exemplars(recs, dq(key)))
        add("edgar-tech-data-deletion-magnitude", "distribution",
            "Deadline to return or delete the customer's data at exit — magnitude (days)",
            "Of agreements with a duty to return or delete the customer's data at exit: the number of days "
            "after termination where one is stated (months counted as 30 days).",
            distribution(recs, lambda r: r["data_return_deletion"].get("days"),
                         lambda r: r["data_return_deletion"]["present"] is True, "days"),
            ["data_return_deletion", "data_deletion_days"], twin="vendor-data-deletion-magnitude",
            source_presence_position="edgar-tech-data-return-deletion")
    for p in positions.values():
        if p.get("source_presence_position", "x") is None:
            del p["source_presence_position"]
    return positions, withheld


def build(into):
    with open(READINGS) as fh:
        rd = yaml.safe_load(fh)
    with open(CALIB) as fh:
        calib = yaml.safe_load(fh)["readings"]
    verdicts = {}
    vpath = os.path.join(DATA, "ex10-terms-adjudication.yaml")
    if os.path.exists(vpath):
        with open(vpath) as fh:
            verdicts = yaml.safe_load(fh)["verdicts"]
    units, first_by_id = tech_exhibits()
    by_id = {r["id"]: r for r in rd["readings"]}
    recs = units_of(units, by_id)
    again = collections.Counter()
    for r in rd["readings"]:
        f, typ = first_by_id[r["id"]]["answers"]["cap_on_liability"], r["cap"]["type"]
        if f is not None and typ is not None:
            again[("same" if f == (typ != "none") else "differ")] += 1
    audit = {
        "what": "checks on the second reading of the signed technology agreements (" + RUBRIC + ")",
        "rules": "fixed 2026-12-03 before reading; see the docstring of scripts/build_index_ex10_terms.py",
        "cuad_cap_check": cuad_check(calib, verdicts),
        "second_reader": second_reader_check(rd["readings"], rd["second_readings"]),
        "first_reading_cap_on_liability": dict(_rate(again["same"], sum(again.values())),
                                               note="this reading's 'any limitation' beside the first "
                                                    "rubric's cap-on-liability answer, exhibit by exhibit"),
        "corpus": {"exhibits_read": len(rd["readings"]), "relationships": len(recs),
                   "quotes_not_found": sum(len(r["quotes_not_found"]) for r in rd["readings"]),
                   "numbers_or_categories_dropped": dict(collections.Counter(
                       d for r in rd["readings"] for d in r["dropped"]).most_common())},
        "limits": ["The CUAD cap layer is pattern-read from expert spans, not expert-labelled structure.",
                   "Second-reader agreement shows two readers of the same kind read alike. It cannot show "
                   "that either is right, and a shared habit of misreading would not appear.",
                   f"{SECOND_READS} exhibits read twice: each agreement rate carries a wide interval, and "
                   "conditional fields are compared on fewer."],
    }
    import build_index_ex10_data_terms as data_terms
    drd = data_terms.load()
    if drd:
        data_terms.attach(recs, drd)
        audit["data_terms"] = {
            "what": "a third reading of the same exhibits for four data terms (" + data_terms.RUBRIC + ")",
            "rules": "fixed 2026-12-05 before reading; see the docstring of scripts/build_index_ex10_data_terms.py",
            "exhibits_read": len(drd["readings"]),
            "quotes_not_found": sum(len(r["quotes_not_found"]) for r in drd["readings"]),
            "numbers_dropped": sum(len(r["dropped"]) for r in drd["readings"]),
            "second_reader": data_terms.second_reader_check(drd)}
    positions, withheld = build_positions(recs, audit)
    audit["indexed"], audit["withheld"] = sorted(positions), withheld
    with open(AUDIT, "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    st = _strata(recs)
    cu = audit["cuad_cap_check"]
    corpus = {
        "name": "EDGAR signed technology agreements, filed 2022 onward: negotiated terms",
        "measurement": "model-extracted",
        "citation": ("The technology relationships of the edgar-ex10-2022 corpus (EX-10 exhibits filed on SEC "
                     "EDGAR since 2022-01-01), read a second time under " + RUBRIC + "; cap structure checked "
                     "against the CUAD cap layer (Hendrycks et al. 2021, CC BY 4.0), the rest by a second reader"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": len(recs),
        "contract_type": ("signed services and technology agreements filed as material contracts "
                          "(US filers): the technology relationships"),
        "exhibits_read": len(rd["readings"]),
        "positions_withheld": withheld,
        "strata_definitions": {
            "all": f"All {len(recs)} technology relationships with governing terms on file",
            "found-by-dpa": f"Relationships with an exhibit found by the data-processing-addendum search, n={len(st['found-by-dpa'])}",
            "found-by-title": f"Relationships found only by the name of a technology agreement, n={len(st['found-by-title'])}",
            **first.sample_definitions(recs)},
        "calibration_notes": [
            "MODEL-READ: a model read each exhibit in full under a fixed rubric. Every 'present' rests on a "
            "quote found verbatim in the filed text and every number on its appearing inside that quote; a "
            "call that failed either check is not counted. 'Absent' has no quote behind it.",
            f"CAP STRUCTURE is the only part with an outside reference. On {cu['compared']} CUAD contracts read "
            f"blind the reader's 'monetary ceiling: yes or no' agreed with the CUAD cap layer on {cu['agreement']:.0%}"
            + (f", and on {cu['agreement_with_corrected_reference']:.0%} once each disagreement was read against "
               "CUAD's text (verdicts in data/ex10-terms-audit.json)" if "agreement_with_corrected_reference" in cu else "")
            + ". The layer is itself pattern-read from expert spans.",
            f"CARVE-OUTS, SUPER-CAPS, INDEMNITIES, BREACH NOTICE AND SERVICE LEVELS HAVE NO EXPERT LABEL. "
            f"{audit['second_reader']['exhibits_read_twice']} exhibits were read twice by independent readers; a "
            "field is indexed only at 90% agreement between them. That shows consistency, not accuracy. "
            f"Withheld: {', '.join(sorted(withheld)) or 'none'}.",
            "REDACTION: filers may omit figures under Item 601(b)(10)(iv). A redacted ceiling is still counted "
            "as a ceiling; its amount, period or multiple is not readable and each magnitude position reports "
            "how many it could parse.",
            "CONDITIONAL positions (carve-outs and super-cap: of agreements with a general ceiling; credits, "
            "sole remedy and termination: of agreements with a quantified service level) must be quoted as a "
            "share of those agreements, never of all.",
            "Population: what public companies filed as material and what two searches found; long agreements "
            "(over 45,000 words) were never read. The unit is a relationship between two parties.",
            *first.sample_notes(recs)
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
    pr.add_argument("--cuad-json", required=True)
    pr.add_argument("--cache", default=".edgar-cache")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--cuad-json", required=True)
    b = sub.add_parser("build")
    b.add_argument("--into")
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.run, args.cuad_json, args.cache)
    elif args.cmd == "collect":
        collect(args.run, args.cuad_json)
    else:
        build(args.into)
