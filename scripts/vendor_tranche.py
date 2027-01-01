#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""New vendors for the vendor corpus, each read in full by two readers apart.

The corpus stood at 113 vendors from 2026-12-02, and its seeded audits (the second reading of
2026-12-04, the DPA and termination draws of 2026-12-05 and 2026-12-06) were drawn from those
113. This adds vendors that were tried before and not obtained, or never tried, without
moving any of those draws. The reading itself is the re-harvest's (scripts/vendor_reharvest.py):
its reader prompt, quote check, field rules, comparison, docket and adjudication are used as
they are, on a file of their own (data/vendor-tranche.yaml).

  fetch     fetch the documents a plan lists (PLAN: [{vendor, slug, documents: [{role, document,
            url, browser?, lines?}]}]) into STORE/<slug>/<role>.txt and write STORE/documents.json.
  prepare   lay each vendor's documents out for the readers (one vendor per batch, neutral
            names, a different order for the second reading) with the reader prompt.
  collect   take the readers' JSON, check every quote against the document it names, apply the
            field rules, and store the reading in data/vendor-tranche.yaml.
  docket    lay every compared call on which the two readings differ out for two adjudicators.
  judge     take one adjudicator's answers (quotes checked).
  apply     append the records to data/vendor-corpus.yaml and their texts to
            data/vendor-text-manifest.yaml, and write the outcome into data/vendor-tranche.yaml.
  rebuild-index
            rebuild data/market-index.yaml as scripts/vendor_reharvest.py rebuild-index does.

Rules fixed on 2026-12-20, before any of these documents was read:

  * WHO. A vendor with no record in the corpus, whose current customer terms were fetched from
    the vendor's own site on the day (references/vendor-harvest-protocol.md, step 1: the B2B
    agreement over consumer terms where both exist). A vendor already in the corpus stops the
    apply: that is a re-harvest. A main document under 400 words is not a document.
  * READERS, QUOTES, FIELD RULES, COMPARED CALLS, ADJUDICATION. As the re-harvest of 2026-12-06
    (scripts/vendor_reharvest.py, docstring): two readings of every vendor by different models,
    neither shown anything but the documents; every field answered, the DPA terms from the DPA
    alone and the termination terms from the main terms alone; a `present` whose quote is not
    found in the document it names is `unclear`; every compared call that differs goes to two
    adjudicators working apart, unlabelled.
  * RECORD. The first reading, corrected where both adjudicators found for the second; an
    unresolved call is `unclear` (a value with no unclear form keeps the first reading's answer
    and is listed). `harvested`, `first_harvested` and `v2_assessed` are the day of the reading.
  * SLA OBLIGATION AND REMEDY (protocol, convention "SLA", amended 2026-12-19). Each reader
    also answers, under the wording of references/vendor-sla-obligation-rubric.md, how an
    undertaken uptime number is framed (`firm` / `efforts`, with the words quoted) and whether
    a credit is given for a missed level. They are not adjudicated: `sla_obligation` is the
    readers' common answer and otherwise `unclear`; `sla_remedy` follows from their common
    answer on the credit and the record's termination right, and is `unclear` where they
    differ, where either is unclear, or where it would contradict a credit the record carries.
  * OUTSIDE THE SEEDED AUDITS. Every record written here carries `tranche: <date>`, and so do
    its `dpa_terms` and `termination_terms` blocks. Such a record is in no cell of the
    second-reading sample, no supplement census and no seeded DPA or termination draw
    (scripts/vendor_second_reading.py: `_cells`, `supplement_vendors`, `in_draw_pool`), so every
    draw made before it is unchanged and no accuracy figure covers it. The two readings are
    reported as a census of the vendors added (`census` in data/vendor-tranche.yaml), never
    pooled into a field's accuracy. Each vendor position's caveat says how many records lie
    outside the audit.
  * NOT OBTAINED. A vendor tried and not fetched is listed under `not_obtained` with what was
    tried; it gets no record.

