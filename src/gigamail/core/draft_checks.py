"""Checks on a mail an agent wrote, for the human who approves it.

Trade-neutral and without a model: the same text gives the same answer.
A check never blocks: it gives a line shown next to the mail, and the
human decides.

Figures without a source: an agent asked for a price, a size or a rate
that it was never given tends to write a plausible one. A figure in the
mail (an amount of money, an area, a percentage) is "sourced" when the
same number is written anywhere in the texts the mail could be written
from: the mail being answered and its conversation, the identity, the
user's documents, what the user typed. The comparison is on the number
alone ("1.450" and "1,450 EUR" are the same number), so a unit
written differently in the source is not a difference.
"""
import re
from typing import Iterable, List, Optional, Set

# 14.500 | 14,500 | 14 500 | 1.250,50 | 64 | 64,5
_NUMBER = r"\d{1,3}(?:[.,\u00a0\u202f '’]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d+)?"
_MONEY = r"€|\$|£|¥|EUR|USD|GBP|CHF|euros?|dollar[is]?|元|人民币"
_AREA = r"m²|m2|mq|sqm|sq\.?\s?m\b|metri quadr[ia]|square met(?:er|re)s?|平方米|㎡"
_FIGURE = re.compile(
    rf"(?:(?:{_MONEY})\s?(?P<a>{_NUMBER}))"
    rf"|(?:(?P<b>{_NUMBER})\s?(?:{_MONEY}|{_AREA}|%))",
    re.IGNORECASE)
_ANY_NUMBER = re.compile(_NUMBER)

MAX_SHOWN = 6


def number_of(text: str) -> Optional[float]:
    """The value of a number as people write it in Italian or English.
    A separator followed by exactly three digits groups thousands; a last
    one followed by one or two digits is the decimal point."""
    s = re.sub(r"[\u00a0\u202f '’]", "", str(text or ""))
    if not re.fullmatch(r"\d[\d.,]*", s):
        return None
    m = re.search(r"[.,](\d+)$", s)
    decimals = ""
    if m and len(m.group(1)) != 3:
        decimals = m.group(1)
        s = s[:m.start()]
    whole = re.sub(r"[.,]", "", s)
    if not whole:
        return None
    try:
        return float(f"{whole}.{decimals}") if decimals else float(whole)
    except ValueError:
        return None


def figures(text: str) -> List[tuple]:
    """[(as written, value)] for each amount of money, area and percentage
    in `text`, in order, each value once."""
    out, seen = [], set()
    for m in _FIGURE.finditer(str(text or "")):
        value = number_of(m.group("a") or m.group("b"))
        if value is None or value in seen:
            continue
        seen.add(value)
        out.append((" ".join(m.group(0).split()), value))
    return out


def numbers_in(texts: Iterable[str]) -> Set[float]:
    """Every number written in the sources, by value."""
    out: Set[float] = set()
    for text in texts:
        for m in _ANY_NUMBER.finditer(str(text or "")):
            value = number_of(m.group(0))
            if value is not None:
                out.add(value)
    return out


def unsourced_figures(draft: str, sources: Iterable[str]) -> List[str]:
    """The figures of `draft`, as written, that no source carries."""
    found = figures(draft)
    if not found:
        return []
    known = numbers_in(sources)
    return [shown for shown, value in found if value not in known]


def figures_warning(draft: str, sources: Iterable[str], lang: str = "it") -> str:
    """The line for the human, or "" when every figure has a source."""
    missing = unsourced_figures(draft, sources)
    if not missing:
        return ""
    shown = ", ".join(missing[:MAX_SHOWN]) + (", …" if len(missing) > MAX_SHOWN else "")
    if lang == "it":
        return ("Cifre che non trovo nella mail a cui rispondi, nella tua identità "
                f"o nei tuoi documenti: {shown}. Controllale prima di approvare.")
    return ("Figures I cannot find in the mail you are answering, in your identity "
            f"or in your documents: {shown}. Check them before approving.")
