# Parliament's Imprint

What the Moroccan parliament actually changes: government bills versus
members' bills, the versions between them, time in passage, and the claim that
legislation is instrumentalised just before elections.

## Question

The study asks four things of the bill documents the journal.omg.ma corpus
holds:

1. Who introduces bills, and which of them pass: government bills
   (*projet de loi*) or members' bills (*proposition de loi*), including
   organic variants?
2. What changes between versions, and which stages survive to the last
   version the corpus holds?
3. How long does passage take, from the first to the last dated version?
4. Is there more legislative activity in the 180 days before an election than
   after it (2011, 2016, 2021)?

## Method

- Pull every bill document from `/registry?filter[type]=bill`, fully paginated
  (JSON:API 1.1, following `links.next` until null).
- Group rows by Work IRI into version sequences; classify each work as
  government or members by its declared name (`projet-de-loi` /
  `proposition-de-loi`, organic variants included), by chamber/source and by
  language.
- Read the stage from the title wording (`كما أحيل` referred,
  `كما وافق عليه` approved by the chamber, `كما رفضه` rejected,
  `كما وضع لدى المكتب` tabled, `تمت الموافقة`/`صادق` approved) as a documented
  heuristic, after normalising Arabic diacritics and known typos. It is never
  presented as a certified status.
- Compute versions per bill, the span from the first to the last dated
  version, language coverage, and an outcome heuristic.
- Match bills to enacted laws in the Bulletin officiel (`/entries`): the
  strong signal is the bill's number cited in the promulgating dahir's entry
  title, with a title-similarity floor, the same language, and an entry date
  after the bill's first version. Title-only candidates are reported as weak,
  and matches claimed by several bills are excluded as ambiguous. The match
  rate is reported; matches are never forced.
- Count version activity in 180-day windows before and after each election.
- Probe for a future `/bills` endpoint (`GET /bills` or the OpenAPI text) and
  use it automatically when it appears; the registry path keeps working.

## Data used

- The read-only corpus API of journal.omg.ma:
  `https://api.journal.openmoroccangovernment.site`.
- `/registry?filter[type]=bill` for bills and their versions.
- `/registry/counts` for the corpus totals.
- `/entries` for the Bulletin officiel index entries that carry enacted laws
  (index types `loi`, `dahir`, `dahir-loi`).
- Moroccan parliamentary elections: 25 November 2011, 7 October 2016,
  8 September 2021.

## Outputs

- `data/versions.csv` - one row per bill version (work, expression, language,
  date, number, title, source, stage heuristic).
- `data/bills.csv` - one row per bill work: classification, organic flag,
  chambers, languages, versions, first/last date, passage days, latest stage,
  outcome heuristic, enacted-law match.
- `data/passage.csv` - bills with a measurable passage time.
- `report.md` - the generated report with the tables and the limits.

All outputs are deterministic: sorted rows, fixed float formats, no wall-clock
timestamps. Re-running on unchanged data produces no diff.

## Partners

Parliamentary monitoring NGOs.

## Limits

- The corpus pipeline is still running: bill coverage is partial and can grow
  between runs; `meta.total` is never assumed final.
- The bill slice is the Chamber of Councillors' Arabic edition. The Chamber of
  Representatives, committee reports and votes are not in it.
- Titles are the source's own wording, with typos and inconsistent stage
  phrasing; the stage and outcome heuristics inherit that noise. They are not
  a vote record.
- A version is a published text, not necessarily an amendment; article-level
  diffs between versions are not available yet.
- Election windows measure what the corpus holds, not what parliament did.
  Older dates are sparse, so the 2011 and 2016 windows mostly reflect
  coverage.
- Enacted-law matching depends on the Bulletin's index entries and their
  numbers/titles; it is reported as a rate, never forced.
- When the corpus API is unavailable, `sync.py` keeps the last good outputs
  instead of overwriting them with empty data.