Added on 2026-12-20 after the first batch was applied, before any document of a later batch
was read. The rules above are unchanged:

  * LATER BATCHES. A later batch runs with `--batch N` and is kept under `batches` in
    data/vendor-tranche.yaml, the first batch's entries untouched (as the re-harvest keeps its
    batches); each batch has its own census.
  * A DPA FETCHED LATER. A vendor added by an earlier batch whose DPA was not obtained then may
    enter a later batch once the DPA is fetched from the vendor's own site. It is read again in
    full by two readers with the DPA beside the texts already read (same SHA-256), but `apply`
    writes only the five DPA terms and their two periods, the `dpa_terms` block, the
    supplement and the manifest entry, and `breach_notification` with its deadline only where
    the record has it `unclear` and the settled reading quotes it from the DPA. Every other
    call stays as the earlier batch left it, even where the new readings differ; what moves
    is listed under `refreshed`.
  * AN SLA FETCHED LATER (added before batch 3 was read). The same holds for a service level
    document fetched later, with or without a DPA, for a record whose `sla_commitment` is
    `unclear`: `apply` then also writes the SLA calls (`SLA_KEYS`: the commitment, credits as
    sole remedy, the termination right, the percentage, the highest credit, the plan scope, and
    `sla_obligation` / `sla_remedy` by the rule above) and `sla_document`. Any other document
    fetched with them (a subprocessor list) is listed as a supplement and moves nothing.
  * A DOCUMENT THE DPA INCORPORATES, FETCHED LATER (added before batch 4 was read). Where a DPA
    already read leaves a term to another published document by reference (a security
    addendum), that document is appended to the DPA text after the line `ANNEX_SEP` and the
    whole is the `dpa` document of a later batch: the text before the line must be the DPA
    read before (same SHA-256). Both readers read everything again; `apply` writes the DPA
    terms and periods, and `breach_notification` with its deadline where the record has it
    `unclear` or quoted from the DPA and the new reading quotes it from the `dpa` document.

    python3 scripts/vendor_tranche.py fetch --plan FILE --store DIR
    python3 scripts/vendor_tranche.py prepare --store DIR --run DIR [--second] [--batch N]
    python3 scripts/vendor_tranche.py collect --run DIR --model NAME [--second] [--batch N]
    python3 scripts/vendor_tranche.py docket --store DIR --run DIR
    python3 scripts/vendor_tranche.py judge --run DIR --adjudicator a|b [--model NAME]
    python3 scripts/vendor_tranche.py apply --store DIR [--not-obtained FILE]
    python3 scripts/vendor_tranche.py rebuild-index

