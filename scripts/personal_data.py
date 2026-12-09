# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Keeps individuals out of the language the index ships.

Contracts name people: a signatory, an employee bound by a covenant, an officer in a notice
clause. Company names identify the documents read and stay. A person's name adds nothing to a
market read, so no exemplar that names one is selected, and no exhibit title carries a
signature block. The builders call names_a_person() when choosing exemplars; harvest_edgar
calls strip_signature() on titles; tests/test_data.py holds the shipped data to both.

This is a pattern check, not name recognition: it catches a courtesy title before a name, a
signature mark, a signature block, a US phone number and a US social security number. A bare
"Jane Smith" with none of those passes, so a new corpus still needs a read of its exemplars.
"""
import re

_PERSON = re.compile(
    r"\b(?:Mr|Ms|Mrs|Miss|Dr|Prof)\.? [A-Z][a-z]+"          # courtesy title and a name
    r"|/s/"                                                  # conformed signature
    r"|\bBy:\s*(?:Name:|[A-Z])"                              # signature block
    r"|\bName:\s*[A-Z][a-z]+ [A-Z]"
    r"|(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"                       # US social security number
    r"|(?<!\d)(?:\+?1[-. ])?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}(?!\d)")   # US phone number

_SIGNATURE = re.compile(r"\s*(?:\bBy:|\bSignature:|/s/).*$", re.S)


def names_a_person(text):
    """True when the text carries one of the marks of a named individual."""
    return bool(_PERSON.search(text or ""))


def strip_signature(title):
    """An exhibit title with any signature block cut off its end."""
    if not title or not _SIGNATURE.search(title):
        return title
    return _SIGNATURE.sub("", title).rstrip(" .:*")
