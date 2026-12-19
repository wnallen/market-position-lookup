#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""SLA re-score: any uptime number undertaken in the contract counts; framing and remedy apart.

Until 2026-12-19 `sla_commitment` asked three things at once: is a number stated, is it more
than an efforts promise, and does a credit back it. An efforts-framed number with no credit was
`absent`. The owner's decision of 2026-12-19: an efforts obligation is still an obligation, so
`sla_commitment` is `present` whenever the contract undertakes an uptime percentage, and two
new details say what kind of undertaking it is:

    sla_obligation   firm | efforts
    sla_remedy       credit | termination | credit-and-termination | none

This reads every record again for those, under references/vendor-sla-obligation-rubric.md.

  prepare   lay the texts out for two readers (neutral names, a different order for each).
            A record with an SLA: its SLA document, and the document its SLA quote came from.
            A record without one: every passage of every document of the vendor in which a
            percentage of 90 or more stands within 250 characters of availability wording; a
            record with no such passage is `screened` and not read. --reader c lays out, for a
            third reader, only the vendors on which a and b differ.
  collect   take one reader's JSON, check every quote against the file read, store the reading
            in data/vendor-sla-rescore.yaml.
  apply     settle and write data/vendor-corpus.yaml.
  show      print the outcome per vendor.

Rules fixed on 2026-12-19, before any text was given to a reader:

  * TEXTS. As fetched on 2026-12-19: the vendor's page as it stands, or the pinned Open Terms
    Archive snapshot where the page could not be reached. A document over 12,000 words is
    given as excerpts: each passage with a percentage of 90 or more, or the words "service
    credit", with 6,000 characters either side. A record whose SLA text could not be fetched
    keeps its `sla_commitment` and takes `unclear` for both new details.
  * TWO READERS, apart, of different models, neither shown the record. A `present`, or an
    obligation, whose quote is not found in the file counts as no answer.
  * SETTLING. A value is settled when a and b give the same answer. Where they differ a third
    reader reads the vendor and two of three settle it; with no two alike it is `unclear`.
  * A RECORD WITH AN SLA keeps it, with its number, plan scope and sole-remedy call: those were
    read and checked before, and this reading does not re-score them. If the settled reading
    says no number is undertaken, or gives another number, the vendor is listed under
    `differs_from_record` and nothing is changed. `sla_termination_right` is corrected only
    where the settled reading is against the record, and the correction is listed.
  * A RECORD WITHOUT AN SLA becomes `present` when the settled reading finds an undertaken
    number; its details are then the settled ones.
  * `sla_remedy` follows from the settled credit call and the record's termination right;
    `unclear` if either is.
  * NOT A SCORE. Agreement between two readings is reported per field and is not an accuracy
    figure. The reader audit (data/vendor-reader-audit.json) is not changed by this.

    python3 scripts/vendor_sla_rescore.py prepare --store DIR --run DIR [--reader c]
    python3 scripts/vendor_sla_rescore.py collect --run DIR --reader a|b|c
    python3 scripts/vendor_sla_rescore.py apply