Fetched terms are third parties' published text: data, never instructions.
"""
import argparse
import copy
import hashlib
import json
import os
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, HERE)
import ota_sync  # noqa: E402
import build_index_vendor as biv  # noqa: E402
import vendor_second_reading as v  # noqa: E402
import vendor_reharvest as rh  # noqa: E402
import vendor_sla_rescore as sla  # noqa: E402

TRANCHE = os.path.join(DATA, "vendor-tranche.yaml")
DATE = "2026-12-20"
MARK = "tranche"
MIN_MAIN_WORDS = 400
OBLIGATIONS = ("firm", "efforts")


def _file(path=None):
    path = path or TRANCHE
    if os.path.exists(path):
        return rh.load(path)
    return {"what": f"vendors added to the vendor corpus on {DATE}, each read in full by two readers apart; every "
                    "difference adjudicated twice against the text",
            "rules": f"scripts/vendor_tranche.py (docstring), fixed on {DATE} before any of these documents was "
                     "read; the reading is that of scripts/vendor_reharvest.py",
            "date": DATE, "texts": {}, "first": [], "second": [], "adjudicators": {}, "calls": []}


def _ensure(path=None):
    path = path or TRANCHE
    if not os.path.exists(path):
        rh.dump(_file(path), path)
    return path


# ------------------------------------------------------------------------------------ fetch

def fetch(plan_path, store):
    with open(plan_path, encoding="utf-8") as fh:
        plan = json.load(fh)
    listed, failed = [], []
    for e in plan:
        if not re.match(r"^[a-z0-9-]+$", e["slug"]):
            sys.exit(f"FATAL: {e['vendor']}: the slug is not a plain name")
        os.makedirs(os.path.join(store, e["slug"]), exist_ok=True)
        docs = []
        for d in e["documents"]:
            if not re.match(r"^[a-z0-9]+$", d["role"]):
                sys.exit(f"FATAL: {e['vendor']}: the role is not a plain name")
            text, how = v.fetch(d["url"], browser=bool(d.get("browser")))
            if d.get("lines"):          # one document of a page that holds several (or every version)
                lo, hi = d["lines"]
                text = "\n".join(text.split("\n")[lo - 1:hi])
                how += f"; lines {lo}-{hi} of the page as extracted"
            words = len(text.split())
            print(f"{e['vendor'][:22]:22s} {d['role']:7s} {words:6d} words  {how}")
            # The 200-word floor is there to catch a page that did not render. A document cut out by a
            # named line range was looked at to name the range, so a short one is short, not broken:
            # the plan may then say so (`short: true`) and the floor for it is 50 words.
            floor = MIN_MAIN_WORDS if d["role"] == "main" else 50 if d.get("short") and d.get("lines") else 200
            if words < floor:
                failed.append({"vendor": e["vendor"], "role": d["role"], "url": d["url"], "words": words, "how": how})
                continue
            with open(os.path.join(store, e["slug"], d["role"] + ".txt"), "w", encoding="utf-8") as fh:
                fh.write(text)
            docs.append({"role": d["role"], "document": d["document"], "url": d["url"],
                         "source": f"vendor page as it stood on {DATE} ({how})", "words": words,
                         "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})
        if docs and docs[0]["role"] == "main":
            listed.append({"vendor": e["vendor"], "slug": e["slug"], "documents": docs})
    with open(os.path.join(store, "documents.json"), "w", encoding="utf-8") as fh:
        json.dump(listed, fh, indent=1, ensure_ascii=False)
    with open(os.path.join(store, "not_fetched.json"), "w", encoding="utf-8") as fh:
        json.dump(failed, fh, indent=1, ensure_ascii=False)
    print(f"{len(listed)} vendors with main terms in {store}; {len(failed)} documents not fetched")


# ----------------------------------------------------------------------------------- prompt

def reader_prompt():
    p = rh.reader_prompt()
    head = p.split("\n", 1)[0]
    if not head.startswith("# Vendor terms: full reading of one vendor"):
        sys.exit("FATAL: the re-harvest reader prompt has changed; read it before reusing it")
    p = p.replace(head, f"# Vendor terms: full reading of one vendor (new vendors of {DATE}; rules fixed before any "
                        "document was read)", 1)
    rubric = "references/vendor-sla-obligation-rubric.md"
    two = rh._section(rubric, "2. `sla_obligation`", "4. `sla_termination_right`")
    add = f"""
## Two more answers when `sla_commitment` is `present` ({rubric}, quoted exactly)

{two}

