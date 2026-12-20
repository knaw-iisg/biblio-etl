"""Opt-in check: does an item barcode (MARC 852 $p) have a IIIF scan?

Many digitised posters and drawings have their scan keyed on the barcode
without an 856 link to it, and nothing else in the MARC marks them as
digitised (the OAI ``nondig`` "No digital content" sets list some of them
too). The only way to tell is to ask: the barcode's handle,
``https://hdl.handle.net/10622/{barcode}?locatt=view:manifest``, redirects
to a IIIF manifest (200) or doesn't resolve (404).

The rest of the pipeline makes no requests, so this one is off unless the
CLI is given ``--check-barcode-scans``. Answers are kept in a cache file
(TSV: barcode, HTTP status) so a re-run only asks about barcodes it hasn't
seen. Only definite answers (200, 404) are cached; anything else (a
timeout, a 5xx) counts as "no scan" for this run, so no link is emitted
that might not resolve, and is asked again next run.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import requests

HANDLE_MANIFEST = "https://hdl.handle.net/10622/{barcode}?locatt=view:manifest"

# Only current-series barcodes (N3005...) are asked about. In December 2026
# samples of items without 856, 278 of 399 N3005 barcodes had a scan but only
# 1 of 2,671 older ones (N1..., across books, posters, objects, sound) did.
# Skipping the older series (735,546 items) saves about 735k requests on an
# uncached run, at the cost of missing an estimated few hundred scans. 852 $p
# also holds the odd non-barcode (spreadsheet-mangled numbers such as
# "8.74259028549286e+21"), which this skips too.
BARCODE_RE = re.compile(r"^N3005\d+$")

_DEFINITE = {200, 404}


class ScanChecker:
    def __init__(self, cache_path: Path | None = None, *, session: requests.Session | None = None,
                 timeout: float = 30.0) -> None:
        self.cache_path = cache_path
        self.session = session or requests.Session()
        self.timeout = timeout
        self._status: dict[str, int] = {}
        self.requests_made = 0
        if cache_path and cache_path.exists():
            for line in cache_path.read_text(encoding="utf-8").splitlines():
                barcode, _, status = line.partition("\t")
                if barcode and status.isdigit():
                    self._status[barcode] = int(status)

    def has_scan(self, barcode: str) -> bool:
        if not BARCODE_RE.match(barcode):
            return False
        status = self._status.get(barcode)
        if status is None:
            status = self._ask(barcode)
        return status == 200

    def _ask(self, barcode: str) -> int | None:
        self.requests_made += 1
        try:
            resp = self.session.head(HANDLE_MANIFEST.format(barcode=barcode),
                                     allow_redirects=True, timeout=self.timeout)
        except requests.RequestException as exc:
            print(f"scan check for {barcode} failed: {exc}", file=sys.stderr)
            return None
        if resp.status_code not in _DEFINITE:
            print(f"scan check for {barcode}: HTTP {resp.status_code}, not cached", file=sys.stderr)
            return None
        self._status[barcode] = resp.status_code
        if self.cache_path:
            with self.cache_path.open("a", encoding="utf-8") as f:
                f.write(f"{barcode}\t{resp.status_code}\n")
        return resp.status_code