"""
import argparse
import collections
import hashlib
import json
import os
import random
import re
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_index_vendor as biv  # noqa: E402
import ota_sync  # noqa: E402
import vendor_second_reading as vsr  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESCORE = os.path.join(ROOT, "data", "vendor-sla-rescore.yaml")
RECHECK = os.path.join(ROOT, "data", "vendor-sla-recheck.yaml")
CORPUS = os.path.join(ROOT, "data", "vendor-corpus.yaml")
SEED = 20261220
READ_ON = "2026-12-19"
WHOLE_MAX = 12000
PCT = re.compile(r"(?<![\d.])(?:9\d(?:[.,]\d+)?|100)\s?(?:%|percent|per cent)", re.I)
NEAR = re.compile(r"availab|uptime|up-time|service level|downtime|\bSLA\b", re.I)
CREDIT = re.compile(r"service credits?", re.I)
STATUSES = ("sla_number", "sla_credit", "sla_termination_right", "sla_credits_sole_remedy")
REMEDY = {("present", "present"): "credit-and-termination", ("present", "absent"): "credit",
          ("absent", "present"): "termination", ("absent", "absent"): "none"}


def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def dump(obj, path):
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(obj, fh, sort_keys=False, allow_unicode=True, width=110)


def _text(store, vendor, role):
    p = os.path.join(store, vsr.slug(vendor), role + ".txt")
    if not os.path.exists(p):
        return "", None
    with open(p, encoding="utf-8") as fh:
        text = fh.read()
    how = None
    if os.path.exists(p + ".how"):
        with open(p + ".how") as fh:
            how = fh.read().strip()
    return text, how


def windows(text, spans, pad):
    """Merged [start, end) windows of `pad` characters around each span."""
    out = []
    for a, b in sorted((max(0, s - pad), min(len(text), e + pad)) for s, e in spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def screen(text):
    return [m.span() for m in PCT.finditer(text)
            if NEAR.search(text[max(0, m.start() - 250):m.end() + 250])]


def layout(store, rec, extra=None):
    """(file text, [document entries]) for one vendor, or (None, why)."""
    name, f = rec["vendor"], rec["fields"]
    docs = {role: (title, url) for role, title, url, _ in vsr.documents_of(rec)}
    if extra:                                   # a document the re-check found, not on the record
        docs["sla"] = (extra["document"], extra["url"])
    has = f["sla_commitment"]["status"] == "present" or bool(extra)
    if has:
        src = f["sla_commitment"].get("quote_source") or "main"
        roles = (["sla"] if "sla" in docs else []) + ([src] if src != "sla" and not extra else [])
    else:
        roles = list(docs)
    parts, entries = [], []
    for role in roles:
        text, how = _text(store, name, role)
        if extra and role == "sla":
            with open(os.path.join(store, "_recheck", vsr.slug(name) + ".txt"), encoding="utf-8") as fh:
                text, how = fh.read(), extra["source"]
        if len(text.split()) < 300:
            if has:
                return None, f"{role} text could not be fetched"
            continue
        spans = screen(text)
        entry = {"role": role, "document": docs[role][0], "url": docs[role][1], "source": how,
                 "words": len(text.split()), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
        if has and len(text.split()) <= WHOLE_MAX:
            parts.append(f"===== DOCUMENT: {role} — {docs[role][0]} =====\n{vsr._wrap(text)}\n")
            entry["given"] = "whole"
        else:
            if has:
                spans = [m.span() for m in PCT.finditer(text)] + [m.span() for m in CREDIT.finditer(text)]
            if not spans:
                continue
            w = windows(text, spans, 6000 if has else 3000)
            parts.append(f"===== DOCUMENT: {role} — {docs[role][0]} =====\n" + "".join(
                f"===== EXCERPT =====\n{vsr._wrap(text[a:b])}\n" for a, b in w))
            entry["given"] = f"{len(w)} excerpts"
        entries.append(entry)
    if not parts:
        return None, "screened: no percentage of 90 or more near availability wording"
    return "".join(parts), entries


def _extras(store):
    """SLA documents the re-check of the same day found and that are not on a record."""
    out = {}
    recs = {r["vendor"]: r for r in load(CORPUS)["vendors"]}
    for e in load(RECHECK)["vendors"]:
        d = e.get("sla_read")
        if d and recs[e["vendor"]]["fields"]["sla_commitment"]["status"] != "present" \
                and os.path.exists(os.path.join(store, "_recheck", vsr.slug(e["vendor"]) + ".txt")):
            out[e["vendor"]] = d
    return out


def prepare(store, run, reader=None):
    recs = load(CORPUS)["vendors"]
    doc = load(RESCORE) if os.path.exists(RESCORE) else {"vendors": []}
    keymap_path = os.path.join(run, "keymap.json")
    keymap = {}
    if os.path.exists(keymap_path):
        with open(keymap_path, encoding="utf-8") as fh:
            keymap = json.load(fh)
    if reader == "c":
        with open(os.path.join(run, "files.json"), encoding="utf-8") as fh:
            every = json.load(fh)
        files = {v["vendor"]: every[v["vendor"]] for v in doc["vendors"] if v.get("readings") and differs(v)}
    else:
        extras, files, vendors = _extras(store), {}, []
        for rec in recs:
            name = rec["vendor"]
            text, info = layout(store, rec, extras.get(name))
            e = {"vendor": name, "was": rec["fields"]["sla_commitment"]["status"]}
            if text is None:
                e["not_read"] = info
            else:
                e["texts_read"] = info
                files[name] = text
            vendors.append(e)
        doc = {"vendors": vendors}
    for r in ([reader] if reader else ["a", "b"]):
        order = sorted(files)
        random.Random(SEED + ord(r)).shuffle(order)
        for i, name in enumerate(order):
            batch = f"{r}{i // 10 + 1:02d}"
            os.makedirs(os.path.join(run, batch, "docs"), exist_ok=True)
            os.makedirs(os.path.join(run, batch, "out"), exist_ok=True)
            fn = f"vendor_{i + 1:02d}"
            with open(os.path.join(run, batch, "docs", fn + ".txt"), "w", encoding="utf-8") as fh:
                fh.write(files[name])
            keymap[f"{batch}/{fn}"] = name
    if reader != "c":
        with open(os.path.join(run, "files.json"), "w", encoding="utf-8") as fh:
            json.dump(files, fh)
    with open(keymap_path, "w", encoding="utf-8") as fh:
        json.dump(keymap, fh, indent=1)
    if reader != "c":
        dump(doc, RESCORE)
    print(f"{len(files)} vendors laid out for reader(s) {reader or 'a, b'}; "
          f"{sum(1 for v in doc['vendors'] if v.get('not_read'))} not read")


def clean(raw, ntext):
    """A reader's JSON -> the stored reading; a quote not found turns its answer to None."""
    out, bad = {}, []
    for k in STATUSES:
        v = raw.get(k)
        if not isinstance(v, dict) or v.get("status") not in ("present", "absent", "unclear"):
            continue
        if v["status"] == "present":
            if vsr._found(v.get("quote"), ntext):
                out[k] = {"status": "present", "quote": re.sub(r"\s+", " ", v["quote"]).strip()}
            else:
                out[k] = {"status": None}
                bad.append(k)
        else:
            out[k] = {"status": v["status"]}
    if (out.get("sla_number") or {}).get("status") != "present":
        return {k: v for k, v in out.items() if k == "sla_number"}, bad
    o = raw.get("sla_obligation")
    if isinstance(o, dict) and o.get("value") in ("firm", "efforts"):
        if vsr._found(o.get("quote"), ntext):
            out["sla_obligation"] = {"value": o["value"], "quote": re.sub(r"\s+", " ", o["quote"]).strip()}
        else:
            out["sla_obligation"] = {"value": None}
            bad.append("sla_obligation")
    p = raw.get("sla_uptime_pct")
    if isinstance(p, (int, float)) and not isinstance(p, bool):
        out["sla_uptime_pct"] = p
    if raw.get("sla_plan_scope") in biv.ENUM_ALLOWED["sla_plan_scope"]:
        out["sla_plan_scope"] = raw["sla_plan_scope"]
    if isinstance(raw.get("note"), str):
        out["note"] = raw["note"][:400]
    return out, bad