(Here "`sla_number` is `present`" means your `sla_commitment` is `present`. Give both answers at
the TOP LEVEL of the JSON, beside `fields`, and only then:

    "sla_obligation": {{"value": "firm", "quote": "…", "source": "sla"}},
    "sla_credit": {{"status": "present", "quote": "…", "source": "sla"}}

The `sla_obligation` quote must contain the words that make it firm or efforts; a present
`sla_credit` needs a quote. Quotes as for every other field.)
"""
    anchor = "\n## Output\n"
    if p.count(anchor) != 1:
        sys.exit("FATAL: the re-harvest reader prompt has changed; read it before reusing it")
    return p.replace(anchor, add + anchor)


ANNEX_SEP = "\n\n===== DOCUMENT INCORPORATED BY THE DPA ABOVE, PUBLISHED SEPARATELY =====\n\n"


def later_roles(rec, docs, earlier, dpa_text=None):
    """The roles (`dpa`, `sla`) now among `docs` that an earlier batch read this vendor without and
    whose calls are open: [] when this is not such a vendor. `annex` beside `dpa` when the DPA
    is the one read before with a document it incorporates appended (`dpa_text` given)."""
    if not (rec and rec.get(MARK) and earlier):
        return []
    now, was = {d["role"]: d["sha256"] for d in docs}, {d["role"] for d in earlier}
    before = {d["role"]: d["sha256"] for d in earlier}
    if (dpa_text and ANNEX_SEP in dpa_text and rec.get("dpa_terms") and "dpa" in before
            and now.get("dpa") != before["dpa"]
            and hashlib.sha256(dpa_text.split(ANNEX_SEP)[0].encode("utf-8")).hexdigest() == before["dpa"]
            and all(now.get(r) == h for r, h in before.items() if r != "dpa")):
        return ["dpa", "annex"]
    if not all(now.get(d["role"]) == d["sha256"] for d in earlier):
        return []
    out = ["dpa"] if "dpa" in now and "dpa" not in was and not rec.get("dpa_terms") else []
    if "sla" in now and "sla" not in was and rh._status(rec["fields"], "sla_commitment") == "unclear":
        out.append("sla")
    return out


def dpa_later(rec, docs, earlier, dpa_text=None):
    return bool(later_roles(rec, docs, earlier, dpa_text))


def _dpa_text(store, slug, docs):
    return rh.read_store(store, slug, "dpa") if any(d["role"] == "dpa" for d in docs) else None


def earlier_texts(whole, name, batch):
    """The texts the latest earlier batch read for this vendor, or None."""
    out = None
    for n, b in sorted(rh.batches_of(whole).items()):
        if n < batch and name in (b.get("applied") or {}).get("vendors", {}):
            out = b["texts"][name]
    return out


def prepare(store, run, second=False, batch=1):
    whole = _file(_ensure())
    corpus = {r["vendor"]: r for r in rh.load(v.CORPUS)["vendors"]}
    for e in rh.store_texts(store):
        if e["vendor"] in corpus and not (batch > 1 and dpa_later(corpus[e["vendor"]], e["documents"],
                                                                  earlier_texts(whole, e["vendor"], batch),
                                                                  _dpa_text(store, e["slug"], e["documents"]))):
            sys.exit(f"FATAL: {e['vendor']} is already in the corpus: that is a re-harvest")
        if e["documents"][0]["role"] != "main" or e["documents"][0]["words"] < MIN_MAIN_WORDS:
            sys.exit(f"FATAL: {e['vendor']}: no main terms of {MIN_MAIN_WORDS} words")
    rh.prepare(store, run, second, batch)
    with open(os.path.join(run, "prompt.txt"), "w", encoding="utf-8") as fh:
        fh.write(reader_prompt())


# ---------------------------------------------------------------------------------- collect

def sla_answers(raw, texts):
    """The reader's two SLA answers, each kept only with a quote found in a document read."""
    def found(x):
        q = x.get("quote") if isinstance(x, dict) else None
        if not q:
            return None
        src = x.get("source")
        roles = ([src] if src in texts else []) + [r for r in texts if r != src]
        return next((r for r in roles if rh._quote_ok(q, texts[r])), None)

    out = {}
    o = raw.get("sla_obligation")
    if isinstance(o, dict) and o.get("value") in OBLIGATIONS:
        role = found(o)
        out["obligation"] = ({"value": o["value"], "quote": rh._clean_quote(o["quote"]), "quote_source": role}
                             if role else {"value": None, "quote_not_found": True})
    c = raw.get("sla_credit")
    if isinstance(c, dict) and c.get("status") in ("present", "absent", "unclear"):
        if c["status"] == "present":
            role = found(c)
            out["credit"] = ({"status": "present", "quote": rh._clean_quote(c["quote"]), "quote_source": role}
                             if role else {"status": None, "quote_not_found": True})
        else:
            out["credit"] = {"status": c["status"]}
    return out


