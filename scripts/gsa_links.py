#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""GSA-approved supplier agreements: the service level and data processing documents they link to.

Sixty-five of the 300 files of corpus gsa-csa-2026 leave the service level or the breach notice
undecided because the document that states it is not in the file. This lists the ones that print
an address for that document, fetches it, and has it read.

Rules fixed on 2026-12-25, before any address was fetched:

  * WHICH FILES. Those where the counted reading of sla_commitment or breach_notification is
    'unclear'. No other call is reopened.
  * WHICH ADDRESSES. Only an address printed in the file's own text whose path names the document:
    SLA matches for an undecided service level, DPA for an undecided breach notice. No search, no
    guessed address, no repair of an address the PDF broke across lines.
  * FETCH. Once each, from the manufacturer's site. A page that does not answer, or does not hold
    the document, leaves the call undecided.
  * READING. The fetched text is put beside the file as a second document and the rubric's
    service level and breach notice fields are read again by the first reader's model; a reader
    of a different model reads every one of them again, blind. A call changes only from
    'unclear', only to what the first reader found, and is marked as resolved from a linked page.
  * WHAT IT IS. The page as the manufacturer publishes it on the day of the fetch: its
    commercial terms today, not the version GSA approved. Every position it touches says how
    many of its calls rest on such a page.

    python3 scripts/gsa_links.py list --store DIR     # needs the PDFs and pdftotext
"""
import argparse
import os
import re
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_index_gsa as g  # noqa: E402

LINKS = os.path.join(g.DATA, "gsa-csa-linked-documents.yaml")
ADDRESS = re.compile(r"https?://[^\s<>\"')\]]+|www\.[a-z0-9.-]+\.[a-z]{2,}/[^\s<>\"')\]]+", re.I)
SLA = re.compile(r"sla\b|service-?level|uptime|availability", re.I)
DPA = re.compile(r"dpa\b|data-?process|data-?protect|gdpr", re.I)
NEEDS = {"sla_commitment": SLA, "breach_notification": DPA}


def listing(store):
    readings = {r["sha256"]: r for r in g._load(g.READINGS)["readings"]}
    rows = []
    for m in g.drawn():
        r = readings[m["sha256"]]
        need = [k for k in NEEDS if (r["fields"].get(k) or {}).get("status") == "unclear"]
        if not need:
            continue
        found = sorted({u.rstrip(".,;:") for u in ADDRESS.findall(g._text(store, m))})
        row = {"manufacturer": m["manufacturer"], "sha256": m["sha256"], "undecided": need}
        links = [{"for": k, "address": u} for k in need for u in found if NEEDS[k].search(u)]
        if links:
            row["links"] = links
        rows.append(row)
    rows.sort(key=lambda r: r["manufacturer"].lower())
    out = {"what": ("the GSA-approved supplier agreements whose service level or breach notice the counted "
                    "reading left undecided, and the addresses each prints for the document that states it"),
           "rules": {"sla_commitment": SLA.pattern, "breach_notification": DPA.pattern},
           "files": len(rows), "with_an_address": sum("links" in r for r in rows),
           "hosts": sorted({re.sub(r"^https?://", "", x["address"]).split("/")[0].lower()
                            for r in rows for x in r.get("links", [])}),
           "rows": rows}
    with open(LINKS, "w", encoding="utf-8") as fh:
        yaml.safe_dump(out, fh, sort_keys=False, width=110, allow_unicode=True)
    print(LINKS, out["files"], "files;", out["with_an_address"], "print an address;", out["hosts"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").add_argument("--store", required=True)
    a = ap.parse_args()
    listing(a.store)


if __name__ == "__main__":
    main()
