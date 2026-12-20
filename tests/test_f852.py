"""852 $p barcode -> IIIF viewer link: the handler and its pipeline pass."""

from __future__ import annotations

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import Namespace

from biblio_etl.datafields import f852, f856
from biblio_etl.pipeline import process_record

SDO = Namespace("https://schema.org/")
ITEM = URIRef("https://iisg.amsterdam/id/item/1233641")
UV = "https://access.iisg.amsterdam/universalviewer/#?manifest="


def link(handle: str) -> URIRef:
    return URIRef(f"{UV}https://hdl.handle.net/10622/{handle}?locatt=view:manifest")


def f852_field(*barcodes: str) -> dict:
    return {"@tag": "852", "marc:subfield": [{"@code": "j", "$text": "BG D31/409"}]
            + [{"@code": "p", "$text": b} for b in barcodes]}


def f856_field(handle: str) -> dict:
    return {"@tag": "856", "marc:subfield": {"@code": "u", "$text": f"https://hdl.handle.net/10622/{handle}"}}


def positions(g: Graph) -> dict:
    return {str(o).split("/10622/")[1].split("?")[0]: g.value(o, SDO.position).toPython()
            for o in g.objects(ITEM, SDO.contentUrl)}


def test_current_series_barcode_gets_the_856_shaped_link():
    g = Graph()
    f852.process(ITEM, f852_field("N30051002319132"), g)
    assert list(g.objects(ITEM, SDO.contentUrl)) == [link("N30051002319132")]
    assert g.value(link("N30051002319132"), SDO.position) == Literal(1)


def test_older_series_and_non_barcode_values_get_no_link():
    g = Graph()
    f852.process(ITEM, f852_field("N10020737", "8.74259028549286e+21", " "), g)
    assert len(g) == 0


def test_barcode_already_linked_from_856_is_not_duplicated():
    g = Graph()
    f856.process(ITEM, f856_field("N30051001508412"), g)
    f852.process(ITEM, f852_field("N30051001508412"), g)
    assert list(g.objects(ITEM, SDO.contentUrl)) == [link("N30051001508412")]


def test_several_barcodes_are_numbered_in_record_order():
    g = Graph()
    f852.process(ITEM, f852_field("N30051002311840"), g)
    f852.process(ITEM, f852_field("N30051002311949", "N30051002311782"), g)
    assert positions(g) == {"N30051002311840": 1, "N30051002311949": 2, "N30051002311782": 3}


def test_pipeline_puts_856_links_first_whatever_the_field_order():
    record = {
        "header": {"identifier": "oai:socialhistoryservices.org:1233641"},
        "metadata": {"marc:record": {"marc:datafield": [
            f852_field("N30052", "N30053"),  # 852 before 856 in the record
            f856_field("N30051"),
            f856_field("N30053"),
        ]}},
    }
    g = Graph()
    process_record(record, g)
    assert positions(g) == {"N30051": 1, "N30053": 2, "N30052": 3}
