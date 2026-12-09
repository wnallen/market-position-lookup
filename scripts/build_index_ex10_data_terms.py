#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Data terms of the signed technology agreements: a third reading of the EX-10 technology exhibits.

build_index_ex10_terms.py read the technology relationships for the liability cap, indemnities,
breach notice and service levels. This reading goes back to the same exhibits for four terms
that until 2026-12-05 were known gaps: control over subcontractors and subprocessors, return or
deletion of the customer's data at exit, the customer's right to audit security, and
third-party audit reports (references/ex10-data-terms-rubric.md).

  prepare   one-off: lays out every exhibit of the technology relationships and a second copy
            of a random thirty (for an independent second reader), in batches, neutral names.
  collect   one-off: checks every quote and number against the text read and writes
            data/edgar-ex10-data-terms-readings.yaml.

    EDGAR_USER_AGENT="<name> <contact email>" \\
        python3 scripts/build_index_ex10_data_terms.py prepare --run <dir> [--cache DIR]
    python3 scripts/build_index_ex10_data_terms.py collect --run <dir> --default-model M [--models FILE]

There is no build step here. `build_index_ex10_terms.py build` reads the committed file,
scores it and adds the positions to its corpus (edgar-ex10-tech-terms-2022), so the index
still follows from committed inputs alone.

Rules fixed on 2026-12-05, before any exhibit was read under this rubric (the rules of the
terms lens for a term with no expert label, unchanged):

  * QUOTES. A `true` whose quote is not found verbatim in the text read is not counted either
    way (present: null). A number of days not found in its quote is dropped; the call stands.
  * NO EXPERT LABEL EXISTS for any of these terms. Thirty exhibits, drawn at random (seed
    20261205), are read a second time by a reader of a different model that has not seen the
    first reading. A term is indexed only if the two readings agree on at least 90% of the
    exhibits where both calls count; the agreement, and the fact that it measures consistency
    and not accuracy, print in its caveat. The number of days is indexed with its presence
    term and its agreement is published (no gate below five pairs).
  * The first reading of each exhibit is the one counted; the second is only a check.
  * The unit is the technology relationship of the first lens. A term is present if any
    exhibit of the relationship has it; unclear if none has it and any exhibit sends it
    elsewhere or failed its quote check; otherwise absent.

