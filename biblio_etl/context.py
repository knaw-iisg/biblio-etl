"""Small shared utilities used across the ``datafields`` handlers: normalizing
MARC subfield shapes, extracting IISG authority ids, minting safe IRIs, and
coercing text into typed RDF literals."""

from __future__ import annotations

import datetime
import re
from typing import Any
from urllib.parse import quote, urlparse

from rdflib import XSD, Literal

PAREN_RE = re.compile(r"\([^()]*\)")

_DATATYPE_PATTERNS = {
    XSD.date: re.compile(r"^-?\d{4}-\d{2}-\d{2}$"),
    XSD.gYearMonth: re.compile(r"^-?\d{4}-\d{2}$"),
    XSD.gYear: re.compile(r"^-?\d{4}$"),
    XSD.integer: re.compile(r"^-?\d+$"),
}


def as_array(value: Any) -> list:
    """MARC subfields/datafields are a single dict when there's exactly one,
    or a list when there are several -- this normalizes both to a list."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def get_code(subfield: dict) -> str | None:
    return subfield.get("@code")


def get_text(subfield: dict) -> str | None:
    text = subfield.get("$text")
    if text is None:
        return None
    return str(text)


def find_subfields(subfields: list[dict], code: str) -> list[dict]:
    return [s for s in subfields if get_code(s) == code]


def text_content(value) -> str | None:
    """Get an XML element's text content from either xmltodict shape: a
    dict with ``"$text"`` (when the element has attributes) or a plain
    string (when it has none). MARC's ``<leader>`` element never carries
    attributes, so it collapses to a bare string rather than
    ``{"$text": ...}`` -- unlike controlfield/datafield/subfield, which
    always have `@tag`/`@code` and so are always dicts. Confirmed the hard
    way: the repo's own static fixtures (inherited pre-converted, not
    produced by this repo's own harvest.py) always used the dict shape,
    which silently hid this for every leader-derived triple until checked
    against real harvest.py output.
    """
    if isinstance(value, dict):
        text = value.get("$text")
        return str(text) if text is not None else None
    if isinstance(value, str):
        return value
    return None


def strip_parens(text: str) -> str:
    """Strip bracketed authority-source markers such as ``(NL-AMISG)`` from
    an identifier, e.g. ``(NL-AMISG)176035`` -> ``176035``."""
    return PAREN_RE.sub("", text)


def nl_amisg_id(text: str | None) -> str | None:
    """If ``text`` is an IISG-local authority reference (``(NL-AMISG)...`` or
    the ``(NL-AmISG)`` casing variant also seen in the source data), return
    the bare identifier; otherwise ``None``."""
    if not text:
        return None
    if text.startswith("(NL-AMISG)") or text.startswith("(NL-AmISG)"):
        stripped = strip_parens(text)
        return stripped or None
    return None


def replace_first(text: str, old: str, new: str = "") -> str:
    """Replace only the first occurrence of ``old`` (unlike ``str.replace``,
    which replaces all occurrences unless ``count`` is given explicitly)."""
    return text.replace(old, new, 1)


def mint_id(local_id: str) -> str:
    """Percent-encode characters that aren't valid in an IRI path segment,
    so an extracted identifier is safe to use as the local part of a minted
    IRI even when the source MARC data is messy (stray parentheses, spaces,
    slashes, ...)."""
    return quote(local_id, safe="")


def lang_literal(text: str, lang: str | None) -> Literal:
    """``Literal(text, lang=lang)`` if ``lang`` is a valid BCP47 tag, else
    a plain untagged literal. ``language.language_code_from_008`` already
    validates before returning a tag, but this is a second, independent
    line of defense at the actual point of failure: two different
    malformed-008 patterns each took down a several-hundred-thousand-
    record-in full harvest by reaching rdflib's BCP47 validation as an
    invalid tag (which raises rather than being skipped) before that
    validation existed. An untagged literal is always a safe fallback --
    never worth crashing a multi-hour run over one bad record's language
    code."""
    if lang:
        try:
            return Literal(text, lang=lang)
        except ValueError:
            pass
    return Literal(text)


def try_literal(text: str | None, datatypes: list) -> Literal | None:
    """Port of RATT's ``tryLiteral``: try each datatype in order (by
    lexical-form pattern, e.g. ``YYYY-MM-DD`` for ``xsd:date``) and return
    the value typed as the first one that matches; falls back to a plain
    ``xsd:string`` literal if ``XSD.string`` is in ``datatypes`` and nothing
    more specific matched, otherwise ``None``."""
    if not text:
        return None
    for dt in datatypes:
        if dt == XSD.string:
            return Literal(text)
        pattern = _DATATYPE_PATTERNS.get(dt)
        if pattern is not None and pattern.match(text) and _is_valid_value(dt, text):
            return Literal(text, datatype=dt)
    return None


def _is_valid_value(dt, text: str) -> bool:
    """The pattern only checks the shape; this checks the value is real, so
    e.g. ``1914-18`` (a year range) never becomes a ``gYearMonth`` "month 18"
    and ``1994-02-30`` never becomes an ``xsd:date``. Invalid typed literals
    make strict RDF validators (Jena riot) reject or warn on the output."""
    parts = text.lstrip("-").split("-")
    try:
        if dt == XSD.date:
            year, month, day = (int(x) for x in parts)
            datetime.date(year if year else 2000, month, day)  # raises if impossible
            return year != 0
        if dt == XSD.gYearMonth:
            year, month = (int(x) for x in parts)
            return year != 0 and 1 <= month <= 12
        if dt == XSD.gYear:
            return int(parts[0]) != 0
    except ValueError:
        return False
    return True


_YEAR_RANGE_RE = re.compile(r"^(\d{4})-(\d{2}|\d{4})$")


def parse_year_range(text: str | None) -> tuple[int, int | None] | None:
    """Read a publication-year range as catalogued in MARC 260 $c:
    ``1914-18`` or ``1914-1918``. Returns ``(start, end)``; ``end`` is None
    when it can't be read with confidence (then only the start is reliable):
    an end that reads backwards into an unfinished year (``1892-19`` =
    "1892-19.."), an end before the start (``1987-81``), or a span of more
    than 50 years (``1915-70``). Returns None if the text isn't a range.

    A two-digit end takes the start's century, or the next one if that would
    come before the start: ``1899-03`` is 1899-1903."""
    m = _YEAR_RANGE_RE.match(text or "")
    if not m:
        return None
    start, tail = int(m.group(1)), m.group(2)
    if len(tail) == 4:
        end = int(tail)
        return (start, end if start <= end <= start + 50 else None)
    century = start // 100
    end = century * 100 + int(tail)
    if end < start:
        if int(tail) == century + 1:  # e.g. 1892-19: "1892-19..", not 1892-1919
            return (start, None)
        end += 100
    return (start, end if end - start <= 50 else None)


def is_valid_authority_id(candidate: str | None) -> bool:
    """Sanity-check that an extracted identifier is safe to mint an IRI
    from: it must parse as a valid URL either as-is, or once appended to a
    throwaway ``https://`` base (the base itself is irrelevant -- this is
    purely a well-formedness probe, not a real namespace choice)."""
    if not candidate:
        return False
    url = candidate if candidate.startswith("https") else f"https://iisg.amsterdam/{candidate}"
    parsed = urlparse(url)
    return bool(parsed.scheme and parsed.netloc)