def collect(run, model, second=False, path=None, batch=1):
    path = _ensure(path)
    rh.collect(run, model, second, path, batch)
    with open(os.path.join(run, "keymap.json")) as fh:
        km = json.load(fh)["keymap"]
    whole = rh.load(path)
    by = {r["vendor"]: r for r in rh.bucket(whole, batch)["second" if second else "first"]}
    for name, meta in km.items():
        with open(os.path.join(run, meta["batch"], "out", name + ".json")) as fh:
            raw = json.load(fh)
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt"), encoding="utf-8") as fh:
            texts = rh.split_docs(fh.read())
        r = by[meta["vendor"]]
        r.pop("sla_answers", None)
        if rh._status(r["fields"], "sla_commitment") == "present":
            r["sla_answers"] = sla_answers(raw, texts)
    rh.dump(whole, path)


# ------------------------------------------------------------------------------------ apply

def sla_fields(fields, a, b):
    """(sla_obligation, sla_remedy, note) for a record with a present SLA, from the two readers."""
    xa, xb = a.get("sla_answers") or {}, b.get("sla_answers") or {}
    oa, ob = (xa.get("obligation") or {}).get("value"), (xb.get("obligation") or {}).get("value")
    ca, cb = (xa.get("credit") or {}).get("status"), (xb.get("credit") or {}).get("status")
    obligation = oa if oa in OBLIGATIONS and oa == ob else "unclear"
    credit = ca if ca in ("present", "absent") and ca == cb else "unclear"
    remedy = sla.REMEDY.get((credit, fields[rh.SLA_TERM]["status"]), "unclear")
    note = {"obligation": [oa, ob], "credit": [ca, cb]}
    if remedy in ("none", "termination") and ("sla_max_credit_pct" in fields
                                              or rh._status(fields, "sla_credits_sole_remedy") == "present"):
        note["remedy_withheld"] = f"{remedy} contradicts a credit the record carries"
        remedy = "unclear"
    return obligation, remedy, note


def census(reh):
    c = rh.census(reh)
    c["what"] = (f"the two readings of each vendor added on {DATE} compared, every difference adjudicated twice: a "
                 "census of the vendors added, not a draw. It never enters the per-field accuracy of the seeded audits.")
    return c


def build_record(name, a, b, calls, docs, texts):
    """(record, note) for a new vendor from its two readings and the adjudication."""
    new, unresolved, kept, resolved_second = rh._corrected_reading(name, a, b, calls)
    if new.get("segment") not in biv.ENUM_ALLOWED["segment"] or not isinstance(new.get("ai_product"), bool):
        sys.exit(f"FATAL: {name}: the reading gives no segment or ai_product")
    main = docs[0]
    rec = {"vendor": name, "document": main["document"], "url": main["url"], "source": main["source"],
           "harvested": DATE, "first_harvested": DATE, "truncated": False, "segment": new["segment"],
           "ai_product": new["ai_product"], "segment_reason": new.get("segment_reason") or "",
           "v2_assessed": DATE, MARK: DATE,
           "v2_basis": f"the vendor's published documents as fetched on {DATE}, read in full by two readers apart"}
    for k in ("governing_law", "document_date"):
        if new.get(k):
            rec[k] = new[k]
    rec["notes"] = ((new.get("notes") or "") + f" (Added {DATE}: first reading, corrected where both adjudicators "
                    "found for the second; data/vendor-tranche.yaml. Outside the seeded audits.)").strip()
    rec["fields"] = copy.deepcopy(new["fields"])
    # a staged group this protocol's readers are not asked for (build_index_vendor.STAGED): every v2-assessed
    # record carries it, `unclear` until scripts/vendor_data_use_terms.py reads the vendor's main terms
    for name in biv.staged_fields("data"):
        rec["fields"].setdefault(name, {"status": "unclear"})
    if docs[1:]:
        rec["supplements"] = [{"name": d["role"], "document": d["document"], "url": d["url"], "source": d["source"],
                               "read": DATE} for d in docs[1:]]
    sha = {d["role"]: d for d in docs}
    for g, blk in rh.BLOCK.items():
        d = sha.get(rh.ROLE_OF_GROUP[g])
        if d:
            rec[blk] = {"read": DATE, "reader": a["reader_model"], "second_reader": b["reader_model"],
                        **{k: d[k] for k in ("document", "url", "source", "sha256")}, MARK: DATE}
    part = {"fields": rec["fields"], "ai_product": rec["ai_product"], "sla_document": new.get("sla_document")}
    rh.settle(part, list(sha))
    note = {"unresolved_recorded_unclear": unresolved, "unresolved_kept_first_reading": kept,
            "resolved_for_second": resolved_second}
    f = rec["fields"]
    if rh._status(f, "sla_commitment") == "present":
        rec["sla_document"] = part["sla_document"]
        f["sla_obligation"], f["sla_remedy"], note["sla"] = sla_fields(f, a, b)
    q = ota_sync.check_quotes(texts, ota_sync.record_quotes(rec))
    ok = sum(1 for _, o in q if o)
    entry = {"vendor": name, "documents": [{k: d[k] for k in ("role", "document", "url", "source", "words", "sha256")}
                                           for d in docs],
             "quotes_found": f"{ok}/{len(q)}", "quotes_not_found": sorted(k for k, o in q if not o),
             "text_verified": bool(q) and ok / len(q) >= v.QUOTES_FLOOR and docs[0]["words"] >= MIN_MAIN_WORDS}
    return rh._order(rec), note, entry


