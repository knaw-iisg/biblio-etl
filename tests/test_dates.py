"""Year ranges in MARC 260 $c ("1914-18") are not year-months. Typing them
as xsd:gYearMonth made Jena riot reject or misread 1,472 values in a full
harvest (see the commit and issue for this change)."""

from __future__ import annotations

import pytest
from rdflib import XSD, Graph, Literal, URIRef
from rdflib.namespace import Namespace

from biblio_etl import nde_ap
from biblio_etl.context import parse_year_range, try_literal
from biblio_etl.datafields import f260

SDO = Namespace("https://schema.org/")
IISGV = Namespace("https://iisg.amsterdam/vocab/")
ITEM = URIRef("https://iisg.amsterdam/id/item/1")
DATE_TYPES = [XSD.date, XSD.gYearMonth, XSD.gYear, XSD.string]


@pytest.mark.parametrize("text, expected", [
    ("1914-18", (1914, 1918)),
    ("1914-1918", (1914, 1918)),
    ("1918-19", (1918, 1919)),
    ("1899-03", (1899, 1903)),   # crosses a century
    ("1901-02", (1901, 1902)),   # looked like a valid February
    ("1892-19", (1892, None)),   # unfinished: "1892-19.."
    ("1987-81", (1987, None)),   # end before start
    ("1915-70", (1915, None)),   # implausibly long
    ("1914", None),
    ("1994-05-12", None),
    ("[ca. 1900]", None),
])
def test_parse_year_range(text, expected):
    assert parse_year_range(text) == expected


@pytest.mark.parametrize("text, datatype", [
    ("1994-05", XSD.gYearMonth),
    ("1994-05-12", XSD.date),
    ("1994", XSD.gYear),
    ("1914-18", None),      # month 18
    ("1994-13", None),
    ("1994-00", None),
    ("1994-02-30", None),   # no such day
    ("0000", None),
])
def test_try_literal_checks_values_not_just_shape(text, datatype):
    assert try_literal(text, DATE_TYPES).datatype == datatype


def _dates(c: str) -> tuple[set, set]:
    g = Graph()
    f260.process(ITEM, {"marc:subfield": [{"@code": "c", "$text": c}]}, g)
    nde_ap.enrich(ITEM, {}, g)
    return set(g.objects(ITEM, IISGV.dateOfPublication)), set(g.objects(ITEM, SDO.datePublished))


@pytest.mark.parametrize("c, publication, published", [
    ("1914-18.", "1914-1918", "1914"),
    ("1901-02.", "1901-1902", "1901"),
    ("1899-03", "1899-1903", "1899"),
    ("1892-19.", "1892-19", "1892"),   # kept as catalogued
    ("1987-81", "1987-81", "1987"),
])
def test_year_range_becomes_text_range_and_start_year(c, publication, published):
    of_publication, date_published = _dates(c)
    assert of_publication == {Literal(publication)}
    assert date_published == {Literal(published, datatype=XSD.gYear)}


def test_single_year_unchanged():
    of_publication, date_published = _dates("1989.")
    assert of_publication == {Literal("1989", datatype=XSD.gYear)}
    assert date_published == {Literal("1989", datatype=XSD.gYear)}


def test_no_gyearmonth_from_a_range():
    of_publication, date_published = _dates("1914-18.")
    assert all(getattr(v, "datatype", None) != XSD.gYearMonth for v in of_publication | date_published)
