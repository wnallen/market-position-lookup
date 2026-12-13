#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""One page a person can read and answer: everything in the repository that awaits a human check.

Part A is review/spot-check-sheet.csv as it stands (the 60 blind cells of human_review_sheet.py),
each with the text it is to be judged on: for an EX-10 row the CUAD clause of review/cuad-clauses.md,
for an NDA row the ContractNLI agreement in full, with every passage anybody cited marked alike
(the adjudicators' quotes and the experts' spans, undistinguished, so the sheet stays blind; the
EX-10 clauses carry no marks for the same reason).

Part B is new: a seeded sample of single calls from each corpus that only models have read (the
vendor terms and the EDGAR readings), each with the reader's quote in the paragraph of the filed
text it stands in, or, for a call of `absent`, the paragraphs a keyword search turns up and the
address of the document. It is not blind (there is one answer, the reader's) and it changes nothing
in the index: it yields a count of calls a person rejected, per corpus, where there is none today.

    EDGAR_USER_AGENT="<name> <email>" python3 scripts/human_review_packet.py make \
        --cnli-dir <dir with train.json> [--cache .edgar-cache] [--per-corpus 10] [--out review]

writes review/review-packet.html and review/model-read-check-sheet.csv. The page keeps answers in the
browser and exports two files: the filled spot-check-sheet.csv (score it with
`human_review_sheet.py score`) and the filled model-read-check-sheet.csv.
"""
import argparse
import csv
import html
import json
import os
import random
import re
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import adjudicate_readers as ar  # noqa: E402
import edgar_client  # noqa: E402
import harvest_edgar  # noqa: E402
import vendor_second_reading as vsr  # noqa: E402

SEED = 20261213
REFS = os.path.join(HERE, "..", "references")
E = html.escape


# ------------------------------------------------------------------------- finding a quote

def _norm_map(text):
    """(letters and digits of `text`, lower-cased; the index in `text` of each)."""
    chars, idx = [], []
    for i, ch in enumerate(text):
        if ch.isalnum():
            chars.append(ch.lower())
            idx.append(i)
    return "".join(chars), idx


def locate(quote, text, nm=None):
    """[(start, end)] in `text` of each literal segment of `quote` (elisions split it)."""
    ntext, idx = nm or _norm_map(text)
    out = []
    for seg in re.split(r"\.\.\.|…|\[\.\.\.\]", quote):
        n = "".join(ch.lower() for ch in seg if ch.isalnum())
        if len(n) < 12:
            continue
        at = ntext.find(n)
        if at >= 0:
            out.append((idx[at], idx[at + len(n) - 1] + 1))
    return out


def window(text, spans, before=700, after=900):
    """The lines around the located spans, as (excerpt, spans within it)."""
    lo, hi = min(s for s, _ in spans), max(e for _, e in spans)
    a = text.rfind("\n", 0, lo) + 1
    while lo - a < 250 and a > 0:                      # a short line: take the one before too
        a = text.rfind("\n", 0, a - 1) + 1
    head = tail = ""
    if a < lo - before:                                # a long line: start at a word, and say so
        a = text.find(" ", lo - before, lo) + 1 or lo
        head = "… "
    b = text.find("\n", hi)
    b = len(text) if b < 0 else b
    if b > hi + after:
        b = max(text.rfind(" ", hi, hi + after), hi)
        tail = " …"
    off = len(head) - a
    return head + text[a:b] + tail, [(s + off, e + off) for s, e in spans if s >= a and e <= b]


def marked(text, spans):
    """HTML of `text` with the spans marked; overlapping spans are merged."""
    out, at = [], 0
    for s, e in sorted(spans):
        if e <= at:
            continue
        s = max(s, at)
        out.append(E(text[at:s]) + "<mark>" + E(text[s:e]) + "</mark>")
        at = e
    out.append(E(text[at:]))
    return "".join(out).replace("\n", "<br>")


def hits(text, words, limit=3, size=600):
    """Up to `limit` lines of `text` that hold one of `words`, each cut to `size`."""
    if not words:
        return []
    rx = re.compile("|".join(words), re.I)
    out = []
    for ln in text.split("\n"):
        m = rx.search(ln)
        if m and len(ln) > 40:
            a = max(0, m.start() - size // 3)
            cut = ln[a:a + size]
            out.append((("… " if a else "") + cut + (" …" if a + size < len(ln) else ""),
                        [(x.start() + (2 if a else 0), x.end() + (2 if a else 0)) for x in rx.finditer(cut)]))
            if len(out) == limit:
                break
    return out


# ------------------------------------------------------------------------------- part A

def cuad_clauses(path):
    """{row: clause} from review/cuad-clauses.md."""
    with open(path, encoding="utf-8") as fh:
        body = fh.read()
    out = {}
    for m in re.finditer(r"### Row (\d+)\n(?:[^>\n].*\n|\n)*((?:> .*\n?)+)", body):
        out[m.group(1)] = "\n".join(ln[2:] for ln in m.group(2).strip().split("\n"))
    return out


def cnli_documents(cnli_dir):
    docs = {}
    for part in ("train.json", "dev.json", "test.json"):
        with open(os.path.join(cnli_dir, part), encoding="utf-8") as fh:
            for d in json.load(fh)["documents"]:
                docs[str(d["id"])] = d
    return docs


def part_a(out, cnli_dir):
    with open(os.path.join(out, "spot-check-sheet.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    clauses = cuad_clauses(os.path.join(out, "cuad-clauses.md"))
    docs = cnli_documents(cnli_dir)
    items = []
    for r in rows:
        quotes = [q for q in r["passage_cited_for_one_answer"].split(" || ") if q]
        it = {"row": r["row"], "lens": r["lens"], "field": r["field"], "doc": r["document"],
              "question": r["definition"], "x": r["answer_X"], "y": r["answer_Y"], "full": None}
        if r["lens"] == "ex10":
            # No marks here: the sheet's quote is always the reader's side, so marking it would unblind the row.
            it["source"] = "CUAD v1 contract"
            it["passages"] = [marked(clauses[r["row"]], [])]
        else:
            d = docs[r["document"]]
            text = d["text"]
            spans = [s for q in quotes for s in locate(q, text)]
            ann = d["annotation_sets"][0]["annotations"][r["field"]]
            spans += [tuple(d["spans"][i]) for i in ann["spans"]]
            it["source"] = f"ContractNLI document {r['document']} ({d['file_name']})"
            it["doc"] = d["file_name"]
            groups = []                                    # cited passages close together share a window
            for s in sorted(set(spans)):
                if groups and s[0] - groups[-1][-1][1] < 900:
                    groups[-1].append(s)
                else:
                    groups.append([s])
            it["passages"] = [marked(*window(text, g, 500, 500)) for g in groups]
            it["full"] = marked(text, spans)
            it["words"] = len(text.split())
        items.append(it)
    return rows, items


# ------------------------------------------------------------------------------- part B

def _clean(text):
    text = re.sub(r"^`true` if ", "", " ".join(text.split())).replace("`", "")
    return text[:1].upper() + text[1:]


def _table_defs(name, col=1):
    """{key: the text in column `col`} of the rubric's tables."""
    out = {}
    with open(os.path.join(REFS, name), encoding="utf-8") as fh:
        for ln in fh:
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            key = cells[0].strip("`")
            if ln.startswith("|") and len(cells) > col and re.fullmatch(r"[a-z0-9_-]+", key) \
                    and key not in ("field", "key", "category"):
                out.setdefault(key, _clean(cells[col]))
    return out


def _bullet_defs(*names):
    """{key: text} for rubrics written as `## n. \\`key\\`` sections or `- \\`key\\`: ...` bullets."""
    out = {}
    for name in names:
        with open(os.path.join(REFS, name), encoding="utf-8") as fh:
            body = fh.read()
        for rx in (r"^(?:- )?`([a-z_]+)(?:\.present)?`:\s(.+?)(?=\n- |\n\n|\Z)",
                   r"^## (?:\d+\. )?`([a-z_]+)`\n+(.+?)(?=\n\n|\Z)"):
            for m in re.finditer(rx, body, re.M | re.S):
                out.setdefault(m.group(1), _clean(m.group(2)))
    return out


def _vendor_defs():
    d = {}
    for name in ("vendor-termination-rubric.md", "vendor-dpa-terms-rubric.md", "vendor-harvest-protocol.md"):
        d.update(_table_defs(name, 2))
    return d


# What a person would search an agreement for before accepting that a term is absent.
SEARCH = {
    "cap": ["aggregate liability", "shall not exceed", "will not exceed", "limitation of liability", "maximum liability"],
    "liability": ["aggregate liability", "shall not exceed", "will not exceed", "limitation of liability"],
    "indemn": ["indemnif", "hold harmless", "defend"],
    "audit": ["audit", "inspect", "SOC 2", "ISO 27001"],
    "assign": ["assign"],
    "change_of_control": ["change of control", "change in control", "merger", "assign"],
    "convenience": ["for convenience", "without cause", "for any reason", "at any time"],
    "tfc": ["for convenience", "without cause", "for any reason", "at any time"],
    "renew": ["renew"],
    "insurance": ["insurance", "insured"],
    "exclusiv": ["exclusiv", "sole provider", "solely"],
    "compet": ["compet"],
    "solicit": ["solicit", "hire"],
    "favored": ["most favo", "no less favo", "best price"],
    "liquidated": ["liquidated damages", "penalty"],
    "minimum": ["minimum", "commit"],
    "ip_ownership": ["work made for hire", "work for hire", "hereby assigns", "all right, title"],
    "post_termination": ["upon termination", "upon expiration", "transition", "wind-down", "survive"],
    "warranty": ["warrant"],
    "escrow": ["escrow", "holdback", "hold back"],
    "price": ["price", "fee increase", "increase the fee", "CPI"],
    "sla": ["service level", "uptime", "availability", "service credit"],
    "breach_notification": ["security incident", "data breach", "security breach", "unauthori[sz]ed access", "notify"],
    "subprocessor": ["subprocessor", "sub-processor", "subcontract"],
    "data_return": ["return", "delet", "destroy"],
    "data_deletion": ["delet", "destroy", "return"],
    "insolvency": ["insolven", "bankrupt", "receiver"],
    "termination_for_breach": ["material breach", "cure", "remedy"],
    "termination_for_cause": ["material breach", "cure", "remedy"],
    "cure": ["cure", "remedy", "material breach"],
    "limitation_period": ["no action", "one \\(1\\) year", "two \\(2\\) years", "years after", "brought within"],
    "dispute": ["escalat", "senior", "executive", "mediat", "good faith negotiat"],
    "key_personnel": ["key personnel", "key employee", "key individual", "replace"],
    "residual": ["residual", "unaided", "memory", "retained"],
    "earn_out": ["earn-out", "earnout", "contingent", "milestone"],
    "holdback": ["escrow", "holdback", "hold back"],
    "rw_insurance": ["R&W", "representations and warranties insurance", "RWI", "insurance policy"],
    "working_capital": ["working capital"],
    "basket": ["deductible", "threshold", "basket", "unless and until", "exceed"],
    "survival": ["surviv"],
    "arbitration": ["arbitrat"],
    "class_action": ["class action", "class or", "representative"],
    "amendment": ["modify", "amend", "update these", "change these", "revis"],
    "publicity": ["logo", "publicity", "customer list", "name and"],
    "training": ["train", "improve"],
    "output": ["output", "generated"],
    "supercap": ["shall not exceed", "will not exceed", "times", "greater of"],
    "suspension": ["suspend"],
    "deprecat": ["deprecat", "discontinu", "retire", "end of life"],
    "beta": ["beta", "preview", "experimental", "pre-release"],
    "refund": ["refund", "prepaid", "pro rata", "pro-rata"],
    "disclaimer": ["as is", "as-is", "disclaim"],
    "dpa": ["data processing", "DPA"],
    "nda-1": ["marked", "identified", "designated", "labell?ed"],
    "nda-2": ["oral", "verbal", "technical", "business"],
    "nda-3": ["oral", "verbal", "writing"],
    "nda-4": ["purpose", "use"],
    "nda-5": ["employee", "representative", "need to know"],
    "nda-7": ["third part", "representative", "advisor", "consultant", "agent"],
    "nda-8": ["notify", "notice", "unauthori[sz]ed"],
    "nda-10": ["existence", "fact that", "discussions"],
    "nda-11": ["reverse engineer", "decompil", "disassembl"],
    "nda-12": ["independently develop"],
    "nda-13": ["third party", "third-party", "lawfully", "rightfully"],
    "nda-15": ["license", "right, title", "ownership"],
    "nda-16": ["return", "destroy"],
    "nda-17": ["copies", "copy", "reproduce"],
    "nda-18": ["solicit", "hire", "employ"],
    "nda-19": ["surviv", "termination", "years from", "years after"],
    "nda-20": ["retain", "archiv", "backup", "legal counsel"],
}


def search_words(field):
    if field in SEARCH:
        return SEARCH[field]
    return next((w for k, w in SEARCH.items() if k in field), [])


def _details(d):
    """The values a reading carries beside presence and its quote, as 'key: value' text."""
    skip = ("present", "quote", "status", "quote_source", "quote_context", "label")
    return "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in d.items()
                     if k not in skip and v not in (None, [], "") and not isinstance(v, dict))