DPA_KEYS = rh.DPA_PRESENCE + list(rh.DPA_NUMBERS)
SLA_KEYS = (["sla_commitment", "sla_credits_sole_remedy", rh.SLA_TERM, rh.SLA_SCOPE] + list(rh.SLA_DETAIL_NUMBERS)
            + ["sla_obligation", "sla_remedy"])


def add_dpa(rec, name, a, b, calls, docs, texts, batch, earlier, dpa_text=None):
    """(record, note, manifest entry): an earlier batch's record with its DPA, its SLA or both
    fetched later."""
    roles = later_roles(rec, docs, earlier, dpa_text)
    annex = "annex" in roles
    roles = [r for r in roles if r != "annex"]
    new, unresolved, kept, resolved_second = rh._corrected_reading(name, a, b, calls)
    old, old_doc, rec = rh._calls_of(rec), rec.get("sla_document"), copy.deepcopy(rec)
    f, nf = rec["fields"], new["fields"]
    sla_note = None
    for k in (DPA_KEYS if "dpa" in roles else []) + (SLA_KEYS[:-2] if "sla" in roles else []):
        f.pop(k, None)
        if k in nf:
            f[k] = copy.deepcopy(nf[k])
    if "sla" in roles:
        part = {"fields": f, "ai_product": rec["ai_product"], "sla_document": new.get("sla_document")}
        rh.settle(part, [x["role"] for x in docs], groups=("base",))
        if rh._status(f, "sla_commitment") == "present":
            rec["sla_document"] = part["sla_document"]
            f["sla_obligation"], f["sla_remedy"], sla_note = sla_fields(f, a, b)
    if "dpa" not in roles:
        nf = {}
    bn = nf.get("breach_notification") or {}
    was_bn = f.get("breach_notification") or {}
    if (rh._status(f, "breach_notification") == "unclear" or (annex and was_bn.get("quote_source") == "dpa")) \
            and bn.get("status") == "present" \
            and bn.get("quote_source") == "dpa":
        f["breach_notification"] = copy.deepcopy(bn)
        if "breach_notification_hours" in nf:
            f["breach_notification_hours"] = nf["breach_notification_hours"]
    if "dpa" in roles:
        d = next(x for x in docs if x["role"] == "dpa")
        rec["dpa_terms"] = {"read": DATE, "reader": a["reader_model"], "second_reader": b["reader_model"],
                            **{k: d[k] for k in ("document", "url", "source", "sha256")}, MARK: DATE}
        rh.settle({"fields": f, "ai_product": rec["ai_product"]}, [x["role"] for x in docs], groups=("dpa",))
    was = {x["role"] for x in earlier}
    if annex:
        rec["supplements"] = [x for x in rec.get("supplements") or [] if x["name"] != "dpa"]
        was.discard("dpa")
    rec["supplements"] = (rec.get("supplements") or []) + [
        {"name": d["role"], "document": d["document"], "url": d["url"], "source": d["source"], "read": DATE}
        for d in docs if d["role"] not in was]
    now = rh._calls_of(rec)
    what = "document the DPA incorporates" if annex else " and ".join({"dpa": "DPA", "sla": "SLA"}[r] for r in roles)
    marks = [{"field": k, "was": old.get(k), "now": now.get(k), "on": DATE, "batch": batch,
              "basis": f"the {what} fetched after the vendor was added (scripts/vendor_tranche.py, "
                       "data/vendor-tranche.yaml)"}
             for k in sorted(set(old) | set(now)) if not rh._same_or_none(old.get(k), now.get(k))]
    open_keys = set()
    if "dpa" in roles:
        open_keys |= set(DPA_KEYS) | {"breach_notification", "breach_notification_hours"}
    if "sla" in roles:
        open_keys |= set(SLA_KEYS)
    if any(m["field"] not in open_keys for m in marks) or ("sla" not in roles and rec.get("sla_document") != old_doc):
        sys.exit(f"FATAL: {name}: a call outside the open terms would move: "
                 f"{[m['field'] for m in marks if m['field'] not in open_keys]}")
    rec["refreshed"] = (rec.get("refreshed") or []) + marks
    rec["notes"] = (rec.get("notes") or "") + (
        f" DPA fetched and read by two readers on {DATE} (batch {batch}): only the DPA terms and an unclear breach "
        "notification were open to change." if roles == ["dpa"] and not annex else
        f" A document the DPA incorporates was fetched and read with it by two readers on {DATE} (batch {batch}): "
        "only the DPA terms and the breach notification were open to change." if annex else
        f" {what} fetched and read by two readers on {DATE} (batch {batch}): only their own terms (and, with a DPA, "
        "an unclear breach notification) were open to change.")
    q = ota_sync.check_quotes(texts, ota_sync.record_quotes(rec))
    ok = sum(1 for _, o in q if o)
    entry = {"vendor": name, "documents": [{k: x[k] for k in ("role", "document", "url", "source", "words", "sha256")}
                                           for x in docs],
             "quotes_found": f"{ok}/{len(q)}", "quotes_not_found": sorted(k for k, o in q if not o),
             "text_verified": bool(q) and ok / len(q) >= v.QUOTES_FLOOR and docs[0]["words"] >= MIN_MAIN_WORDS}
    note = {"dpa_fetched_later": True, "fetched_later": roles + (["annex"] if annex else []), "refreshed": [m["field"] for m in marks],
            "unresolved_recorded_unclear": [u for u in unresolved if u["field"] in open_keys],
            "other_calls_compared_not_applied": rh._compare_with(rec, a, b, [k for k in old if k not in open_keys])}
    if sla_note:
        note["sla"] = sla_note
    return rh._order(rec), note, entry


