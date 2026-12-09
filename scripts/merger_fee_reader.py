#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Pattern reader for the money terms of a public-target merger agreement that MAUD does not
label: the target's termination fee, a reverse termination fee payable by the buyer, a
go-shop period, and the equity value the fee can be measured against (cash price per share
times the shares the capitalisation representation says are outstanding).

Regular expressions, not a model and not an annotator, and with no expert labels to be checked
against. Every figure it returns comes with the wording it was read from, so each can be
audited against the filed text.

Standard library only.
"""
import re

_Q = "[\"“”‘’'`]"
_MONEY = r"\$\s?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:\s?(million|billion))?"


def _amount(m_num, m_scale):
    v = float(m_num.replace(",", ""))
    if m_scale:
        v *= 1e6 if m_scale.lower() == "million" else 1e9
    return v


_COMPANY_FEE = r"(?:Company |Target |Seller )?Termination Fee|Company Break-?\s?Up Fee|Break-?\s?Up Fee|Termination Payment"
_REVERSE_FEE = (r"(?:Parent|Buyer|Purchaser|Acquiror|Acquirer|Reverse|Regulatory|Financing|Antitrust)"
                r"(?: Regulatory| Reverse| Antitrust| Financing)? (?:Termination|Break-?\s?Up) Fee|Reverse Termination Fee")


def _fee(text, term):
    """(amount, quote) for a defined fee: '$X (the "Term")' or '"Term" means ... $X'."""
    pats = [
        _MONEY + r"[^.;()]{0,80}\((?:such amount, )?(?:the |as applicable, the )?" + _Q + r"(?:" + term + r")" + _Q,
        _Q + r"(?:" + term + r")" + _Q + r"\s+(?:shall mean|means|shall be)[^.;]{0,160}?" + _MONEY,
    ]
    for p in pats:
        m = re.search(p, text)
        if m:
            amt = _amount(m.group(1), m.group(2))
            if amt >= 1e5:
                lo = max(0, m.start() - 60)
                return amt, re.sub(r"\s+", " ", text[lo:m.end() + 40]).strip()
    return None, None


def company_fee(text):
    # the buyer's fee is named with a party prefix; strip those matches by trying the target's
    # terms in order of specificity
    for term in (r"Company Termination Fee", r"Company Break-?\s?Up Fee", r"Target Termination Fee",
                 r"Termination Fee", r"Break-?\s?Up Fee"):
        amt, q = _fee(text, term)
        if amt:
            return amt, q
    return None, None


def reverse_fee(text):
    """(present, amount, quote): a fee the buyer pays the target if the deal fails."""
    amt, q = _fee(text, _REVERSE_FEE)
    present = bool(re.search(_Q + r"(?:" + _REVERSE_FEE + r")" + _Q, text))
    return present, amt, q


_GO_SHOP = re.compile(r"\bgo-?\s?shop\b|" + _Q + r"(?:No-?Shop Period Start Date|Solicitation Period End (?:Date|Time)|"
                      r"Excluded Party|Exempted Person)" + _Q, re.I)


def go_shop(text):
    m = _GO_SHOP.search(text)
    if not m:
        return False, None
    return True, re.sub(r"\s+", " ", text[max(0, m.start() - 80):m.end() + 120]).strip()


_PRICE = re.compile(
    r"(?:right to receive|converted into)[^.;]{0,200}?" + _MONEY + r"(?: per share)?[^.;]{0,60}?in cash", re.I)
_SHARES = re.compile(
    r"(\d{1,3}(?:,\d{3}){1,3})\s+(?:shares of )?(?:Company |Class A |Common )?(?:Common Stock|Common Shares|Shares|Ordinary Shares)"
    r"[^.;]{0,80}?(?:were|are) issued and outstanding", re.I)


def equity_value(text):
    """(value, price, shares, quotes) for an all-cash deal, else Nones. Options and other
    dilutive securities are left out, so the value is a little low and a fee share a little
    high."""
    p = _PRICE.search(text)
    # the first statements of shares outstanding sit together in the capitalisation
    # representation; a round million is the authorised number restated, and of the classes
    # listed the largest is the one the price is paid for
    cands = [m for m in _SHARES.finditer(text) if int(m.group(1).replace(",", "")) % 1000000]
    cands = [m for m in cands if m.start() - cands[0].start() < 1500][:4]
    if not (p and cands) or p.group(2):
        return None, None, None, None
    s = max(cands, key=lambda m: int(m.group(1).replace(",", "")))
    price = float(p.group(1).replace(",", ""))
    shares = int(s.group(1).replace(",", ""))
    if not (0.05 <= price <= 5000 and shares >= 100000):
        return None, None, None, None
    quotes = [re.sub(r"\s+", " ", text[m.start():m.end()]).strip() for m in (p, s)]
    return price * shares, price, shares, quotes


def read(text):
    fee, fee_q = company_fee(text)
    rev, rev_amt, rev_q = reverse_fee(text)
    gs, gs_q = go_shop(text)
    ev, price, shares, ev_q = equity_value(text)
    return {"company-fee": fee, "company-fee-quote": fee_q,
            "reverse-fee": rev, "reverse-fee-amount": rev_amt, "reverse-fee-quote": rev_q,
            "go-shop": gs, "go-shop-quote": gs_q,
            "equity-value": ev, "price-per-share": price, "shares-outstanding": shares,
            "equity-value-quotes": ev_q,
            "fee-share": round(fee / ev, 4) if fee and ev else None}
