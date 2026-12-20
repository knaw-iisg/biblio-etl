"""MARC datafield 856 ($u electronic location) -> ``sdo:contentUrl``, as a
link into IISG's IIIF Universal Viewer.

IISG puts a digitised item's digital-object handle in 856 $u
(``https://hdl.handle.net/10622/N30051001508412``), separate from the
catalogue record's own handle in 902 ($a). With ``?locatt=view:manifest``
that handle resolves to the item's IIIF manifest. The link is emitted in
exactly the shape archive-etl uses for EAD ``<daoloc>`` manifests, so
iisg-iiif can harvest both the same way. Non-IISG URLs in 856 aren't
mapped.

An item digitised in parts (the volumes of a multi-volume work) has one
856 per part, in the catalogue's order. RDF keeps no order between the
item's sdo:contentUrl values, so each link also gets ``sdo:position`` (1,
2, ...), which iisg-iiif carries over onto the manifest.
"""

from __future__ import annotations

import re

from rdflib import Graph, Literal, URIRef

from ..context import as_array, get_code, get_text
from ..prefixes import SDO

UNIVERSAL_VIEWER_PREFIX = "https://access.iisg.amsterdam/universalviewer/#?manifest="

_HANDLE_RE = re.compile(r"^https?://hdl\.handle\.net/10622/([^?#\s]+)")


def viewer_link(handle: str) -> URIRef:
    """The Universal Viewer link for an IISG digital-object handle
    (``N30051001508412``), i.e. a link to its IIIF manifest."""
    manifest = f"https://hdl.handle.net/10622/{handle}?locatt=view:manifest"
    return URIRef(UNIVERSAL_VIEWER_PREFIX + manifest)


def add_viewer_link(item: URIRef, handle: str, g: Graph) -> bool:
    """Add ``handle``'s viewer link to ``item`` with the next free
    ``sdo:position``; returns ``False`` (adding nothing) if the item
    already has that link."""
    link = viewer_link(handle)
    if (item, SDO.contentUrl, link) in g:
        return False  # the same handle twice keeps its first position
    # Called in record order: this link's position is one past the item's
    # viewer links so far.
    position = 1 + sum(1 for o in g.objects(item, SDO.contentUrl)
                       if str(o).startswith(UNIVERSAL_VIEWER_PREFIX))
    g.add((item, SDO.contentUrl, link))
    g.add((link, SDO.position, Literal(position)))
    return True


def process(item: URIRef, datafield: dict, g: Graph) -> None:
    for sub in as_array(datafield.get("marc:subfield")):
        if get_code(sub) != "u":
            continue
        match = _HANDLE_RE.match((get_text(sub) or "").strip())
        if match:
            add_viewer_link(item, match.group(1), g)