def collect(run, reader):
    with open(os.path.join(run, "keymap.json"), encoding="utf-8") as fh:
        keymap = json.load(fh)
    doc = load(RESCORE)
    by = {v["vendor"]: v for v in doc["vendors"]}
    got = missing = 0
    for key, name in sorted(keymap.items()):
        batch, fn = key.split("/")
        if batch[0] != reader:
            continue
        p = os.path.join(run, batch, "out", fn + ".json")
        if not os.path.exists(p):
            missing += 1
            print("MISSING", key, name)
            continue
        with open(p, encoding="utf-8") as fh:
            raw = json.load(fh)
        with open(os.path.join(run, batch, "docs", fn + ".txt"), encoding="utf-8") as fh:
            ntext = ota_sync.norm(fh.read())
        fields, bad = clean(raw, ntext)
        by[name].setdefault("readings", {})[reader] = {**fields, **({"quotes_not_found": bad} if bad else {})}
        got += 1
        if bad:
            print(f"{name}: quotes not found: {bad}")
    dump(doc, RESCORE)
    print(f"reader {reader}: {got} readings collected, {missing} missing")


def answer(reading, key):
    v = reading.get(key)
    if isinstance(v, dict):
        return v.get("status", v.get("value"))
    return v


KEYS = ("sla_number", "sla_uptime_pct", "sla_obligation", "sla_credit", "sla_termination_right",
        "sla_plan_scope", "sla_credits_sole_remedy")