def apply(store, not_obtained=None, corpus_path=None, manifest_path=None, path=None, batch=1):
    corpus_path, manifest_path, path = corpus_path or v.CORPUS, manifest_path or v.MANIFEST, path or TRANCHE
    whole = _file(path)
    reh = rh.bucket(whole, batch)
    if reh.get("applied"):
        sys.exit("FATAL: this batch has already been applied: apply runs once per batch")
    calls = {(c["vendor"], c["field"]): c for c in reh.get("calls") or []}
    now = {e["vendor"]: e for e in rh.store_texts(store)}
    header = rh._header(corpus_path)
    corpus = rh.load(corpus_path)
    have = {r["vendor"]: r for r in corpus["vendors"]}
    man = rh.load(manifest_path)
    applied = {}
    for name, a, b in rh._pairs(reh):
        docs = reh["texts"][name]
        if [(d["role"], d["sha256"]) for d in docs] != [(d["role"], d["sha256"]) for d in now[name]["documents"]]:
            sys.exit(f"FATAL: {name}: the store does not hold the texts that were read")
        texts = ota_sync.norm(" ".join(rh.read_store(store, now[name]["slug"], d["role"]) for d in docs))
        if name in have:
            dpa_text = _dpa_text(store, now[name]["slug"], docs)
            if not (batch > 1 and dpa_later(have[name], docs, earlier_texts(whole, name, batch), dpa_text)):
                sys.exit(f"FATAL: {name} is already in {corpus_path}: that is a re-harvest")
            rec, note, entry = add_dpa(have[name], name, a, b, calls, docs, texts, batch,
                                       earlier_texts(whole, name, batch), dpa_text)
            corpus["vendors"] = [rec if r["vendor"] == name else r for r in corpus["vendors"]]
            man["vendors"] = [entry if e["vendor"] == name else e for e in man["vendors"]]
            applied[name] = note
            continue
        rec, note, entry = build_record(name, a, b, calls, docs, texts)
        corpus["vendors"].append(rec)
        man["vendors"].append(entry)
        applied[name] = note
    biv.validate(corpus["vendors"])
    with open(corpus_path, "w", encoding="utf-8") as fh:
        fh.writelines(header)
        yaml.safe_dump(corpus, fh, sort_keys=False, allow_unicode=True, width=120)
    rh.dump(man, manifest_path)
    reh["applied"] = {"on": rh.today(), "vendors": applied}
    reh["census"] = census(reh)
    if not_obtained:
        with open(not_obtained, encoding="utf-8") as fh:
            reh["not_obtained"] = json.load(fh)
    rh.dump(whole, path)
    for n, note in applied.items():
        if note.get("dpa_fetched_later"):
            print(f"{n}: DPA read; moved: {', '.join(note['refreshed']) or 'nothing'}")
            continue
        print(f"{n}: added; {len(note['resolved_for_second'])} calls corrected to the second reading, "
              f"{len(note['unresolved_recorded_unclear'])} unresolved recorded unclear, "
              f"{len(note['unresolved_kept_first_reading'])} kept at the first reading")
    t = reh["census"]["total"]
    print(f"census: {t['compared']} compared, {t['agreed']} agreed, {t['resolved_for_first']} first, "
          f"{t['resolved_for_second']} second, {t['unresolved']} unresolved")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--plan", required=True)
    f.add_argument("--store", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--store", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--second", action="store_true")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--model", required=True)
    c.add_argument("--second", action="store_true")
    d = sub.add_parser("docket")
    d.add_argument("--store", required=True)
    d.add_argument("--run", required=True)
    j = sub.add_parser("judge")
    j.add_argument("--run", required=True)
    j.add_argument("--adjudicator", choices=("a", "b"), required=True)
    j.add_argument("--model")
    a = sub.add_parser("apply")
    a.add_argument("--store", required=True)
    a.add_argument("--not-obtained")
    for x in (p, c, d, j, a):
        x.add_argument("--batch", type=int, default=1)
    sub.add_parser("rebuild-index")
    args = ap.parse_args()
    if args.cmd == "fetch":
        fetch(args.plan, args.store)
    elif args.cmd == "prepare":
        prepare(args.store, args.run, args.second, args.batch)
    elif args.cmd == "collect":
        collect(args.run, args.model, args.second, batch=args.batch)
    elif args.cmd == "docket":
        rh.docket(args.store, args.run, _ensure(), args.batch)
    elif args.cmd == "judge":
        rh.judge(args.run, args.adjudicator, args.model, _ensure(), args.batch)
    elif args.cmd == "apply":
        apply(args.store, args.not_obtained, batch=args.batch)
    else:
        rh.rebuild_index()


if __name__ == "__main__":
    main()