def _load(name):
    return ar.load(os.path.join(ar.DATA, name))


def calls():
    """{corpus key: (title, note, [call])}; a call is one answer of one reader on one document."""
    out = {}
    vdefs = _vendor_defs()
    man = {v["vendor"]: v for v in _load("vendor-text-manifest.yaml")["vendors"]}
    cs = []
    for v in _load("vendor-corpus.yaml")["vendors"]:
        roles = {d["role"]: d for d in man.get(v["vendor"], {}).get("documents", [])}
        for k, f in v["fields"].items():
            if not isinstance(f, dict) or f.get("status") not in ("present", "absent"):
                continue
            role = roles.get(f.get("quote_source") or "main") or {}
            det = "; ".join(f"{x.replace('_', ' ')}: {v['fields'][x]}" for x in v["fields"]
                            if x != k and x.startswith(k.split("_")[0]) and not isinstance(v["fields"][x], dict))
            cs.append({"doc": f"{v['vendor']}: {role.get('document') or v['document']}",
                       "url": role.get("url") or v["url"], "kind": "vendor", "field": k,
                       "question": vdefs.get(k, ""), "present": f["status"] == "present",
                       "quote": f.get("quote"), "details": det, "words": role.get("words"),
                       "also": [d["url"] for r, d in roles.items() if d.get("url") != (role.get("url") or v["url"])]})
    out["vendor"] = ("Vendor public terms",
                     "Opening paper as posted by the vendor; the page may have changed since it was read, "
                     "so a quote may no longer be found on it.", cs)

    edefs = ar.definitions("ex10")
    cs = []
    for r in _load("edgar-ex10-readings.yaml")["readings"]:
        for k, a in r["answers"].items():
            if a is not None:
                cs.append({"doc": f"{r['filer']}: {r.get('title') or r['exhibit']}", "url": r["url"],
                           "kind": "edgar", "field": k, "question": edefs.get(k, ""), "present": a,
                           "quote": r["quotes"].get(k), "details": "", "words": r.get("words")})
    out["ex10"] = ("EDGAR services and technology agreements: clause presence", "", cs)

    tdefs = _bullet_defs("ex10-terms-rubric.md", "ex10-data-terms-rubric.md")
    tdefs.update(_table_defs("ex10-terms-rubric.md"))
    tdefs.setdefault("cap", "Is the supplier's (or each party's) total liability under the agreement subject "
                            "to a monetary ceiling? If so, on what basis (fees over a period, a fixed amount)?")
    cs = []
    for name in ("edgar-ex10-terms-readings.yaml", "edgar-ex10-data-terms-readings.yaml"):
        for r in _load(name)["readings"]:
            for k, f in r.items():
                if not isinstance(f, dict):
                    continue
                if k == "cap":
                    if f.get("type") not in ("ceiling", "none"):
                        continue
                    present = f["type"] == "ceiling"
                elif f.get("present") in (True, False):
                    present = f["present"]
                else:
                    continue
                cs.append({"doc": f"{r['filer']}: {r.get('title') or ''}", "url": r["url"], "kind": "edgar",
                           "field": k, "question": tdefs.get(k, ""), "present": present,
                           "quote": f.get("quote"), "details": _details(f) if present else "",
                           "words": r.get("words")})
    out["ex10-terms"] = ("EDGAR technology agreements: negotiated terms and data terms", "", cs)

    cdefs = _bullet_defs("ex10-clauses-rubric.md")
    cs = []
    for r in _load("edgar-ex10-clauses-readings.yaml")["readings"]:
        for k, f in r.items():
            if isinstance(f, dict) and f.get("present") in (True, False):
                cs.append({"doc": f"{r['filer']}: {r.get('title') or ''}", "url": r["url"], "kind": "edgar",
                           "field": k, "question": cdefs.get(k, ""), "present": f["present"],
                           "quote": f.get("quote"), "details": _details(f) if f["present"] else "",
                           "words": r.get("words")})
    out["ex10-clauses"] = ("EDGAR services and technology agreements: termination, assignment, disputes, "
                           "insurance, personnel, residuals", "", cs)

    ndefs = ar.definitions("nda")
    cs = []
    for r in _load("edgar-nda-readings.yaml")["readings"]:
        for k, a in r["labels"].items():
            if a is not None:
                cs.append({"doc": f"{r['filer']}: confidentiality agreement ({r['exhibit']})", "url": r["url"],
                           "kind": "edgar", "field": k, "question": ndefs.get(k, ndefs.get(k.replace("-", "_"), "")),
                           "present": a != "NotMentioned", "call": a, "quote": r["quotes"].get(k),
                           "details": "", "words": r.get("words")})
    out["nda"] = ("EDGAR tender-offer confidentiality agreements",
                  "The statement is judged as in ContractNLI: Entailment (the agreement says so), "
                  "Contradiction (it says the opposite), NotMentioned.", cs)

    pdefs = _table_defs("private-deal-reading-rubric.md")
    cs = []
    for r in _load("edgar-private-readings.yaml")["readings"]:
        for k, a in r["answers"].items():
            if a is not None:
                cs.append({"doc": f"{r['filer']}: {r.get('document_type') or r.get('title_family')}",
                           "url": r["url"], "kind": "edgar", "field": k, "question": pdefs.get(k, ""),
                           "present": a, "quote": r["quotes"].get(k), "details": "", "words": None})
        if r.get("survival") == "period" and r["quotes"].get("survival"):
            cs.append({"doc": f"{r['filer']}: {r.get('document_type') or r.get('title_family')}",
                       "url": r["url"], "kind": "edgar", "field": "survival", "question": pdefs.get("survival", ""),
                       "present": True, "quote": r["quotes"]["survival"],
                       "details": f"survival months: {r.get('survival_months')}", "words": None})
    out["private"] = ("EDGAR private-target purchase agreements", "", cs)
    return out


