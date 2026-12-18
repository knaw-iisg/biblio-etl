# MARC → SDO mapping in `biblio-etl`

This files describes the mapping from MARC to RDF (preferably SDO) of data from the biblio dataset. 

In the mapping, we go by the following basic principles:
- use third party ontologies as much as possible (so avoid self made and self defined iisgv/vocab properties)
- add labels (sdo:name) and only labels for resources in other graphs, (in this case: links to the authority graph)

## Prefixes

| Prefix | Namespace |
|---|---|
| `item:` | `https://iisg.amsterdam/id/item/` |
| `person:`, `organization:`, `event:`, `place:`, `topic:`, `period:`, `form:`, `title:` | `https://iisg.amsterdam/authority/<type>/` |
| `iisgv:` | `https://iisg.amsterdam/vocab/` |
| `accessLevel:` | `https://iisg.amsterdam/vocab/accessLevel/` |
| `sdo:` | `https://schema.org/` |
| `relator:` | `http://id.loc.gov/vocabulary/relators/` |
| `oclc:` | `http://www.worldcat.org/oclc/` |
| `fast:` | `http://id.worldcat.org/fast/` |
| `aat:` | `https://vocab.getty.edu/aat/` |
| `handle:` | `http://hdl.handle.net/10622/` |
| `iso639-3:` / `iso639-5:` | `http://lexvo.org/id/iso639-3/` / `iso639-5/` |

The subject of every triple below is the record's item IRI (`item:<oai-id>`), unless a "Notes" cell says otherwise (then it is the linked authority entity).

## Leader and control fields
Each MARC datafield links to the Library of Congress specification of the MARC 21 Format for Bibliographic Data.

