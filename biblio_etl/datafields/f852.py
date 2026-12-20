"""MARC datafield 852 ($p barcode) -> ``sdo:contentUrl``, for digitised
items whose scan is keyed on the barcode but that have no 856 link to it
(most posters and drawings).

The link has exactly the shape ``f856`` emits, including ``sdo:position``.
The pipeline runs this after every other datafield, so an item's 856 links
keep positions 1, 2, ... in catalogue order, a barcode an 856 already links
to isn't linked twice, and any further barcode links follow on.

Whether a barcode has a scan isn't recorded in the MARC, so this needs a
``ScanChecker`` (``biblio_etl/scans.py``) and does nothing without one.
"""

from __future__ import annotations

from rdflib import Graph, URIRef

from ..context import as_array, get_code, get_text
from ..scans import ScanChecker
from .f856 import add_viewer_link, viewer_link
from ..prefixes import SDO


def process(item: URIRef, datafield: dict, g: Graph, *, scans: ScanChecker | None) -> None:
    if scans is None:
        return
    for sub in as_array(datafield.get("marc:subfield")):
        if get_code(sub) != "p":
            continue
        barcode = (get_text(sub) or "").strip()
        if not barcode or (item, SDO.contentUrl, viewer_link(barcode)) in g:
            continue  # already linked from 856: no request needed
        if scans.has_scan(barcode):
            add_viewer_link(item, barcode, g)
