"""Barcode scan links: the opt-in ScanChecker (with a fake HTTP session,
no network) and the 852 handler / pipeline pass that uses it."""

from __future__ import annotations

import requests
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import Namespace

from biblio_etl.datafields import f852, f856
from biblio_etl.pipeline import process_record
from biblio_etl.scans import ScanChecker

SDO = Namespace("https://schema.org/")
ITEM = URIRef("https://iisg.amsterdam/id/item/1233641")
UV = "https://access.iisg.amsterdam/universalviewer/#?manifest="


def link(handle: str) -> URIRef:
    return URIRef(f"{UV}https://hdl.handle.net/10622/{handle}?locatt=view:manifest")


class FakeResponse:
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code


class FakeSession:
    """Answers HEAD requests from a barcode -> status (or exception) table."""

    def __init__(self, answers: dict) -> None:
        self.answers = answers
        self.asked: list[str] = []

    def head(self, url, allow_redirects, timeout):
        assert allow_redirects
        barcode = url.split("/10622/")[1].split("?")[0]
        self.asked.append(barcode)
        answer = self.answers.get(barcode, 404)
        if isinstance(answer, Exception):
            raise answer
        return FakeResponse(answer)


def f852_field(*barcodes: str) -> dict:
    return {"@tag": "852", "marc:subfield": [{"@code": "j", "$text": "BG D31/409"}]
            + [{"@code": "p", "$text": b} for b in barcodes]}


def f856_field(handle: str) -> dict:
    return {"@tag": "856", "marc:subfield": {"@code": "u", "$text": f"https://hdl.handle.net/10622/{handle}"}}


def test_without_checker_nothing_is_linked():
    g = Graph()
    f852.process(ITEM, f852_field("N30051002319132"), g, scans=None)
    assert len(g) == 0


def test_scanned_barcode_gets_the_856_shaped_link():
    g = Graph()
    scans = ScanChecker(session=FakeSession({"N30051002319132": 200}))
    f852.process(ITEM, f852_field("N30051002319132"), g, scans=scans)
    assert list(g.objects(ITEM, SDO.contentUrl)) == [link("N30051002319132")]
    assert g.value(link("N30051002319132"), SDO.position) == Literal(1)


def test_unscanned_and_non_barcode_values_get_no_link():
    g = Graph()
    session = FakeSession({"N30051000000001": 404, "N10020737": 200})
    f852.process(ITEM, f852_field("N30051000000001", "N10020737", "8.74259028549286e+21"), g,
                 scans=ScanChecker(session=session))
    assert len(g) == 0
    # Older-series barcodes and mangled numbers are never asked about.
    assert session.asked == ["N30051000000001"]


def test_barcode_already_linked_from_856_is_not_duplicated_or_asked():
    g = Graph()
    session = FakeSession({"N30051001508412": 200})
    f856.process(ITEM, f856_field("N30051001508412"), g)
    f852.process(ITEM, f852_field("N30051001508412"), g, scans=ScanChecker(session=session))
    assert list(g.objects(ITEM, SDO.contentUrl)) == [link("N30051001508412")]
    assert session.asked == []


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
    session = FakeSession({"N30052": 200, "N30053": 200})
    process_record(record, g, ScanChecker(session=session))
    positions = {str(o).split("/10622/")[1].split("?")[0]: g.value(o, SDO.position).toPython()
                 for o in g.objects(ITEM, SDO.contentUrl)}
    assert positions == {"N30051": 1, "N30053": 2, "N30052": 3}
    assert session.asked == ["N30052"]


def test_pipeline_without_checker_makes_no_barcode_links():
    record = {"header": {"identifier": "oai:socialhistoryservices.org:1233641"},
              "metadata": {"marc:record": {"marc:datafield": [f852_field("N30051002319132")]}}}
    g = Graph()
    process_record(record, g)
    assert list(g.objects(ITEM, SDO.contentUrl)) == []


def test_cache_is_read_and_appended(tmp_path):
    cache = tmp_path / "scans.tsv"
    cache.write_text("N30051\t200\nN30052\t404\n", encoding="utf-8")
    session = FakeSession({"N30053": 200})
    scans = ScanChecker(cache, session=session)
    assert scans.has_scan("N30051") and not scans.has_scan("N30052") and scans.has_scan("N30053")
    assert scans.has_scan("N30053")
    assert session.asked == ["N30053"]
    assert cache.read_text(encoding="utf-8") == "N30051\t200\nN30052\t404\nN30053\t200\n"


def test_failed_checks_count_as_unscanned_and_are_not_cached(tmp_path):
    cache = tmp_path / "scans.tsv"
    session = FakeSession({"N30051": 503, "N30052": requests.ConnectionError("down")})
    scans = ScanChecker(cache, session=session)
    assert not scans.has_scan("N30051") and not scans.has_scan("N30052")
    assert not scans.has_scan("N30051")
    assert session.asked == ["N30051", "N30052", "N30051"]  # asked again, not cached
    assert not cache.exists()