| MARC | RDF property | Notes |
|---|---|---|
| [Leader/06-07](https://www.loc.gov/marc/bibliographic/bdleader.html) | `rdf:type` | `am`,`ac` → `sdo:Book`; `as` → `sdo:CreativeWorkSeries`; `ab` → `sdo:Article`; `gm`,`gc` → `sdo:VideoObject`; `im`,`ic` → `sdo:AudioObject`; `jm`,`jc` → `sdo:MusicRecording`; `km`,`kc` → `sdo:ImageObject`; `rm`,`rc` → `dcmitype:PhysicalObject` |
| [008/35-37](https://www.loc.gov/marc/bibliographic/bd008.html) | `sdo:inLanguage` | Object is a Lexvo IRI (`iso639-3:` or, for language groups, `iso639-5:`). The same code also becomes the BCP47 language tag on `sdo:name` (245) and `sdo:description` (500). |

## Datafields
Each MARC datafield links to the Library of Congress specification of the MARC 21 Format for Bibliographic Data.

| MARC datafield$subfield | RDF property | Notes |
|---|---|---|
| [035](https://www.loc.gov/marc/bibliographic/bd035.html)`$a` | `owl:sameAs` | Only values starting `(OCoLC)`; object is `oclc:<number>`. |
| [044](https://www.loc.gov/marc/bibliographic/bd044.html)`$a` | `iisgv:country` | Plain literal. |
| [100](https://www.loc.gov/marc/bibliographic/bd100.html)`$0` | `sdo:creator` | Only `(NL-AMISG)<id>` values; object is `person:<id>`, typed `sdo:Person`. |
| [100](https://www.loc.gov/marc/bibliographic/bd100.html)`$a` | `sdo:name` | On the `person:`; first "." removed. |
| [100](https://www.loc.gov/marc/bibliographic/bd100.html)`$e` | `relator:<code>` (e.g. `relator:aut`, `relator:edt`, `relator:ill`, `relator:pht`) | Item → person. Term is cleaned (non-letters removed) and looked up in the table in `relators.py`; unknown terms and `Unknown` give no triple. One non-LoC value: `painter` → `iisgRel:painter`. |
| [100](https://www.loc.gov/marc/bibliographic/bd100.html)`$d` | `iisgv:date` | On the `person:`; literal as catalogued. |
| [110](https://www.loc.gov/marc/bibliographic/bd110.html)`$0` | `sdo:creator` | `(NL-AMISG)` id → `organization:<id>`, typed `sdo:Organization`. |
| [110](https://www.loc.gov/marc/bibliographic/bd110.html)`$a` | `sdo:name` | On the `organization:`; first "." removed. |
| [111](https://www.loc.gov/marc/bibliographic/bd111.html)`$0` | `sdo:recordedAt` | `(NL-AMISG)` id → `event:<id>`, typed `sdo:Event`. |
| [111](https://www.loc.gov/marc/bibliographic/bd111.html)`$a` | `sdo:name` | On the `event:`. |
| [130](https://www.loc.gov/marc/bibliographic/bd130.html)`$0` | `iisgv:title` | `(NL-AMISG)` id → `title:<id>`, typed `sdo:CreativeWorkSeries`. |
| [245](https://www.loc.gov/marc/bibliographic/bd245.html)`$a` | `sdo:name` | Language-tagged (from 008). If `$b` follows `$a`, the two are joined with a space into **one** literal. |
| [245](https://www.loc.gov/marc/bibliographic/bd245.html)`$b` | `sdo:name` | Not a separate property: merged into the `$a` value (see above). In the 4-subfield variant `$6 $a $b …`, `$a`+`$b` are used and `$6` is ignored. |
| [260](https://www.loc.gov/marc/bibliographic/bd260.html)`$a` | `iisgv:placeOfPublication` | First " :" removed. |
| [260](https://www.loc.gov/marc/bibliographic/bd260.html)`$b` | `iisgv:publisher` | First "," removed. |
| [260](https://www.loc.gov/marc/bibliographic/bd260.html)`$c` | `iisgv:dateOfPublication` | Typed `xsd:date` / `xsd:gYearMonth` / `xsd:gYear`, else string. Day-month-year text ("12 maart" style, Dutch/English month names) is normalised to `YYYY-MM-DD` / `YYYY-MM`. Year ranges (`1914-18`) are written out as `1914-1918`. Several values may result. |
| [260](https://www.loc.gov/marc/bibliographic/bd260.html)`$c` (derived) | `sdo:datePublished` | Added in `nde_ap.py` from the first `iisgv:dateOfPublication`; a year range becomes its start year (`xsd:gYear`). |
| [260](https://www.loc.gov/marc/bibliographic/bd260.html)`$e` | `iisgv:placeOfManufacture` | Only letters and apostrophes are kept. |
| [260](https://www.loc.gov/marc/bibliographic/bd260.html)`$f` | `iisgv:manufacturer` | Text before the first ")". |
| [260](https://www.loc.gov/marc/bibliographic/bd260.html)`$g` | `iisgv:dateOfManufacture` | Digits only; typed `xsd:date` / `gYearMonth` / `gYear` / string. |
| [300](https://www.loc.gov/marc/bibliographic/bd300.html)`$a` | `iisgv:physicalDescription` | Full text as literal. |
| [300](https://www.loc.gov/marc/bibliographic/bd300.html)`$a` (derived) | `iisgv:numberOfPages` | Number before "p." extracted by regex; `xsd:integer` if numeric, else string. |
| [300](https://www.loc.gov/marc/bibliographic/bd300.html)`$g` | `iisgv:size` | Plain literal. |
| [500](https://www.loc.gov/marc/bibliographic/bd500.html)`$a` | `sdo:description` | Language-tagged (from 008). |
| [542](https://www.loc.gov/marc/bibliographic/bd542.html)`$m` | `iisgv:accessLevel` | Used locally for scan access level (standard meaning: publication status). Value is slugified into `accessLevel:<value>`, e.g. `accessLevel:pictoright`. |
| [600](https://www.loc.gov/marc/bibliographic/bd600.html)`$0` | `sdo:about` | `(NL-AMISG)` id → `person:<id>`, typed `sdo:Person`. |
| [600](https://www.loc.gov/marc/bibliographic/bd600.html)`$a` | `sdo:name` | On the `person:`. |
| [600](https://www.loc.gov/marc/bibliographic/bd600.html)`$a` (second handler) | `sdo:alternateName` | Set on the **item** (not the person); full text, no cleaning. A second handler also re-asserts `sdo:about` for any subfield holding an `(NL-AMISG)` id. |
| [610](https://www.loc.gov/marc/bibliographic/bd610.html)`$0` | `sdo:about` | `(NL-AMISG)` id → `organization:<id>`, typed `sdo:Organization`. |
| [610](https://www.loc.gov/marc/bibliographic/bd610.html)`$a` | `sdo:name` | On the `organization:`. |
| [611](https://www.loc.gov/marc/bibliographic/bd611.html)`$0` | `sdo:about` | `(NL-AMISG)<id>` or `(OCoLC)fst<id>` → `event:<id>`, typed `sdo:Event`. |
| [611](https://www.loc.gov/marc/bibliographic/bd611.html)`$a` | `sdo:name` | On the `event:`. |
| [648](https://www.loc.gov/marc/bibliographic/bd648.html)`$0` | `iisgv:period` | `(NL-AMISG)` id → `period:<id>`, typed `iisgv:Period`. |
| [648](https://www.loc.gov/marc/bibliographic/bd648.html)`$a` | `rdfs:label`, `iisgv:begin`, `iisgv:end` | On the `period:`. A label like `1914-1918` is also split into begin and end. |
| [650](https://www.loc.gov/marc/bibliographic/bd650.html)`$0` | `iisgv:topic` | `(NL-AMISG)` id → `topic:<id>`; `(NL-LeOCL)…` → `topic:` minted from the whole string. |
| [650](https://www.loc.gov/marc/bibliographic/bd650.html)`$0` (OCoLC) | `iisgv:form` | `(OCoLC)fst0…` / `(OCoLC)…` → `fast:<id>`. Note this is `form`, not `topic`. |
| [651](https://www.loc.gov/marc/bibliographic/bd651.html)`$0` | `sdo:about` | `(NL-AMISG)` id → `place:<id>`. No type or label is written. |
| [655](https://www.loc.gov/marc/bibliographic/bd655.html)`$0` | `iisgv:form` | `(NL-AMISG)` id → `form:<id>`, typed `iisgv:Form`, plus `owl:sameAs aat:300041273` ("Print"). |
| [655](https://www.loc.gov/marc/bibliographic/bd655.html)`$a` | `rdfs:label` | On the `form:`. |
| [655](https://www.loc.gov/marc/bibliographic/bd655.html)`$0` (FAST) | `iisgv:form` | `(OCoLC)fst0<id>` → `fast:<id>`. |
| [700](https://www.loc.gov/marc/bibliographic/bd700.html)`$0` | `relator:<code>` | `(NL-AMISG)` id → `person:<id>`, typed `sdo:Person`. The predicate comes from the relator text in a sibling subfield (normally `$e`), matched exactly. Only `editor.`→`edt`, `writer of afterword.`→`aft`, `organizer.`→`orm`, `collector.`→`col`, `speaker.`→`spk`, `editor of compilation.`→`edc` are mapped. Other relators produce no item→person link. |
| [700](https://www.loc.gov/marc/bibliographic/bd700.html)`$a` | `sdo:name` | On the `person:`. |
| [700](https://www.loc.gov/marc/bibliographic/bd700.html)`$d` | `iisgv:date` | On the `person:`. |
| [710](https://www.loc.gov/marc/bibliographic/bd710.html)`$0` | `relator:cre` | `(NL-AMISG)` id → `organization:<id>`, typed `sdo:Organization`. |
| [710](https://www.loc.gov/marc/bibliographic/bd710.html)`$a` | `sdo:name` | On the `organization:`. |
| [711](https://www.loc.gov/marc/bibliographic/bd711.html)`$0` | `relator:cre` | `(NL-AMISG)` id → `event:<id>`, typed `sdo:Event`. |
| [711](https://www.loc.gov/marc/bibliographic/bd711.html)`$a` | `sdo:name` | On the `event:`. |
| [830](https://www.loc.gov/marc/bibliographic/bd830.html)`$0` | `iisgv:seriesTitle` | `(NL-AMISG)` id → `title:<id>`. |
| [830](https://www.loc.gov/marc/bibliographic/bd830.html)`$v` | `iisgv:seriesVolume` | Plain literal. |
| [856](https://www.loc.gov/marc/bibliographic/bd856.html)`$u` | `sdo:contentUrl` | Only `hdl.handle.net/10622/…` URLs. Object is a Universal Viewer link to the IIIF manifest (`…universalviewer/#?manifest=<handle>?locatt=view:manifest`). The link gets `sdo:position` 1, 2, … in record order. |
| [902](https://www.loc.gov/marc/bibliographic/bd9xx.html)`$a` | `iisgv:nativeViewer` | Local field (9XX). `10622/<id>` or `10622\<id>` → `handle:<id>` as an `xsd:anyURI` literal. |

## Fields from the MARC Authority format

The repository also handles 148, 150, 151 and 155 as main entries, but these tags are defined in the **MARC 21 Authority** format, not the Bibliographic format. Links go to the authority specification.

| MARC datafield$subfield | RDF property | Notes |
|---|---|---|
| [148](https://www.loc.gov/marc/authority/ad148.html)`$0` | `iisgv:period` | `(NL-AMISG)` id → `period:<id>`, typed `iisgv:Period`. |
| [150](https://www.loc.gov/marc/authority/ad150.html)`$0` | `iisgv:topic` | `(NL-AMISG)` id → `topic:<id>`, typed `iisgv:Topic`. |
| [150](https://www.loc.gov/marc/authority/ad150.html)`$a` | `rdfs:label` | On the `topic:`. |
| [151](https://www.loc.gov/marc/authority/ad151.html)`$0` | `sdo:about` | `(NL-AMISG)` id → `place:<id>`, typed `sdo:Place`. |
| [151](https://www.loc.gov/marc/authority/ad151.html)`$a` | `sdo:name` | On the `place:`. |
| [155](https://www.loc.gov/marc/authority/ad155.html)`$0` | `iisgv:form` | `(NL-AMISG)` id → `form:<id>`, typed `iisgv:Form`. |

## Record-level triples not derived from a MARC field

Added by `nde_ap.py` for the NDE Schema.org Application Profile:

| Source | RDF property | Notes |
|---|---|---|
| OAI header datestamp | `sdo:sdDatePublished` | Literal as harvested. |
| (constant) | `sdo:isPartOf` | → `dataset:biblio` (`sdo:Dataset`, named in Dutch and English). |
| Objects of `sdo:about`, `iisgv:topic`, `iisgv:form`, `iisgv:period`, `iisgv:title`, `iisgv:seriesTitle` | `rdf:type` | Typed additionally as `sdo:DefinedTerm`; existing `owl:sameAs` links are mirrored as `sdo:sameAs`. |

## General conventions

- Authority links come from `$0` values starting `(NL-AMISG)` or `(NL-AmISG)`; the identifier after the bracket is percent-encoded and appended to the namespace of the entity type. Fields without such a `$0` are skipped (except 650, 655 and 611, which also accept `(NL-LeOCL)` or `(OCoLC)`).
- Fields without a handler in `datafields/__init__.py` are ignored.
