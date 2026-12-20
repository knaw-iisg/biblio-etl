"""MARC datafield 852 ($p barcode) -> ``sdo:contentUrl``, for digitised
items whose scan is keyed on the barcode but that have no 856 link to it
(most posters and drawings).

The link has exactly the shape ``f856`` emits, including ``sdo:position``.
The pipeline runs this after every other datafield, so an item's 856 links
keep positions 1, 2, ... in catalogue order, a barcode an 856 already links
to isn't linked twice, and any further barcode links follow on.

The MARC doesn't say which barcodes have been scanned, so this goes by the
barcode series. In a full harvest (2026-12-20), 272,969 of the 280,780
current-series barcodes (``N3005...``) that no 856 links to had a IIIF
manifest; the other 7,811 (2.8%) give a link that doesn't resolve. Of
older barcodes (``N1...``), 1 in 2,671 sampled had a scan, so they get no
link. Non-barcode values in $p (spreadsheet-mangled numbers such as
``8.74259028549286e+21``) are skipped too.
"""

from __future__ import annotations

import re

from rdflib import Graph, URIRef

from ..context import as_array, get_code, get_text
from .f856 import add_viewer_link

SCANNED_BARCODE_RE = re.compile(r"^N3005\d+$")


def process(item: URIRef, datafield: dict, g: Graph) -> None:
    for sub in as_array(datafield.get("marc:subfield")):
        if get_code(sub) != "p":
            continue
        barcode = (get_text(sub) or "").strip()
        if SCANNED_BARCODE_RE.match(barcode):
            add_viewer_link(item, barcode, g)  # no-op if an 856 already links it
