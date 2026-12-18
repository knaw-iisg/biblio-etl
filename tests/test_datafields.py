"""Unit tests for a handful of individual datafield handlers, using small
hand-built MARC subfield snippets (independent of the OAI fixtures)."""

from __future__ import annotations

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import Namespace

from biblio_etl.datafields import f035, f044, f100, f111, f245, f260, f542, f856, f902

SDO = Namespace("https://schema.org/")
IISGV = Namespace("https://iisg.amsterdam/vocab/")
OWL = Namespace("http://www.w3.org/2002/07/owl#")
PERSON = Namespace("https://iisg.amsterdam/authority/person/")
EVENT = Namespace("https://iisg.amsterdam/authority/event/")

ITEM = URIRef("https://iisg.amsterdam/id/item/1")


def test_f044_country():
    g = Graph()
    datafield = {"marc:subfield": {"@code": "a", "$text": "Turkey"}}
    f044.process(ITEM, datafield, g)
    assert (ITEM, IISGV.country, Literal("Turkey")) in g


def test_f035_oclc_sameas():
    g = Graph()
    datafield = {"marc:subfield": [
        {"@code": "a", "$text": "(IISG)IISGb10691325"},
        {"@code": "a", "$text": "(OCoLC)81515467"},
    ]}
    f035.process(ITEM, datafield, g)
    assert (ITEM, OWL.sameAs, URIRef("http://www.worldcat.org/oclc/81515467")) in g


def test_f245_title_with_subtitle():
    g = Graph()
    datafield = {"marc:subfield": [
        {"@code": "a", "$text": "Sanayi ve üniversite :"},
        {"@code": "b", "$text": "haberleşme ve işbirliğinin yeni şekilleri /"},
        {"@code": "c", "$text": "DPT Sosyal Planlama Başkanliği."},
    ]}
    f245.process(ITEM, datafield, g)
    names = list(g.objects(ITEM, SDO.name))
    assert len(names) == 1
    assert str(names[0]) == "Sanayi ve üniversite : haberleşme ve işbirliğinin yeni şekilleri /"


def test_f100_creator_with_relator():
    g = Graph()
    datafield = {"marc:subfield": [
        {"@code": "0", "$text": "(NL-AMISG)176035"},
        {"@code": "a", "$text": "Kulin, Nikolaj Ernestovič"},
        {"@code": "e", "$text": "editor."},
    ]}
    f100.process(ITEM, datafield, g)
    person = PERSON["176035"]
    assert (ITEM, SDO.creator, person) in g
    assert (person, SDO.name, Literal("Kulin, Nikolaj Ernestovič")) in g
    relator_edt = URIRef("http://id.loc.gov/vocabulary/relators/edt")
    assert (ITEM, relator_edt, person) in g


def test_f260_publication():
    g = Graph()
    datafield = {"marc:subfield": [
        {"@code": "a", "$text": "Ankara :"},
        {"@code": "b", "$text": "DPT,"},
        {"@code": "c", "$text": "1989."},
    ]}
    f260.process(ITEM, datafield, g)
    assert (ITEM, IISGV.placeOfPublication, Literal("Ankara")) in g
    assert (ITEM, IISGV.publisher, Literal("DPT")) in g
    dates = {str(o) for o in g.objects(ITEM, IISGV.dateOfPublication)}
    assert "1989" in dates


def test_f245_falls_back_to_untagged_on_invalid_lang():
    """Defense-in-depth regression test: even if an invalid BCP47 tag ever
    reaches a datafield handler (language.py validates before returning
    one, but this is the independent second line of defense that actually
    stopped a full-harvest crash), the handler must fall back to an
    untagged literal instead of raising."""
    g = Graph()
    datafield = {"marc:subfield": {"@code": "a", "$text": "Some title"}}
    f245.process(ITEM, datafield, g, lang="not a real tag")
    names = list(g.objects(ITEM, SDO.name))
    assert names == [Literal("Some title")]


def test_f902_handle_url():
    g = Graph()
    datafield = {"marc:subfield": {"@code": "a", "$text": "10622\\615E1D29-8D79-4B1D-AF85-56814F99937B"}}
    f902.process(ITEM, datafield, g)
    values = list(g.objects(ITEM, IISGV.nativeViewer))
    assert len(values) == 1
    assert str(values[0]) == "http://hdl.handle.net/10622/615E1D29-8D79-4B1D-AF85-56814F99937B"


def test_f856_iiif_viewer_link():
    g = Graph()
    datafield = {"@ind1": "4", "@ind2": "0", "marc:subfield": {
        "@code": "u", "$text": "https://hdl.handle.net/10622/N30051001508412"}}
    f856.process(ITEM, datafield, g)
    assert list(g.objects(ITEM, SDO.contentUrl)) == [URIRef(
        "https://access.iisg.amsterdam/universalviewer/#?manifest="
        "https://hdl.handle.net/10622/N30051001508412?locatt=view:manifest")]


def test_f856_numbers_links_in_record_order():
    g = Graph()
    for handle in ("N10227379", "N465786345783587346875", "N10227379", "N45634785634875"):
        f856.process(ITEM, {"marc:subfield": {"@code": "u", "$text": f"https://hdl.handle.net/10622/{handle}"}}, g)
    positions = {str(link).split("/10622/")[1].split("?")[0]: g.value(link, SDO.position).toPython()
                 for link in g.objects(ITEM, SDO.contentUrl)}
    assert positions == {"N10227379": 1, "N465786345783587346875": 2, "N45634785634875": 3}


def test_f856_ignores_non_iisg_urls():
    g = Graph()
    datafield = {"marc:subfield": {"@code": "u", "$text": "https://example.org/ebook.pdf"}}
    f856.process(ITEM, datafield, g)
    assert len(g) == 0


def test_f542_access_level():
    g = Graph()
    datafield = {"marc:subfield": {"@code": "m", "$text": "pictoright"}}
    f542.process(ITEM, datafield, g)
    assert (ITEM, IISGV.accessLevel, URIRef("https://iisg.amsterdam/vocab/accessLevel/pictoright")) in g


def test_f111_event_recorded_at():
    # The publication is recorded at the event (sdo:recordedAt). Its inverse,
    # sdo:recordedIn, goes from the event to the work and must not be used here.
    g = Graph()
    datafield = {"marc:subfield": [
        {"@code": "0", "$text": "(NL-AMISG)459726"},
        {"@code": "a", "$text": "Communist Party of Great Britain"},
    ]}
    f111.process(ITEM, datafield, g)
    event = EVENT["459726"]
    assert (ITEM, SDO.recordedAt, event) in g
    assert (event, SDO.name, Literal("Communist Party of Great Britain")) in g
    assert not list(g.triples((None, SDO.recordedIn, None)))