Added 2026-12-06, before the second reading below began. Return or deletion at exit failed the
gate (26 of 30). The two readers split on two lines of the rubric, so that question alone was
rewritten (references/ex10-data-return-rubric.md) and every exhibit read again under it
(`--reread`), with a fresh draw of thirty second copies (seed 20261206), one model for all
first readings and a different one for all second readings. The same gate applies, once. The
first attempt stays in the file and its agreement stays in the audit; it is not counted.
"""
import argparse
import collections
import datetime
import json
import os
import random
import textwrap

import yaml

import build_index_ex10_edgar as first
import build_index_ex10_terms as terms

DATA = terms.DATA
RUBRIC = "references/ex10-data-terms-rubric.md"
SEED = 20261205
SECOND_READS = 30
READINGS = os.path.join(DATA, "edgar-ex10-data-terms-readings.yaml")
FIELDS = ("subprocessor_control", "data_return_deletion", "security_audit_right", "audit_reports")
REREAD = "data_return_deletion"                 # the one question read again under its own rubric
REREAD_RUBRIC = "references/ex10-data-return-rubric.md"
REREAD_SEED = 20261206


def prepare(run, cache, reread=False):
    import edgar_client
    import harvest_edgar
    units, by_id = terms.tech_exhibits()
    rng = random.Random(REREAD_SEED if reread else SEED)
    items = []
    for u in units:
        for eid in u["exhibits"]:
            text = harvest_edgar.to_text(edgar_client.get(by_id[eid]["url"], cache))
            items.append({"src": "edgar", "key": eid, "words": len(text.split()), "text": text})
    seconds = [dict(it, src="edgar-second") for it in rng.sample(items, SECOND_READS)]
    rng.shuffle(items)
    rng.shuffle(seconds)
    keymap, batch, n = {}, 0, 0
    for group in (items, seconds):      # second copies in batches of their own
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


def reading_of(raw, text, fields=FIELDS):
    """One reader's JSON, checked against the text: quotes verbatim, the number inside its quote."""
    ntext = terms._norm(text)
    out, bad, dropped = {}, [], []
    for f in fields:
        b = raw.get(f) if isinstance(raw.get(f), dict) else {}
        p, q = b.get("present"), b.get("quote")
        if p is True:
            if isinstance(q, str) and len(q) >= 20 and terms._norm(q) in ntext:
                out[f] = {"present": True, "quote": " ".join(q.split())}
            else:
                out[f] = {"present": None}
                bad.append(f)
        elif p == "elsewhere" or p is False:
            out[f] = {"present": p}
        else:
            out[f] = {"present": None}
    d = out["data_return_deletion"]
    days = terms._num((raw.get("data_return_deletion") or {}).get("days")) if d["present"] is True else None
    if days is not None:
        if terms.plain_in(days, d["quote"]) or (days % 30 == 0 and terms.plain_in(days // 30, d["quote"])):
            d["days"] = terms._tidy(days)
        else:
            dropped.append("data_return_deletion.days")
    out["quotes_not_found"], out["dropped"] = bad, dropped
    return out


def collect(run, default_model, models_path, reread=False):
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    model_of = {}                       # batch -> the model that read it (the last one launched on it)
    if models_path:
        with open(models_path) as fh:
            for line in fh:
                if line.split():
                    model_of[line.split()[0]] = line.split(None, 1)[1].strip()
    _units, by_id = terms.tech_exhibits()
    firsts, seconds, missing = [], [], []
    today = datetime.date.today().isoformat()
    for name, meta in sorted(keymap.items()):
        try:
            with open(os.path.join(run, meta["batch"], "out", name + ".json")) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt")) as fh:
            rd = reading_of(raw, fh.read(), (REREAD,) if reread else FIELDS)
        m = by_id[meta["key"]]
        who = {"id": m["id"], "read": today, "reader_model": model_of.get(meta["batch"], default_model)}
        (firsts if meta["src"] == "edgar" else seconds).append(
            {**who, **rd} if reread else
            {**who, "filer": m["filer"], "filed": m["filed"], "url": m["url"],
             "title": m["title"], "words": meta["words"], **rd})
    by_first = {r["id"]: r["reader_model"] for r in firsts}
    same = [s["id"] for s in seconds if by_first.get(s["id"]) == s["reader_model"]]
    counts = lambda rs: json.dumps(dict(collections.Counter(r["reader_model"] for r in rs).most_common()))  # noqa: E731
    if reread:
        if missing:
            raise SystemExit(f"missing outputs: {missing}")
        rd = load()
        rd["reread"] = {
            "field": REREAD, "rubric": REREAD_RUBRIC, "read": today, "seed": REREAD_SEED,
            "why": "the first attempt at this question agreed on fewer than 90% of the exhibits read twice; "
                   "the question was rewritten and every exhibit read again, once; the first attempt above "
                   "is kept and not counted",
            "reader": "one batch of up to three exhibits per reader, neutral file names: " + counts(firsts),
            "second_reader": "had not seen the first reading; a different model"
                             + (f" except {len(same)}: {same}" if same else "") + ": " + counts(seconds),
            "exhibits": len(firsts), "readings": firsts, "second_readings": seconds}
        with open(READINGS, "w") as fh:
            yaml.safe_dump(rd, fh, sort_keys=False, width=110, allow_unicode=True)
        print(f"reread: {len(firsts)} first and {len(seconds)} second readings")
        return
    with open(READINGS, "w") as fh:
        yaml.safe_dump({
            "rubric": RUBRIC, "read": today, "seed": SEED,
            "reader": "general-purpose models, one batch of up to three exhibits per reader, neutral file "
                      "names; each reading names its model: "
                      + json.dumps(dict(collections.Counter(r["reader_model"] for r in firsts).most_common())),
            "second_reader": "had not seen the first reading; a different model from the first reader of the "
                             "same exhibit" + (f" except {len(same)}: {same}" if same else "") + ": "
                             + json.dumps(dict(collections.Counter(r["reader_model"] for r in seconds).most_common())),
            "checks": "every quote was found verbatim in the text read; a 'present' whose quote was not "
                      "found has present: null; a number of days not found in its quote is listed under 'dropped'",
            "exhibits": len(firsts), "readings": firsts,
            "second_readings_note": "the same exhibit read again; a check, never counted",
            "second_readings": seconds}, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(firsts)} first and {len(seconds)} second readings; missing: {missing}")


# ---- used by build_index_ex10_terms.py build -------------------------------------------------

def load():
    if not os.path.exists(READINGS):
        return None
    with open(READINGS) as fh:
        return yaml.safe_load(fh)


def views(r):
    v = {f: r[f]["present"] for f in FIELDS}
    v["data_deletion_days"] = r["data_return_deletion"].get("days") if v["data_return_deletion"] is True else None
    return v


def counted(rd):
    """The readings that count: the first reading, with the reread question laid over it."""
    rr = {r["id"]: r for r in (rd.get("reread") or {}).get("readings", [])}
    return {r["id"]: ({**r, REREAD: rr[r["id"]][REREAD]} if r["id"] in rr else r) for r in rd["readings"]}


def _agreement(firsts, seconds, keys):
    def view(r, key):
        if key == "data_deletion_days":
            return r[REREAD].get("days") if r[REREAD]["present"] is True else None
        return r[key]["present"]
    pairs = [(firsts[s["id"]], s) for s in seconds if s["id"] in firsts]
    out = {}
    for key in keys:
        both = [(view(a, key), view(b, key)) for a, b in pairs]
        both = [(a, b) for a, b in both if a is not None and b is not None]
        row = terms._rate(sum(1 for a, b in both if a == b), len(both))
        if key == "data_deletion_days":
            row["passed"] = None if len(both) < terms.MIN_PAIRS else row["agreement"] >= terms.PASS_AGREEMENT
        else:
            row["passed"] = bool(both) and row["agreement"] >= terms.PASS_AGREEMENT
        out[key] = row
    return len(pairs), out


def second_reader_check(rd):
    n, out = _agreement({r["id"]: r for r in rd["readings"]}, rd["second_readings"],
                        list(FIELDS) + ["data_deletion_days"])
    rr = rd.get("reread")
    if rr:
        keys = [REREAD, "data_deletion_days"]
        m, again = _agreement({r["id"]: r for r in rr["readings"]}, rr["second_readings"], keys)
        for key in keys:
            out[key] = {**again[key], "rubric": rr["rubric"], "exhibits_read_twice": m,
                        "first_attempt_not_counted": out[key]}
    return {"exhibits_read_twice": n, "fields": out}


def attach(recs, rd):
    """Roll the exhibit readings up to each relationship record (the rule in the docstring)."""
    by_id = counted(rd)
    for rec in recs:
        rs = [by_id[e] for e in rec["exhibits"] if e in by_id]
        for f in FIELDS:
            vals = [r[f]["present"] for r in rs]
            hit = next((r for r in rs if r[f]["present"] is True), None)
            rec[f] = {"present": True if hit else (None if not rs or any(v in (None, "elsewhere") for v in vals)
                                                   else False),
                      "doc": hit["id"] if hit else None,
                      **({k: v for k, v in hit[f].items() if k != "present"} if hit else {})}
        if rec["data_return_deletion"]["present"] is True and "days" not in rec["data_return_deletion"]:
            other = next((r for r in rs if r["data_return_deletion"].get("days") is not None), None)
            if other:
                rec["data_return_deletion"]["days"] = other["data_return_deletion"]["days"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("prepare")
    pr.add_argument("--run", required=True)
    pr.add_argument("--cache", default=".edgar-cache")
    pr.add_argument("--reread", action="store_true", help="lay out the exhibits again for " + REREAD_RUBRIC)
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--default-model", required=True, help="model of a batch not named in --models")
    c.add_argument("--models", help="lines of '<batch> <model>' for batches read by another model")
    c.add_argument("--reread", action="store_true", help="collect the reread of " + REREAD)
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.run, args.cache, args.reread)
    else:
        collect(args.run, args.default_model, args.models, args.reread)
