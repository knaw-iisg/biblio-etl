# biblio-etl

Maps IISG's OAI-PMH-harvested MARCXML biblio catalogue to RDF: mostly
schema.org, plus a small `iisgv:` vocabulary for fields with no natural
schema.org home, and conforming to the [NDE Schema.org Application
Profile](https://docs.nde.nl/schema-profile/) (SCHEMA-AP-NDE) -- persistent
item URIs, language-tagged `sdo:name`/`sdo:description`,
`sdo:sdDatePublished`, `sdo:isPartOf` a dataset, and `sdo:DefinedTerm`
typing for controlled-vocabulary subject/genre/form terms (see
`biblio_etl/nde_ap.py`'s docstring for exactly what's covered and what's
left as a `TODO(IISG)`, namely the dataset's NDE Dataset Register
registration -- license, catalog and access-rights IRIs aren't derivable
from this codebase).

## Public instance

This pipeline's output is merged with six others into a single public
knowledge graph, browsable at **https://kb.zijdeman.nl** and queryable
directly at **https://sparql.zijdeman.nl** (or via QLever's own query UI
at **https://kg.zijdeman.nl**) -- see
[iisg-kb-viewer](https://github.com/knaw-iisg/iisg-kb-viewer) and
[triplestore](https://github.com/knaw-iisg/triplestore).

## Install

```bash
python -m venv .venv
.venv/bin/pip install -e ".[test]"
```

## Run

```bash
# All sample records under static/biblio/sourceData/:
python -m biblio_etl.cli --source fixtures --out biblio.ttl

# Just one record, printed to stdout:
python -m biblio_etl.cli --source fixtures --record-id 978600

# Live OAI-PMH harvest of the full iish.evergreen.biblio set (slow -- add --limit):
python -m biblio_etl.cli --source oai --limit 50 --out biblio.ttl

# Also link scans keyed on the 852 $p barcode (makes requests; see below):
python -m biblio_etl.cli --source oai --stream --out biblio.nt \
  --check-barcode-scans --scan-cache scans.tsv
```

### IIIF viewer links (856 and 852 barcodes)

A digitised item's `sdo:contentUrl` is a link into IISG's Universal Viewer,
`https://access.iisg.amsterdam/universalviewer/#?manifest=https://hdl.handle.net/10622/{handle}?locatt=view:manifest`,
with `sdo:position` 1, 2, ... (`biblio_etl/datafields/f856.py`). Items with an
856 $u handle always get one. Most digitised posters and drawings have no
856, though: their scan is keyed on the 852 $p barcode (e.g. item 1233641,
barcode `N30051002319132`). Nothing in the MARC says which barcodes have
been scanned (the OAI `nondig` "No digital content" sets include some that
have), so `--check-barcode-scans` asks the handle server, one HEAD request
per current-series (`N3005...`) barcode that no 856 already links to, and
links those whose manifest resolves (`biblio_etl/datafields/f852.py`,
`biblio_etl/scans.py`). Barcode links come after the item's 856 links.
Answers are kept in `--scan-cache` (TSV) so later runs only ask about new
barcodes; failed checks aren't cached and give no link. The check is off by
default, so the production command below, which has no persistent cache,
emits 856 links only: enabling it there is an integration decision.

In a full harvest on 2026-12-20 (1,228,679 records), 5,177 items had 856
links. Of the 280,128 items with an `N3005...` barcode and no 856,
**272,475 gain a link** (272,969 links: some items have several scanned
barcodes), almost all of them visual material. 7,811 of those barcodes have
no scan. Older-series barcodes (`N1...`, 735,546 items) aren't checked: in a
sample of 2,671, one had a scan, so a few hundred scans are probably missed.

## Test

```bash
.venv/bin/pytest
```

`tests/test_pipeline_fixtures.py` runs every fixture under
`static/biblio/sourceData/` through the pipeline and spot-checks known
fields (title, publisher, place, date, language tag, AP enrichment) for
`collections978600.json`. `tests/test_datafields.py` unit-tests individual
field handlers directly.

## Layout

- `biblio_etl/datafields/f<tag>.py` -- one MARC datafield tag per module.
- `biblio_etl/pipeline.py` -- per-record orchestration: leader -> type,
  008 -> language, then dispatches each datafield by tag.
- `biblio_etl/nde_ap.py` -- record-level NDE AP enrichment (dataset link,
  `sdDatePublished`, `DefinedTerm` typing), applied after field mapping.
- `biblio_etl/harvest.py` -- OAI-PMH client; `static/biblio/sourceData/`
  fixtures are interchangeable inputs with it for `pipeline.process_record`.

## Container and LDMax execution

The complete production command is:

```sh
python -m biblio_etl.cli --source oai --stream --out /work/output/data.nt
```

Streaming writes N-Triples in batches (500 records by default). It includes the
same mapped biblio records and embedded dataset description as the default
Turtle export. It does not import static legacy RDF exports. The mapping, IRIs
and vocabulary remain unchanged. No additional NT conversion is needed.

The OAI endpoint currently needs no application credentials. The ETL does not
read LDMax or GHCR credentials. If source authentication becomes necessary,
configure it at runtime and arrange separate Airflow secret wiring; never bake
secrets into the image. Such authentication is not implemented here.

The image keeps Python for the injected Airflow runner and defaults to UID
10001, group 0. It also supports the shared runner's UID 50000, group 0.
Application files under `/app` only need read access. Mount a writable
`/work/output` owned by the selected UID or writable by group 0 (for example
mode 0770). The runtime creates that directory; the CLI does not create missing
parent directories. Output and OAI checkpoint files are written there. There
are no raw-file downloads or persistent caches; `/tmp` is sufficient for
transient files. A read-only root filesystem is supported with writable mounts.

Build only when an image build is intended. From this checkout, repeat these
checks for both `ARCH=amd64` and `ARCH=arm64` (Buildx/QEMU is needed when emulating):

```sh
ARCH=amd64
docker buildx build --platform "linux/$ARCH" --target test --output type=cacheonly .
docker buildx build --platform "linux/$ARCH" --target runtime \
  --build-arg VCS_REF="$(git rev-parse HEAD)" --load -t "biblio-etl:$ARCH" .
docker run --rm --platform "linux/$ARCH" --network none --read-only \
  --tmpfs /tmp --tmpfs /work/output:uid=50000,gid=0,mode=0770 \
  --user 50000:0 --entrypoint python "biblio-etl:$ARCH" \
  -m biblio_etl.cli --source fixtures --stream --out /work/output/data.nt
```

The test stage runs the complete pytest suite without network access, including
actual CLI subprocesses that compare parsed default Turtle, stdout Turtle and
batched N-Triples for RDF equivalence. These use the existing checked-in sample
records. Locally, run `.venv/bin/python -m pytest -q`; CLI checks also deny socket
access independently of Docker. CI additionally runs the runtime image offline
with a read-only root filesystem under both UIDs on both architectures.

## Releases

`.github/workflows/docker.yml` tests pull requests, `ldmax/**` pushes and manual
runs. Only a pushed `vMAJOR.MINOR.PATCH` tag publishes. The tagged commit must
already belong to `origin/main`: tagging an unmerged contribution branch will
fail. Merge approval and release tag creation are separate maintainer actions.
Check existing tags before choosing a version.

After both architectures pass, the workflow uses `GITHUB_TOKEN` to publish one
AMD64/ARM64 index to `ghcr.io/<repository-owner>/biblio-etl` with version and
`sha-<full-commit>` tags, then updates `latest`. The OCI revision label records
the source commit. The current checkout's remote is `mightymax/biblio-etl`, so
its workflow would publish `ghcr.io/mightymax/biblio-etl:latest`. The upstream
repository is `knaw-iisg/biblio-etl`. Base image and dependency ranges currently
float; repeat builds can differ even at the same source revision.

Before release acceptance, inspect the published version, commit and latest
indexes for both Linux platforms and record their digests. GHCR package
visibility is separate from source visibility: confirm anonymous pulls separately
from authenticated Docker access. For a private package, LDMax needs registry
resolver credentials and a Kubernetes image-pull secret, configured separately.
Releases are serialized; rerunning an old release can move `latest` backwards.

## Failure behavior and integration prerequisites

HTTP failures retry five times and then propagate; mapping and filesystem errors
also exit unsuccessfully. A failed stream can leave partial output. Do not
publish that file. OAI error documents or missing `ListRecords`/`GetRecord`
content can currently end harvesting without raising an error. Repeated
resumption tokens and advertised counts are not checked. No completion manifest
is emitted, so successful execution is not independent proof of source exhaustion.
Resume checkpoints are best-effort page tokens, not atomic output checkpoints;
resuming appends to the existing file and must not be used as a verified full
snapshot. A new run without `--resume-token` overwrites the stream output.
An empty export can exit successfully; the shared runner must reject empty RDF.

The shared runtime labels a successful unrestricted command complete by default
when there is no completion manifest. `--limit`, `--record-id` and
`--resume-token` mark partial output. This publication default is distinct from
verified source exhaustion. `test_run` independently controls whether Airflow
publishes; a harvest limit alone does not prevent publication.

The operator confirmed the LDMax dataset slug as `biblio`. Add a manual,
initially paused Airflow entry (`schedule: null`) using that exact slug. Airflow must resolve exactly one existing dataset
before harvesting and owns validation, publication and the shared QLever refresh.
It resolves `latest` once per run to a digest. An ordinary ETL image release
needs no Airflow image rebuild.

This repository only prepares the ETL image. Registry changes and any secret
wiring belong to a separately requested integration task. Airflow handover and
deployment are a separate task in `ldmax-etl`. No prepared file here activates
infrastructure or publishes data.
