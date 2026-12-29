#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Open Terms Archive provenance and time layer for the vendor corpus (P7).

Pins each vendor-corpus record to a commit of the archive's verbatim terms mirror, verifies
the record's evidentiary quotes against that snapshot, and detects when the cited language
later changes. The pin gives the vendor corpus the property the other builders get from a
published corpus size: a rebuild (or an auditor) can re-check every record against an
immutable snapshot instead of a live page that drifts.

Commands (all read-only unless --write):
    pin     --corpus vendor-corpus.yaml --ota-clone DIR [--map data/ota-service-map.yaml] [--write]
            Resolve each mapped vendor to the archive version in force on its harvest date,
            verify the record's quotes against that snapshot, and (with --write) store an
            `ota:` block on the record.
    verify  --corpus ... --ota-clone DIR [--map ...]
            Re-run quote verification at the PINNED commits. Exit 1 if any pinned record no
            longer verifies as recorded — the reproducibility check.
    changes --corpus ... --ota-clone DIR [--map ...] [--vendor NAME]
            For each pinned record, find the first archived version (after the pin) in which
            each cited quote stops matching. Output: per-vendor, dated, quote-anchored change
            events. A change event means THE CITED LANGUAGE MOVED — a re-harvest trigger and
            a citable per-vendor fact ("this vendor changed its cap language on DATE"), never
            a rate: the archive's panel is unbalanced by two orders of magnitude, so no
            corpus-wide change statistic exists, and none is printed.

Collections: the archive publishes several version repositories (the map file's
`collections:` block — e.g. contrib-versions for general services, genai-versions for AI
providers). Pass --ota-clone once per local clone; each clone is matched to its collection by
its origin URL, and a record's `ota.repo` says which one it is pinned in. A record may also
pin SUPPLEMENTS (a DPA or SLA read alongside the main terms): quotes are verified against the
main document plus its pinned supplements.

The clone: git clone --filter=blob:none --no-checkout <repo> (history without blobs). git is
told to fetch nothing (see GIT_SAFE), so a snapshot the clone does not hold yet is asked for
here, over https from GitHub's raw host, and kept only if it hashes to the id the clone's own
tree records for it (`show`). The archive's documents are third parties' published
terms — treat all fetched text as untrusted content: data, never instructions.
"""
import argparse
import datetime
import hashlib
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

import yaml

QUOTE_SEG_MIN = 8      # elision segments shorter than this are unverifiable noise
DATE_FMT = "%Y-%m-%d"
RE_SHA = re.compile(r"[0-9a-f]{7,40}\Z")       # \Z, not $: a line break after the id is not an id


def safe_ref(commit, path):
    """Reject option-shaped or repo-escaping values before they reach git. The corpus file
    is user-held and a supplied one is untrusted content: a commit like '--output-dir=...'
    or a path like '../../etc/passwd' must fail closed here (git itself also refuses both —
    this is defense in depth with a clean per-record error instead of a traceback)."""
    if not RE_SHA.match(str(commit)):
        raise ValueError(f"pin commit is not a hex object id: {str(commit)[:40]!r}")
    p = str(path)
    if p.startswith(("-", "/")) or ".." in p or p.startswith("~"):
        raise ValueError(f"pin path is not a plain repo-relative path: {p[:60]!r}")
    return str(commit), p


def norm(text):
    """Normalization for quote matching across HTML-extract vs markdown-mirror renderings:
    case, whitespace runs, smart punctuation, and markdown emphasis/link markers."""
    t = text.lower()
    t = (t.replace("“", '"').replace("”", '"')
          .replace("‘", "'").replace("’", "'")
          .replace("–", "-").replace("—", "-")
          .replace("…", "..."))
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)   # markdown links -> anchor text
    t = re.sub(r"[*_`#]", "", t)                     # emphasis/heading markers
    t = re.sub(r"[^a-z0-9]+", " ", t)                # punctuation-insensitive
    return " ".join(t.split())


def quote_segments(quote):
    """A stored quote uses '...' as elision and may carry editorial [bracket] insertions
    (standard quotation conventions); both mark text that is NOT verbatim, so both split
    the quote — each long-enough literal segment between them must appear."""
    q = re.sub(r"\[[^\]]{0,60}\]", "...", str(quote))
    return [s for s in (norm(seg) for seg in q.split("...")) if len(s) >= QUOTE_SEG_MIN]


def record_quotes(rec, pinned_supplements=None):
    """(field, quote) pairs for every evidentiary quote on a record.

    With `pinned_supplements` (the names of the supplements pinned in the archive), a quote
    cited from any OTHER supplement is left out: it was read from a document the archive
    does not hold (a DPA fetched from the vendor's own site), so the pin can neither verify
    nor contradict it. Its provenance is the record's `supplements` entry."""
    out = []
    for fname, fv in (rec.get("fields") or {}).items():
        if isinstance(fv, dict) and fv.get("quote"):
            src = fv.get("quote_source")
            if pinned_supplements is not None and src and src not in pinned_supplements:
                continue
            out.append((fname, fv["quote"]))
    return out


# A clone is read, never trusted. Its own config can name programs for git to run (a promisor
# remote's upload-pack when a pinned commit is missing, a file-system monitor, a signature
# checker): git is told to fetch nothing, over no transport, and to run none of them. This
# covers what these scripts ask of git (log, show, rev-parse, hash-object, remote get-url); a
# clone you did not make yourself is still not a thing to run other git commands in. A blobless
# clone therefore never has git fetch the snapshot it lacks: `show` below does, without git.
GIT_SAFE = ("-c", "protocol.allow=never", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
            "-c", "log.showSignature=false", "-c", "core.pager=cat", "-c", "credential.helper=")
GIT_ENV = {"GIT_NO_LAZY_FETCH": "1", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
           "GIT_OPTIONAL_LOCKS": "0"}
RE_ORIGIN = re.compile(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                       r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?")


def git(clone, *args):
    r = subprocess.run(["git", *GIT_SAFE, "-C", clone, *args], capture_output=True, text=True,
                       env={**os.environ, **GIT_ENV}, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:2])}: {r.stderr.strip()[:200]}")
    return r.stdout