def draw(pool, n, rng):
    """`n` calls, six in ten of them `present`, fields in rotation, no document twice."""
    pool = sorted(pool, key=lambda c: (c["url"], c["field"]))
    rng.shuffle(pool)
    want = {True: n - (n * 4) // 10, False: (n * 4) // 10}
    picked, docs, seen = [], set(), {True: [], False: []}
    for _ in range(4):                       # each pass lets a field be taken once more
        for c in pool:
            p = c["present"]
            if len(seen[p]) >= want[p] or c["url"] in docs or seen[p].count(c["field"]) > _:
                continue
            if p and not c["quote"]:
                continue
            picked.append(c)
            docs.add(c["url"])
            seen[p].append(c["field"])
    return sorted(picked, key=lambda c: (not c["present"], c["field"], c["doc"]))


def text_of(call, cache):
    if call["kind"] == "edgar":
        try:
            return harvest_edgar.to_text(edgar_client.get(call["url"], cache_dir=cache))
        except Exception:  # noqa: BLE001  (a missing exhibit leaves the call without context)
            return ""
    path = os.path.join(cache, "vendor-" + re.sub(r"[^a-z0-9]+", "-", call["url"].lower())[:120])
    if not os.path.exists(path):
        text, _ = vsr.fetch(call["url"])
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def part_b(per_corpus, cache):
    rng = random.Random(SEED)
    os.makedirs(cache, exist_ok=True)
    sections, n = [], 0
    for key, (title, note, pool) in calls().items():
        items = []
        for c in draw(pool, per_corpus, rng):
            n += 1
            text = text_of(c, cache)
            text = text if isinstance(text, str) else ""
            c.update(row=f"B{n}", corpus=key, passages=[], found=None)
            if c["present"]:
                spans = locate(c["quote"], text) if text else []
                c["found"] = bool(spans)
                c["passages"] = [marked(*window(text, spans))] if spans else ["<mark>" + E(c["quote"]) + "</mark>"]
            else:
                c["search"] = search_words(c["field"])
                c["passages"] = [marked(t, s) for t, s in hits(text, c["search"])]
                c["fetched"] = bool(text)
            items.append(c)
        sections.append((key, title, note, len(pool), items))
    return sections


# ------------------------------------------------------------------------------- the page

def label(field):
    return field.replace("_", " ").replace("-", " ")


def card_a(it):
    more = ""
    if it["full"]:
        more = (f"<details><summary>The whole agreement ({it['words']:,} words)</summary>"
                f"<div class=full>{it['full']}</div></details>")
    ps = "".join(f"<blockquote>{p}</blockquote>" for p in it["passages"])
    return f"""<article class=card id=r{it['row']} data-row="{it['row']}" data-part=a>
<header><b>Row {it['row']}</b> <span class=tag>{E(label(it['field']))}</span></header>
<p class=doc>{E(it['doc'])}<br><small>{E(it['source'])}</small></p>
<p class=q>{E(it['question'])}</p>
{ps}{more}
<div class=ans role=group aria-label="Your answer for row {it['row']}">
<button type=button data-v=X>X <span>{E(it['x'])}</span></button>
<button type=button data-v=Y>Y <span>{E(it['y'])}</span></button>
<button type=button data-v="?">? <span>cannot tell</span></button>
</div>
<textarea rows=1 placeholder="Note (optional)" aria-label="Note for row {it['row']}"></textarea>
</article>"""


def card_b(c):
    call = c.get("call") or ("present" if c["present"] else "absent")
    if c["present"]:
        head = "" if c["found"] else ("<p class=warn>The quote was not found in the document as fetched today; "
                                      "it is shown alone. Open the document to see it in place.</p>")
        body = head + "".join(f"<blockquote>{p}</blockquote>" for p in c["passages"])
        ask = "Does the marked passage establish this?"
    else:
        words = ", ".join(w.replace("\\", "").replace("[sz]", "s").replace("?", "") for w in c.get("search", []))
        if not c.get("fetched"):
            body = "<p class=warn>The document could not be fetched today. Open it at its address.</p>"
        elif c["passages"]:
            body = (f"<p class=hint>The reader found no such term. A search for <i>{E(words)}</i> turns up "
                    "these lines first; they are an aid, not the reader's evidence.</p>"
                    + "".join(f"<blockquote class=aid>{p}</blockquote>" for p in c["passages"]))
        else:
            body = ("<p class=hint>The reader found no such term"
                    + (f", and a search for <i>{E(words)}</i> finds nothing" if words else "") + ".</p>")
        ask = "Is the reader right that the agreement has no such term? Confirming it means opening the document."
    det = f"<p class=det>Reader's details: {E(c['details'])}</p>" if c["details"] else ""
    size = f" · {c['words']:,} words" if c.get("words") else ""
    also = "".join(f' · <a href="{E(u)}" rel=noopener target=_blank>supplement</a>' for u in c.get("also", [])[:3])
    return f"""<article class=card id={c['row']} data-row="{c['row']}" data-part=b>
<header><b>{c['row']}</b> <span class=tag>{E(label(c['field']))}</span>
<span class="call {'yes' if c['present'] else 'no'}">reader: {E(call)}</span></header>
<p class=doc>{E(c['doc'])}<br><small><a href="{E(c['url'])}" rel=noopener target=_blank>open the document</a>{size}{also}</small></p>
<p class=q>{E(c['question'] or label(c['field']))}</p>
{det}{body}
<p class=ask>{ask}</p>
<div class=ans role=group aria-label="Your answer for {c['row']}">
<button type=button data-v=agree>Agree <span>reader is right</span></button>
<button type=button data-v=disagree>Disagree <span>reader is wrong</span></button>
<button type=button data-v="?">? <span>cannot tell</span></button>
</div>
<textarea rows=1 placeholder="Note (where it is, or why not)" aria-label="Note for {c['row']}"></textarea>
</article>"""


CSS = """
:root{--bg:#f6f5f1;--card:#fff;--ink:#1c1b19;--mute:#6b675f;--line:#dedbd2;--acc:#1f4e79;--mark:#ffe58a;--ok:#1d6b43;--no:#8a3b12}
@media(prefers-color-scheme:dark){:root{--bg:#161614;--card:#1f1f1c;--ink:#ecebe6;--mute:#a09c92;--line:#383630;--acc:#8ab8e6;--mark:#6b5a10;--ok:#7fd0a3;--no:#f0a37a}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:46rem;margin:0 auto;padding:0 .9rem 6rem}
h1{font-size:1.45rem;line-height:1.25;margin:1.4rem 0 .4rem}h2{font-size:1.2rem;margin:2.4rem 0 .3rem;padding-top:.6rem;border-top:2px solid var(--ink)}
h3{font-size:1rem;margin:1.8rem 0 .2rem}p{margin:.5rem 0}small,.sub{color:var(--mute)}a{color:var(--acc)}
.bar{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:.5rem .9rem;display:flex;gap:.5rem;align-items:center;flex-wrap:wrap;font-size:.85rem}
.bar b{font-variant-numeric:tabular-nums}.bar .sp{flex:1}
.bar button,.tools button{font:inherit;font-size:.85rem;padding:.35rem .6rem;border:1px solid var(--line);border-radius:.4rem;background:var(--card);color:var(--ink);cursor:pointer}
.bar button[aria-pressed=true]{background:var(--ink);color:var(--bg)}
.tools{display:flex;gap:.5rem;flex-wrap:wrap;margin:.8rem 0}
.how{background:var(--card);border:1px solid var(--line);border-radius:.6rem;padding:.7rem .9rem;margin:.8rem 0}
.how ol,.how ul{margin:.3rem 0;padding-left:1.2rem}.toc a{display:inline-block;margin:.1rem .5rem .1rem 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:.6rem;padding:.8rem .9rem;margin:.9rem 0;scroll-margin-top:3.5rem}
.card.done{border-left:4px solid var(--ok)}
.card header{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap}
.tag{font-size:.78rem;border:1px solid var(--line);border-radius:1rem;padding:.05rem .55rem;color:var(--mute)}
.call{font-size:.78rem;font-weight:600;margin-left:auto}.call.yes{color:var(--ok)}.call.no{color:var(--no)}
.doc{font-size:.88rem;overflow-wrap:anywhere}.q{font-weight:600}.ask,.hint,.det{font-size:.9rem}.det{color:var(--mute)}
.warn{font-size:.88rem;color:var(--no)}
blockquote{margin:.6rem 0;padding:.6rem .75rem;border-left:3px solid var(--acc);background:var(--bg);border-radius:0 .4rem .4rem 0;font:15px/1.55 Georgia,"Times New Roman",serif;overflow-wrap:anywhere}
blockquote.aid{border-left-color:var(--line)}
mark{background:var(--mark);color:inherit;padding:0 .1em;border-radius:.15em}
details{margin:.5rem 0}summary{cursor:pointer;color:var(--acc);font-size:.9rem}
.full{max-height:70vh;overflow:auto;padding:.6rem .75rem;background:var(--bg);border-radius:.4rem;font:15px/1.55 Georgia,serif;overflow-wrap:anywhere}
.ans{display:grid;grid-template-columns:repeat(3,1fr);gap:.4rem;margin:.7rem 0 .4rem}
.ans button{font:inherit;font-weight:700;padding:.55rem .3rem;border:1.5px solid var(--line);border-radius:.5rem;background:var(--card);color:var(--ink);cursor:pointer;min-height:3rem}
.ans button span{display:block;font-weight:400;font-size:.78rem;color:var(--mute)}
.ans button[aria-pressed=true]{border-color:var(--acc);background:var(--acc);color:#fff}
@media(prefers-color-scheme:dark){.ans button[aria-pressed=true]{color:#111}}
.ans button[aria-pressed=true] span{color:inherit}
textarea{width:100%;font:inherit;font-size:.9rem;padding:.4rem .5rem;border:1px solid var(--line);border-radius:.4rem;background:var(--bg);color:var(--ink);resize:vertical}
body.todo .card.done{display:none}
[hidden]{display:none!important}#out{border-top:1px solid var(--line);margin-top:.6rem;padding-top:.3rem}#out h4{margin:.4rem 0;font-size:.9rem}
#out textarea{font:12px/1.4 ui-monospace,Menlo,monospace;white-space:pre;overflow:auto}
.tools .dl{font-size:.85rem;padding:.35rem .6rem;border:1px solid var(--line);border-radius:.4rem;background:var(--card);color:var(--ink);text-decoration:none}
@media print{.bar,.tools{display:none}.card{break-inside:avoid}details>*{display:block}.full{max-height:none}}
"""

JS = """
const KEY='mpl-review-packet-'+DATA.seed;let S={},kept=true;
try{S=JSON.parse(localStorage.getItem(KEY)||'{}')||{};localStorage.setItem(KEY,JSON.stringify(S))}catch(e){kept=false}
if(!kept)document.getElementById('nokeep').hidden=false;
const cards=[...document.querySelectorAll('.card')];
function save(){try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}}
function paint(c){const s=S[c.dataset.row]||{};
  c.querySelectorAll('.ans button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.v===s.a)));
  c.classList.toggle('done',!!s.a)}
function count(){for(const p of['a','b']){const cs=cards.filter(c=>c.dataset.part===p);
  document.getElementById('n'+p).textContent=cs.filter(c=>(S[c.dataset.row]||{}).a).length+'/'+cs.length}}
cards.forEach(c=>{const r=c.dataset.row,t=c.querySelector('textarea');t.value=(S[r]||{}).n||'';paint(c);
  c.querySelectorAll('.ans button').forEach(b=>b.onclick=()=>{const s=S[r]=S[r]||{};s.a=s.a===b.dataset.v?'':b.dataset.v;save();paint(c);count()});
  t.oninput=()=>{(S[r]=S[r]||{}).n=t.value;save()}});
count();
const q=v=>{v=String(v==null?'':v);return /[",\\n\\r]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
function csv(cols,rows,name){const body=[cols.join(',')].concat(rows.map(r=>cols.map(c=>q(r[c])).join(','))).join('\\r\\n')+'\\r\\n';
  const done=rows.filter(r=>r.your_answer).length,box=document.getElementById('out'),t=box.querySelector('textarea'),say=m=>box.querySelector('.msg').textContent=m;
  box.querySelector('h4').textContent=name+' · '+done+' of '+rows.length+' answered';t.value=body;say('');box.hidden=false;box.scrollIntoView({block:'nearest'});
  const file=()=>new File([body],name,{type:'text/csv'});
  box.querySelector('.copy').onclick=async()=>{try{await navigator.clipboard.writeText(body);say('Copied. Paste it into an e-mail or a file named '+name+'.')}
    catch(e){t.focus();t.select();let ok=false;try{ok=document.execCommand('copy')}catch(_){}
      say(ok?'Copied. Paste it into an e-mail or a file named '+name+'.':'Copying is blocked here: the text is selected above; copy it by hand.')}};
  const sh=box.querySelector('.share');let can=false;try{can=!!navigator.canShare&&navigator.canShare({files:[file()]})}catch(e){}
  sh.hidden=!can;sh.onclick=()=>navigator.share({files:[file()],title:name}).catch(e=>{if(e.name!=='AbortError')say('Sharing is blocked here; use Copy.')});
  const dl=box.querySelector('.dl');dl.download=name;
  try{dl.href=URL.createObjectURL(new Blob([body],{type:'text/csv'}))}catch(e){dl.href='data:text/csv;charset=utf-8,'+encodeURIComponent(body)}
  dl.onclick=()=>say('If no file appears, this viewer blocks downloads: use Copy, or open the page in a browser.')}
document.querySelector('#out .close').onclick=()=>document.getElementById('out').hidden=true;
function fill(rows){return rows.map(r=>{const s=S[r.row]||{};return Object.assign({},r,{your_answer:s.a||'',note:s.n||''})})}
document.getElementById('xa').onclick=()=>csv(DATA.colsA,fill(DATA.a),'spot-check-sheet.csv');
document.getElementById('xb').onclick=()=>csv(DATA.colsB,fill(DATA.b),'model-read-check-sheet.csv');
const todo=document.getElementById('todo');
todo.onclick=()=>{const on=document.body.classList.toggle('todo');todo.setAttribute('aria-pressed',String(on))};
"""


def page(rows_a, items_a, sections, sheet_b):
    na, nb = len(items_a), len(sheet_b)
    fields = []
    for it in items_a:
        if not fields or fields[-1][0] != (it["lens"], it["field"]):
            fields.append(((it["lens"], it["field"]), it["question"], []))
        fields[-1][2].append(it)
    a_html = []
    for (lens, field), question, its in fields:
        head = label(field) if lens == "ex10" else f"{field}: {question}"
        a_html.append(f"<h3 id=a-{E(field)}>{E(head)}</h3>" + "".join(card_a(it) for it in its))
    b_html = []
    for key, title, note, pool, items in sections:
        b_html.append(f"<h3 id=b-{key}>{E(title)}</h3><p class=sub>{len(items)} calls drawn from "
                      f"{pool:,}. {E(note)}</p>" + "".join(card_b(c) for c in items))
    toc_a = " ".join(f"<a href='#a-{E(f)}'>{E(label(f))}</a>" for (_, f), _, _ in fields)
    toc_b = " ".join(f"<a href='#b-{k}'>{E(t.split(':')[0])}</a>" for k, t, *_ in sections)
    data = json.dumps({"seed": SEED, "colsA": list(rows_a[0]), "a": rows_a,
                       "colsB": list(sheet_b[0]), "b": sheet_b}, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Human review packet: market-position-lookup</title><style>{CSS}</style></head><body>
<div class=bar><span>Sheet <b id=na>0/{na}</b></span><span>Model-read <b id=nb>0/{nb}</b></span><span class=sp></span>
<button type=button id=todo aria-pressed=false>Unanswered only</button></div>
<main>
<h1>Human review packet</h1>
<p class=sub>market-position-lookup · {na + nb} items for a lawyer to read: the {na} cells of the blind spot-check sheet,
and {nb} calls sampled from the corpora that only models have read. Not legal advice; a check on the readers.</p>
<div class=how><b>How to answer</b>
<ol><li>Read the question, then the passage. Marked text is what somebody cited, on either side; it is not the answer.</li>
<li><b>Part A</b> is blind: two answers, X and Y, one a model reader's and one the published expert label. Pick the one the text supports, or ?. Please do not open the key until you are done.</li>
<li><b>Part B</b> shows one reader's call. Agree, disagree or ?. A call of <i>absent</i> can only be confirmed in the document itself; its address is on the card.</li>
<li>Answers are kept in this browser as you go. When you finish, or to hand over part-way, export each part below: copy the text, share the file or download it, and send it back.</li></ol>
<p class=warn id=nokeep hidden>This viewer does not keep answers between visits. Export before you close the page, or open the file in a browser.</p>
<div class=tools><button type=button id=xa>Export Part A (spot-check-sheet.csv)</button>
<button type=button id=xb>Export Part B (model-read-check-sheet.csv)</button></div>
<div id=out hidden><h4></h4><textarea readonly rows=6 aria-label="The filled sheet as CSV"></textarea>
<div class=tools><button type=button class=copy>Copy</button><button type=button class=share hidden>Share file</button>
<a class=dl role=button>Download</a><button type=button class=close>Close</button></div><p class="msg sub" aria-live=polite></p></div></div>
<h2 id=part-a>Part A · the blind sheet ({na} cells)</h2>
<p class=sub>Rows 1-35: contracts from CUAD v1. Rows 36-60: confidentiality agreements from ContractNLI, where each
statement is Entailment (the agreement says so), Contradiction (it says the opposite) or NotMentioned.</p>
<p class=toc>{toc_a}</p>
{''.join(a_html)}
<h2 id=part-b>Part B · calls no person has checked ({nb})</h2>
<p class=sub>Six corpora read by models and checked only by other models. Each card is one call of one reader on one
filed or posted document, drawn at random (seed {SEED}), about six in ten of them <i>present</i>.</p>
<p class=toc>{toc_b}</p>
{''.join(b_html)}
<p class=sub>Sources: CUAD v1 (The Atticus Project, CC BY 4.0); ContractNLI (Koreeda and Manning, CC BY 4.0); exhibits filed
with the SEC on EDGAR; vendors' published terms. Generated by scripts/human_review_packet.py.</p>
</main><script>const DATA={data};{JS}</script></body></html>
"""


def make(a):
    rows_a, items_a = part_a(a.out, a.cnli_dir)
    sections = part_b(a.per_corpus, a.cache)
    sheet_b = [{"row": c["row"], "corpus": c["corpus"], "document": c["doc"], "url": c["url"], "field": c["field"],
                "definition": c["question"], "reader_call": c.get("call") or ("present" if c["present"] else "absent"),
                "reader_details": c["details"], "reader_quote": c["quote"] or "", "your_answer": "", "note": ""}
               for *_, items in sections for c in items]
    with open(os.path.join(a.out, "model-read-check-sheet.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sheet_b[0]))
        w.writeheader()
        w.writerows(sheet_b)
    with open(os.path.join(a.out, "review-packet.html"), "w", encoding="utf-8") as fh:
        fh.write(page(rows_a, items_a, sections, sheet_b))
    for key, _, _, pool, items in sections:
        lost = [c["row"] for c in items if c["present"] and not c["found"]]
        dark = [c["row"] for c in items if not c["present"] and not c.get("fetched")]
        print(f"{key:13s} {len(items)} of {pool} calls; quote not found today: {lost or 'none'}; "
              f"document not fetched: {dark or 'none'}")
    print(f"{len(items_a)} sheet cells + {len(sheet_b)} model-read calls -> {a.out}/review-packet.html")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("make",))
    ap.add_argument("--cnli-dir", default=os.environ.get("MPL_CNLI_DIR"), required=not os.environ.get("MPL_CNLI_DIR"))
    ap.add_argument("--cache", default=".edgar-cache")
    ap.add_argument("--per-corpus", type=int, default=10)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "review"))
    make(ap.parse_args())


if __name__ == "__main__":
    main()
