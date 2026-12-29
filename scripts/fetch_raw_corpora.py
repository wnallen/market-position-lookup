#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Fetch the published expert corpora for a from-source rebuild, and hold each to its pin.

data/raw-corpora.yaml names each corpus's repository, file, pinned commit and the SHA-256 the
download must have. This fetches each archive through GitHub's raw route, refuses one whose
hash is not the pinned one, unpacks it, and prints the environment variables the rebuild
reads (MPL_CNLI_DIR, MPL_CUAD_JSON, MPL_MAUD_CSV).

    python3 scripts/fetch_raw_corpora.py --dir DIR                 # strict: every corpus pinned and matching
    python3 scripts/fetch_raw_corpora.py --dir DIR --github-env    # also append the variables to $GITHUB_ENV
    python3 scripts/fetch_raw_corpora.py --dir DIR --report        # print commit and hash of what is upstream
                                                                   # now, pinned or not; never exits 0 on a
                                                                   # mismatch, never writes the pins

Pins are written by a person, from a --report run they have looked at. Standard library and
PyYAML only. The archives are third parties' data: they are unpacked, never executed, and a
member whose path would leave the target directory is refused.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PINS = os.path.join(ROOT, "data", "raw-corpora.yaml")
UA = "market-position-lookup-rebuild-check"
MAX_UNPACKED = 2 * 1024 ** 3   # the largest corpus unpacks to a small fraction of this


RETRY_STATUS = {429, 500, 502, 503, 504}
RETRY_WAITS = (5, 20, 60)      # seconds before the second, third and fourth attempt


MAX_DOWNLOAD = 1024 ** 3       # the largest archive fetched is a small fraction of this


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    """GitHub redirects a raw file to another of its hosts; nothing is followed off https."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise urllib.error.URLError(f"redirect off https refused: {newurl[:80]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(url, accept=None, waits=RETRY_WAITS, sleep=time.sleep):
    """The body at `url`. A host that is busy or unreachable is tried again after each wait;
    any other error (a 404, a refused request) is raised at once."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
    for wait in (*waits, None):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                body = r.read(MAX_DOWNLOAD + 1)
            if len(body) > MAX_DOWNLOAD:       # held to its hash below, but not held in memory without end
                raise SystemExit(f"FATAL: more than {MAX_DOWNLOAD} bytes at {url}")
            return body
        except urllib.error.HTTPError as e:
            if wait is None or e.code not in RETRY_STATUS:
                raise
            why = f"HTTP {e.code}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if wait is None:
                raise
            why = str(getattr(e, "reason", e))
        print(f"retrying in {wait}s ({why}): {url}", file=sys.stderr)
        sleep(wait)


def head_commit(repo, ref):
    """The commit a branch points at now, or None if the API will not say."""
    try:
        return json.loads(get(f"https://api.github.com/repos/{repo}/commits/{ref}",
                              "application/vnd.github+json"))["sha"]
    except Exception:       # noqa: BLE001 - reported as unknown, the hash still decides
        return None


def unpack(archive, dest):
    with zipfile.ZipFile(archive) as z:
        base = os.path.realpath(dest)
        if sum(m.file_size for m in z.infolist()) > MAX_UNPACKED:
            raise SystemExit(f"FATAL: {archive}: unpacks to more than {MAX_UNPACKED} bytes")
        for m in z.infolist():
            target = os.path.realpath(os.path.join(dest, m.filename))
            if target != base and not target.startswith(base + os.sep):
                raise SystemExit(f"FATAL: {archive}: member {m.filename!r} leaves the target directory")
        z.extractall(dest)


def find(dest, member):
    want = member.replace("/", os.sep)
    hits = sorted(os.path.join(d, f) for d, _, fs in os.walk(dest) for f in fs
                  if os.path.join(d, f).endswith(os.sep + want))
    if not hits:
        raise SystemExit(f"FATAL: {member} not found under {dest}")
    return hits[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", required=True)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--github-env", action="store_true")
    args = ap.parse_args()
    urllib.request.install_opener(urllib.request.build_opener(_HttpsOnly))      # for every urlopen below
    with open(PINS, encoding="utf-8") as fh:
        corpora = yaml.safe_load(fh)["corpora"]
    os.makedirs(args.dir, exist_ok=True)
    env, bad = {}, []
    for name, c in corpora.items():
        # the name becomes a file name here and `env` a line of $GITHUB_ENV: each a plain word
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(name)) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", str(c.get("env"))):
            raise SystemExit(f"FATAL: {str(name)[:40]!r}: a corpus name is lower-case words joined by hyphens "
                             "and its env an upper-case variable name")
        for key in ("repository", "ref", "path"):
            if not re.fullmatch(r"[A-Za-z0-9_.\-/]+", str(c[key])) or ".." in str(c[key]):
                raise SystemExit(f"FATAL: {name}.{key} is not a plain path")
        if c.get("commit") and not re.fullmatch(r"[0-9a-f]{40}", c["commit"]):
            raise SystemExit(f"FATAL: {name}.commit is not a full commit id")
        at = c.get("commit") or c["ref"]
        url = f"https://raw.githubusercontent.com/{c['repository']}/{at}/{c['path']}"
        raw = get(url)
        digest = hashlib.sha256(raw).hexdigest()
        line = f"{name}: {len(raw)} bytes  sha256 {digest}"
        if args.report:
            line += f"  commit now at {c['ref']}: {head_commit(c['repository'], c['ref']) or 'unknown'}"
        if not c.get("sha256") or not c.get("commit"):
            line += "  UNPINNED"
            bad.append(name)
        elif digest != c["sha256"]:
            line += f"  MISMATCH (pinned {c['sha256']})"
            bad.append(name)
        print(line, flush=True)
        if name in bad:      # reported above; never written or unpacked, in either mode
            continue
        archive = os.path.join(args.dir, name + ".zip")
        with open(archive, "wb") as fh:
            fh.write(raw)
        dest = os.path.join(args.dir, name)
        unpack(archive, dest)
        member = find(dest, c["member"])
        env[c["env"]] = os.path.dirname(member) if c["use"] == "directory" else member
    for k, v in env.items():
        print(f"{k}={v}")
    for k, v in env.items():
        # a line break in a value would be a second variable of the workflow's choosing by the archive
        if not str(v).isprintable():
            raise SystemExit(f"FATAL: {k}: a path inside the archive holds a character that is not printable")
    if args.github_env and os.environ.get("GITHUB_ENV") and not bad:
        with open(os.environ["GITHUB_ENV"], "a") as fh:
            fh.writelines(f"{k}={v}\n" for k, v in env.items())
    if bad:
        sys.exit(f"NOT PINNED OR NOT MATCHING: {', '.join(bad)}. Nothing from them was "
                 f"{'used' if not args.report else 'pinned'}; see data/raw-corpora.yaml.")


if __name__ == "__main__":
    main()