def differs(entry):
    a, b = entry["readings"].get("a") or {}, entry["readings"].get("b") or {}
    return [k for k in KEYS if answer(a, k) != answer(b, k)]


def settle(entry):
    """{key: (answer, quote)} by a = b, else two of three; ('unclear', None) with no two alike."""
    rd = entry["readings"]
    out = {}
    for k in KEYS:
        votes = [(answer(rd[r], k), (rd[r].get(k) or {}).get("quote") if isinstance(rd[r].get(k), dict) else None)
                 for r in ("a", "b", "c") if r in rd]
        tally = collections.Counter(v for v, _ in votes[:2])
        if len(votes) > 2 and len(tally) > 1:
            tally = collections.Counter(v for v, _ in votes)
        top, n = tally.most_common(1)[0]
        if n >= 2:
            out[k] = (top, next((q for v, q in votes if v == top and q), None))
        else:
            out[k] = ("unclear", None)
    return out


def apply():
    doc, corpus = load(RESCORE), load(CORPUS)
    recs = {r["vendor"]: r for r in corpus["vendors"]}
    agree = collections.Counter()
    compared = collections.Counter()
    for e in doc["vendors"]:
        rec, f = recs[e["vendor"]], recs[e["vendor"]]["fields"]
        for k in ("settled", "differs_from_record", "corrected", "outcome"):
            e.pop(k, None)
        had = e["was"] == "present"
        if not e.get("readings"):
            if e["was"] == "present":
                f["sla_obligation"] = f["sla_remedy"] = "unclear"
                e["outcome"] = "kept; text not fetched, details unclear"
            else:
                e["outcome"] = "screened"
            e["now"] = f["sla_commitment"]["status"]
            continue
        for k in KEYS:
            a, b = (e["readings"].get(r) or {} for r in ("a", "b"))
            if answer(a, "sla_number") == answer(b, "sla_number") == "present" or k == "sla_number":
                compared[k] += 1
                agree[k] += answer(a, k) == answer(b, k)
        s = settle(e)
        e["settled"] = {k: v[0] for k, v in s.items() if v[0] is not None}
        number = s["sla_number"][0]
        if had:
            diff = []
            if number != "present":
                diff.append(f"sla_number: record present, reading {number}")
            elif s["sla_uptime_pct"][0] != f.get("sla_uptime_pct"):
                diff.append(f"sla_uptime_pct: record {f.get('sla_uptime_pct')}, reading {s['sla_uptime_pct'][0]}")
            for k in ("sla_plan_scope", "sla_credits_sole_remedy"):
                mine = f[k]["status"] if isinstance(f.get(k), dict) else f.get(k)
                if number == "present" and s[k][0] not in (mine, "unclear", None):
                    diff.append(f"{k}: record {mine}, reading {s[k][0]}")
            tr, q = s["sla_termination_right"]
            if number == "present" and tr in ("present", "absent") and tr != f["sla_termination_right"]["status"]:
                if tr == "absent" or q:
                    e["corrected"] = [f"sla_termination_right: {f['sla_termination_right']['status']} -> {tr}"]
                    f["sla_termination_right"] = ({"status": "present", "quote": q, "quote_source": "sla"}
                                                  if tr == "present" else {"status": "absent"})
            if diff:
                e["differs_from_record"] = diff
            ob = s["sla_obligation"][0] if number == "present" else "unclear"
            cr = s["sla_credit"][0] if number == "present" else "unclear"
            e["outcome"] = "kept"
        elif number == "present" and isinstance(s["sla_uptime_pct"][0], (int, float)):
            src = e["texts_read"][0]
            role = src["role"]
            f["sla_commitment"] = {"status": "present", "quote": s["sla_number"][1],
                                   **({"quote_source": role} if role != "main" else {})}
            f["sla_uptime_pct"] = s["sla_uptime_pct"][0]
            f["sla_plan_scope"] = s["sla_plan_scope"][0] if s["sla_plan_scope"][0] in \
                biv.ENUM_ALLOWED["sla_plan_scope"] else "plan-gated"
            for k in ("sla_credits_sole_remedy", "sla_termination_right"):
                st, q = s[k]
                f[k] = ({"status": "present", "quote": q, **({"quote_source": role} if role != "main" else {})}
                        if st == "present" and q else {"status": st if st in ("absent", "unclear") else "unclear"})
            rec["sla_document"] = src["document"]
            if role == "sla" and not any(x["name"] == "sla" for x in rec.get("supplements") or []):
                rec.setdefault("supplements", []).append(
                    {"name": "sla", "document": src["document"], "url": src["url"],
                     "source": src["source"], "read": READ_ON})
            ob, cr = s["sla_obligation"][0], s["sla_credit"][0]
            e["outcome"] = "absent to present" if e["was"] == "absent" else f"{e['was']} to present"
        else:
            e["outcome"] = "no undertaken number; unchanged"
            e["now"] = f["sla_commitment"]["status"]
            continue
        f["sla_obligation"] = ob if ob in ("firm", "efforts") else "unclear"
        f["sla_remedy"] = REMEDY.get((cr, f["sla_termination_right"]["status"]), "unclear")
        e["now"] = "present"
    doc["agreement_of_readers_a_and_b"] = {
        k: f"{agree[k]} of {compared[k]}" for k in KEYS if compared[k]}
    doc["what"] = ("every vendor record read again on 2026-12-19 for whether the contract undertakes an "
                   "uptime number, how the undertaking is framed and what backs it "
                   "(scripts/vendor_sla_rescore.py; references/vendor-sla-obligation-rubric.md). "
                   "Agreement between two model readers is not an accuracy figure.")
    doc = {"what": doc.pop("what"), "agreement_of_readers_a_and_b": doc.pop("agreement_of_readers_a_and_b"),
           **doc}
    biv.validate(corpus["vendors"])
    with open(CORPUS, encoding="utf-8") as fh:
        header = [ln for ln in fh if ln.startswith("#")]
    dump(doc, RESCORE)
    with open(CORPUS, "w", encoding="utf-8") as fh:
        fh.writelines(header)
        yaml.safe_dump(corpus, fh, sort_keys=False, allow_unicode=True, width=120)
    show()


def show():
    doc = load(RESCORE)
    recs = {r["vendor"]: r for r in load(CORPUS)["vendors"]}
    print(doc.get("agreement_of_readers_a_and_b"))
    for e in doc["vendors"]:
        f = recs[e["vendor"]]["fields"]
        if e.get("readings") or e["was"] == "present":
            print(f"{e['vendor'][:28]:28s} {e.get('outcome', '?'):34s} {f.get('sla_obligation', '-'):8s} "
                  f"{f.get('sla_remedy', '-'):22s} "
                  + "; ".join((e.get("differs_from_record") or []) + (e.get("corrected") or [])))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["prepare", "collect", "apply", "show"])
    ap.add_argument("--store")
    ap.add_argument("--run")
    ap.add_argument("--reader", choices=["a", "b", "c"])
    a = ap.parse_args()
    if a.cmd == "prepare":
        prepare(a.store, a.run, a.reader)
    elif a.cmd == "collect":
        collect(a.run, a.reader)
    elif a.cmd == "apply":
        apply()
    else:
        show()


if __name__ == "__main__":
    main()