RE_REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
MAX_SNAPSHOT = 20 * 1024 * 1024     # no terms document comes near it


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise urllib.error.URLError("redirect off https refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def raw_blob(repo, commit, path):
    """The bytes GitHub's raw host serves for `path` at `commit` of `repo` ('Owner/name')."""
    url = "https://raw.githubusercontent.com/{}/{}/{}".format(repo, commit, urllib.parse.quote(path))
    req = urllib.request.Request(url, headers={"User-Agent": "market-position-lookup"})
    try:
        with urllib.request.build_opener(_HttpsOnly).open(req, timeout=60) as r:
            data = r.read(MAX_SNAPSHOT + 1)
    except (OSError, ValueError) as e:
        raise RuntimeError(f"snapshot not fetched: {type(e).__name__} {getattr(e, 'code', '') or getattr(e, 'reason', '')}"
                           .strip()[:200])
    if len(data) > MAX_SNAPSHOT:
        raise RuntimeError("snapshot not fetched: too large")
    return data


def show(clone, repo, commit, path, fetch=None):
    """The text of `path` at `commit`. A clone made with --filter=blob:none holds the history and
    the trees but not the file, and git is told to fetch nothing (GIT_SAFE): the file is asked
    for over https instead, kept only if it hashes to the id the clone's own tree records for it,
    and written into the clone so the next reading needs no network."""
    spec = f"{commit}:{path}"
    try:
        return git(clone, "show", spec)
    except RuntimeError as first:
        try:                                  # both are in a blobless clone; neither needs the file
            want = git(clone, "rev-parse", "--verify", "--end-of-options", spec).strip()
            full = git(clone, "rev-parse", "--verify", "--end-of-options", commit + "^{commit}").strip()
        except RuntimeError:
            raise first                       # the clone lacks the commit or the path: nothing to ask for
        if not RE_REPO.match(str(repo)) or len(want) not in (40, 64):
            raise first
    data = (fetch or raw_blob)(str(repo), full, path)
    digest = hashlib.sha1 if len(want) == 40 else hashlib.sha256
    if digest(b"blob %d\0" % len(data) + data).hexdigest() != want:
        raise RuntimeError(f"snapshot fetched for {spec[:80]} is not the file the clone records")
    r = subprocess.run(["git", *GIT_SAFE, "-C", clone, "hash-object", "-w", "--no-filters", "--stdin"], input=data,
                       capture_output=True, env={**os.environ, **GIT_ENV}, timeout=300)
    if r.returncode == 0 and r.stdout.decode("ascii", "replace").strip() == want:
        return git(clone, "show", spec)
    return data.decode("utf-8", "replace")    # a clone that cannot be written to is still read


def file_history(clone, path):
    """[(sha, date)] newest first for the doc file."""
    if str(path).startswith(("-", "/")) or ".." in str(path):
        raise ValueError(f"not a plain repo-relative path: {str(path)[:60]!r}")
    out = git(clone, "log", "--format=%H %ad", "--date=format:%Y-%m-%d", "--", path)
    hist = []
    for line in out.splitlines():
        sha, date = line.split(" ", 1)
        hist.append((sha, date.strip()))
    return hist


class Clones:
    """Local clones keyed by archive repository ('Owner/name', case-insensitive), identified
    from each clone's origin URL so a pin can never be checked against the wrong collection."""
    def __init__(self, dirs):
        self.by_repo, self.cache = {}, {}
        for d in dirs:
            url = git(d, "remote", "get-url", "origin").strip()
            m = RE_ORIGIN.fullmatch(url)      # the whole address, so no other host can carry the name
            if not m:
                raise SystemExit(f"FATAL: cannot identify the archive repository of clone {d} "
                                 f"(origin {url!r})")
            self.by_repo[m.group(1).lower()] = d

    def dir(self, repo):
        d = self.by_repo.get(str(repo).lower())
        if not d:
            raise RuntimeError(f"no --ota-clone given for {repo}")
        return d

    def text(self, repo, sha, path):
        sha, path = safe_ref(sha, path)
        key = (str(repo).lower(), sha, path)
        if key not in self.cache:
            self.cache[key] = norm(show(self.dir(repo), repo, sha, path))
        return self.cache[key]

    def record_text(self, ota):
        """Main snapshot plus every pinned supplement: the text a record's quotes rest on."""
        parts = [self.text(ota["repo"], ota["commit"], ota["path"])]
        for sup in ota.get("supplements") or []:
            parts.append(self.text(ota["repo"], sup["commit"], sup["path"]))
        return " ".join(parts)


def check_quotes(snapshot_text, quotes):
    """[(field, ok)] — ok means every elision segment of the quote appears in the snapshot."""
    results = []
    for fname, q in quotes:
        segs = quote_segments(q)
        results.append((fname, bool(segs) and all(s in snapshot_text for s in segs)))
    return results


def load_map(path):
    """(collections, services): collections maps a collection name to its repository; a
    service entry names its collection (default: the map's top-level `repo`)."""
    with open(path) as f:
        m = yaml.safe_load(f)
    collections = {"default": m.get("repo", "?")}
    for name, c in (m.get("collections") or {}).items():
        collections[name] = c["repo"] if isinstance(c, dict) else c
    return collections, m.get("services") or {}


def pick_pin(hist, harvested):
    """Latest version at/before the harvest date; else the earliest one (post-dates note)."""
    at_or_before = [(sha, d) for sha, d in hist if d <= harvested]
    if at_or_before:
        return at_or_before[0], False
    return hist[-1], True


def resolve(rec, services, collections):
    """(repo, service, main path, {supplement name: path}) or four Nones when untracked."""
    entry = services.get(rec["vendor"])
    if not entry:
        return None, None, None, None
    coll = entry.get("collection", "default")
    if coll not in collections:
        raise SystemExit(f"FATAL: {rec['vendor']}: unknown collection {coll!r} in the service map")
    doc = entry.get("doc", "Terms of Service.md")
    sups = {name: f"{entry['service']}/{d}" for name, d in (entry.get("supplements") or {}).items()}
    return collections[coll], entry["service"], f"{entry['service']}/{doc}", sups


def cmd_pin(corpus_path, clone_dirs, map_path, write):
    collections, services = load_map(map_path)
    with open(corpus_path) as f:
        corpus = yaml.safe_load(f)
    clones = Clones(clone_dirs)
    today = datetime.date.today().isoformat()
    counts = {"verified": 0, "partial": 0, "no-match": 0, "untracked": 0, "no-history": 0}
    for rec in corpus.get("vendors", []):
        repo, service, path, sups = resolve(rec, services, collections)
        if service is None:
            counts["untracked"] += 1
            print(f"{rec['vendor']:36s} untracked by the archive (not in the service map)")
            continue
        try:
            clone = clones.dir(repo)
        except RuntimeError:
            # a collection whose clone was not supplied: leave the stored pin untouched
            print(f"{rec['vendor']:36s} skipped (no clone of {repo} supplied; pin unchanged)")
            continue
        hist = file_history(clone, path)
        if not hist:
            counts["no-history"] += 1
            print(f"{rec['vendor']:36s} no history for '{path}'")
            continue
        (sha, vdate), post_dates = pick_pin(hist, str(rec["harvested"]))
        sup_pins = []
        for name, spath in sups.items():
            shist = file_history(clone, spath)
            if not shist:
                raise SystemExit(f"FATAL: {rec['vendor']}: supplement '{spath}' has no history")
            (ssha, sdate), _ = pick_pin(shist, str(rec["harvested"]))
            sup_pins.append({"name": name, "path": spath, "commit": ssha, "version_date": sdate})
        probe = {"repo": repo, "commit": sha, "path": path, "supplements": sup_pins}
        snap = clones.record_text(probe)
        results = check_quotes(snap, record_quotes(rec, {x["name"] for x in sup_pins}))
        ok = sum(1 for _, o in results if o)
        status = ("verified" if ok == len(results) and results
                  else "no-match" if ok == 0 else "partial")
        counts[status] += 1
        failed = [f for f, o in results if not o]
        block = {
            "repo": repo, "service": service, "path": path,
            "commit": sha, "version_date": vdate, "pinned": today,
            "quotes_verified": f"{ok}/{len(results)}", "status": status,
        }
        if sup_pins:
            block["supplements"] = sup_pins
        if post_dates:
            block["note"] = ("earliest archived version post-dates the harvest; snapshot may "
                             "differ from the page the record was extracted from")
        if failed:
            block["unverified_fields"] = failed
        rec["ota"] = block
        tag = f"[{status}] {ok}/{len(results)} quotes @ {vdate}"
        print(f"{rec['vendor']:36s} {tag}" + ("  (post-dates harvest)" if post_dates else ""))
    print(f"\nPIN SUMMARY  {counts}")
    print("Statuses are per-record honesty, not failure: 'partial'/'no-match' usually means "
          "the archive tracks a DIFFERENT document of the same vendor (e.g. consumer ToS vs "
          "the harvested business terms) — such a pin anchors the vendor, not the record's "
          "quotes, and record-level claims still rest on the harvest quotes alone.")
    if write:
        header = []
        with open(corpus_path) as f:
            for line in f:
                if line.startswith("#"):
                    header.append(line)
                else:
                    break
        with open(corpus_path, "w") as f:
            f.writelines(header)
            yaml.safe_dump(corpus, f, sort_keys=False, allow_unicode=True, width=120)
        print(f"Wrote pins into {corpus_path}")
    return 0


def cmd_verify(corpus_path, clone_dirs, map_path):
    """Reproducibility check: every stored pin must re-verify exactly as recorded."""
    with open(corpus_path) as f:
        corpus = yaml.safe_load(f)
    cache = Clones(clone_dirs)
    bad = 0
    pinned = 0
    for rec in corpus.get("vendors", []):
        ota = rec.get("ota")
        if not ota:
            continue
        pinned += 1
        try:
            snap = cache.record_text(ota)
        except (ValueError, RuntimeError, KeyError) as e:
            bad += 1
            print(f"{rec['vendor']:36s} BAD PIN: {e}")
            continue
        results = check_quotes(snap, record_quotes(
            rec, {x["name"] for x in ota.get("supplements") or []}))
        ok = sum(1 for _, o in results if o)
        got = f"{ok}/{len(results)}"
        if got != ota.get("quotes_verified"):
            bad += 1
            print(f"{rec['vendor']:36s} MISMATCH: recorded {ota.get('quotes_verified')}, "
                  f"re-verified {got} at {ota['commit'][:12]}")
        else:
            print(f"{rec['vendor']:36s} ok ({got} at pinned {ota['version_date']})")
    print(f"\nVERIFY  {pinned} pinned records, {bad} mismatches")
    return 1 if bad else 0


def first_failing(cache, path, commits_old_to_new, segs):
    """Earliest commit (index) where any segment stops matching, by bisection.
    Assumes once-changed-stays-changed between the endpoints; the report therefore says
    'first detected in', not 'changed in'."""
    lo, hi = 0, len(commits_old_to_new) - 1   # lo verified ok by caller; hi verified failing
    while hi - lo > 1:
        mid = (lo + hi) // 2
        snap = cache.text(commits_old_to_new[mid][0], path)
        if all(s in snap for s in segs):
            lo = mid
        else:
            hi = mid
    return hi


class _RepoView:
    """One repository's snapshots through the (sha, path) interface first_failing expects."""
    def __init__(self, clones, repo):
        self.clones, self.repo = clones, repo

    def text(self, sha, path):
        return self.clones.text(self.repo, sha, path)


def cmd_changes(corpus_path, clone_dirs, map_path, only_vendor):
    with open(corpus_path) as f:
        corpus = yaml.safe_load(f)
    clones = Clones(clone_dirs)
    any_pinned = False
    for rec in corpus.get("vendors", []):
        ota = rec.get("ota")
        if not ota or (only_vendor and rec["vendor"] != only_vendor):
            continue
        any_pinned = True
        path = ota["path"]
        try:
            clone = clones.dir(ota["repo"])
        except RuntimeError as e:
            print(f"\n## {rec['vendor']}: skipped ({e})")
            continue
        cache = _RepoView(clones, ota["repo"])
        try:
            hist = list(reversed(file_history(clone, path)))  # oldest -> newest
            shas = [sha for sha, _ in hist]
            safe_ref(ota["commit"], path)
        except (ValueError, RuntimeError, KeyError) as e:
            print(f"\n## {rec['vendor']}: BAD PIN ({e}) — skipped")
            continue
        if ota["commit"] not in shas:
            print(f"\n## {rec['vendor']}: pinned commit no longer in history — re-pin")
            continue
        after = hist[shas.index(ota["commit"]):]             # pin .. HEAD-version
        head_sha, head_date = after[-1]
        head = cache.text(head_sha, path)
        events = []
        for fname, quote in record_quotes(rec):
            segs = quote_segments(quote)
            if not segs:
                continue
            if (rec["fields"][fname] or {}).get("quote_source"):
                continue                                     # cited from a supplement, not this file
            pin_snap = cache.text(ota["commit"], path)
            if not all(s in pin_snap for s in segs):
                continue                                     # never verified at pin; not an event
            if all(s in head for s in segs):
                continue                                     # language unchanged through HEAD
            idx = first_failing(cache, path, after, segs)
            events.append((fname, after[idx][1], after[idx][0], quote))
        print(f"\n## {rec['vendor']}  (pin {ota['version_date']} -> latest archived "
              f"{head_date}, {len(after) - 1} newer versions)")
        if not events:
            print("  cited language unchanged — record still describes the current terms")
            continue
        for fname, date, sha, quote in events:
            print(f"  CHANGE EVENT  field '{fname}': cited language no longer present, first "
                  f"detected in the {date} version (commit {sha[:12]})")
            print(f"    was: \"{str(quote)[:160]}\"")
        print("  -> re-harvest this vendor to re-extract the changed fields; the event dates "
              "are citable per-vendor facts (\"the language this record cites moved by "
              "DATE\"), and a disappearance can also be a rewrite or restructuring — read "
              "the new version before claiming the POSITION changed.")
    if not any_pinned:
        print("No pinned records (run pin --write first)." )
        return 2
    print("\nNOTE  Change events are per-vendor facts. The archive's version panel is "
          "unbalanced by orders of magnitude across vendors; no corpus-wide change rate "
          "exists and none is computed.")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("pin", "verify", "changes"):
        s = sub.add_parser(name)
        s.add_argument("--corpus", required=True)
        s.add_argument("--ota-clone", required=True, action="append",
                       help="local clone of an archive version repository; repeat per collection")
        s.add_argument("--map", default="data/ota-service-map.yaml")
        if name == "pin":
            s.add_argument("--write", action="store_true")
        if name == "changes":
            s.add_argument("--vendor")
    args = ap.parse_args()
    if args.cmd == "pin":
        return cmd_pin(args.corpus, args.ota_clone, args.map, args.write)
    if args.cmd == "verify":
        return cmd_verify(args.corpus, args.ota_clone, args.map)
    return cmd_changes(args.corpus, args.ota_clone, args.map, args.vendor)


if __name__ == "__main__":
    sys.exit(main())
