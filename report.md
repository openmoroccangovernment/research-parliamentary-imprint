# Parliament's Imprint

What the Moroccan parliament changes: government bills versus members' bills, the versions between them, time in passage, and activity around the 2011, 2016 and 2021 elections.

As of 2026-12-03: the latest bill version date the corpus holds. The corpus pipeline is still running, so counts are not final.

## Data used

- Corpus API: `https://api.journal.openmoroccangovernment.site` (read-only, JSON:API 1.1).
- Bills: `/registry?filter[type]=bill`, fully paginated (250 rows over 3 pages; `meta.total` said 250).
- `/bills` endpoint: absent (registry path used); the script probes for it and would use it when it appears, while the registry path keeps working.
- Enacted laws: `/entries` filtered to the Bulletin's law-carrying index types (`loi,dahir,dahir-loi`), fully paginated (10048 rows over 101 pages; `meta.total` said 10048).
- Registry counts: 246244 documents across the corpus.
- Elections: the parliamentary elections of 25 November 2011, 7 October 2016 and 8 September 2021; activity windows of 180 days on each side.

## Bills

| classification | bills | versions | median versions | with duration | median days |
|---|---|---|---|---|---|
| government | 69 | 143 | 2 | 65 | 21 |
| members | 53 | 99 | 2 | 46 | 352 |

Organic variants: 18 bill(s) (7 government, 11 members). Ungrouped bill rows (no Work IRI): 1.

## Versions and passage

| measure | value |
|---|---|
| bills (works) | 122 |
| bill version rows | 242 |
| versions per bill: median | 2 |
| versions per bill: mean | 2.0 |
| versions per bill: max | 4 |
| bills with one version | 11 |
| bills with a duration (>=2 dated versions) | 111 |
| days first-to-last: median | 41 |
| days first-to-last: mean | 295.9 |
| days first-to-last: p25 | 21 |
| days first-to-last: p75 | 348 |
| days first-to-last: max | 9469 |

Language coverage of bills (languages per bill):

| languages | bills | version rows in that exact set |
|---|---|---|
| ar | 122 | 242 |

## Stages on the latest version

| stage (heuristic) | bills |
|---|---|
| approved | 64 |
| rejected | 46 |
| referred | 9 |
| tabled | 1 |
| unknown | 2 |

Outcome heuristic (latest version wording, or an enacted-law match):

| outcome | bills |
|---|---|
| enacted-match | 64 |
| approved-in-chamber | 5 |
| rejected-in-chamber | 46 |
| pending | 4 |
| tabled | 1 |
| unknown | 2 |

## Enacted-law matching

| measure | value |
|---|---|
| enacted-law entries read | 10048 |
| entries with a text number | 9931 |
| bills | 122 |
| bills with a number | 122 |
| matched by the bill number in the entry title | 64 |
| matched by exact number + title | 0 |
| ambiguous matches (excluded) | 0 |
| weak title-only candidates (excluded) | 1 |
| match rate over all bills | 52.5% |
| match rate over bills with a number | 52.5% |

A law keeps the bill's number in Morocco, and the Bulletin's entry for the promulgating dahir cites it ("بتنفيذ القانون رقم 54.25 ..."). A strong match therefore needs the bill's number in the entry title, a title similarity of at least 0.3, the same language, and an entry date after the bill's first version. Title-only candidates are reported as weak and never counted; a match claimed by more than one bill is ambiguous and excluded.

| bill | classification | enacted number | issue | basis | similarity |
|---|---|---|---|---|---|
| /akn/ma/bill/projet-de-loi-organique/2025-12-02/53-25 | government | 1.25.70 | 7478 | number-in-title+title | 0.500 |
| /akn/ma/bill/projet-de-loi-organique/2025-12-02/54-25 | government | 1.25.71 | 7478 | number-in-title+title | 0.571 |
| /akn/ma/bill/projet-de-loi-organique/2025-12-23/36-24 | government | 1.26.08 | 7491 | number-in-title+title | 0.833 |
| /akn/ma/bill/projet-de-loi-organique/2026-01-15/35-24 | government | 1.26.22 | 7523 | number-in-title+title | 0.857 |
| /akn/ma/bill/projet-de-loi-organique/2026-05-12/031-26 | government | 1.26.64 | 7533 | number-in-title+title | 0.625 |
| /akn/ma/bill/projet-de-loi-organique/2026-06-16/026-26 | government | 1.26.74 | 7536 | number-in-title+title | 0.769 |
| /akn/ma/bill/projet-de-loi/2025-02-02/29-24 | government | 1.26.06 | 7489 | number-in-title+title | 0.875 |
| /akn/ma/bill/projet-de-loi/2025-07-21/25-25 | government | 1.25.74 | 7478 | number-in-title+title | 0.733 |
| /akn/ma/bill/projet-de-loi/2025-07-21/28-25 | government | 1.25.75 | 7478 | number-in-title+title | 0.846 |
| /akn/ma/bill/projet-de-loi/2025-07-21/74-24 | government | 1.25.73 | 7478 | number-in-title+title | 0.833 |
| /akn/ma/bill/projet-de-loi/2025-07-23/52-23 | government | 1.25.68 | 7478 | number-in-title+title | 0.800 |
| /akn/ma/bill/projet-de-loi/2025-11-11/16-25 | government | 1.25.69 | 7478 | number-in-title+title | 0.750 |
| /akn/ma/bill/projet-de-loi/2025-11-14/50-25 | government | 1.25.67 | 7465-bis | number-in-title+title | 0.667 |
| /akn/ma/bill/projet-de-loi/2025-12-02/55-25 | government | 1.25.72 | 7478 | number-in-title+title | 0.833 |
| /akn/ma/bill/projet-de-loi/2025-12-03/70-24 | government | 1.26.02 | 7478 | number-in-title+title | 0.895 |
| /akn/ma/bill/projet-de-loi/2025-12-03/71-24 | government | 1.26.03 | 7478 | number-in-title+title | 0.800 |
| /akn/ma/bill/projet-de-loi/2025-12-23/59-24 | government | 1.26.04 | 7485 | number-in-title+title | 0.800 |
| /akn/ma/bill/projet-de-loi/2026-01-15/58-25 | government | 1.26.07 | 7485 | number-in-title+title | 0.667 |
| /akn/ma/bill/projet-de-loi/2026-01-21/64-23 | government | 1.26.63 | 7533 | number-in-title+title | 0.833 |
| /akn/ma/bill/projet-de-loi/2026-02-04/56-24 | government | 1.26.19 | 7517 | number-in-title+title | 0.700 |
| /akn/ma/bill/projet-de-loi/2026-04-22/01-24 | government | 1.26.59 | 7533 | number-in-title+title | 0.667 |
| /akn/ma/bill/projet-de-loi/2026-04-28/61-25 | government | 1.26.60 | 7533 | number-in-title+title | 0.875 |
| /akn/ma/bill/projet-de-loi/2026-05-05/09-26 | government | 1.26.26 | 7523 | number-in-title+title | 0.800 |
| /akn/ma/bill/projet-de-loi/2026-05-15/032-26 | government | 1.26.27 | 7526 | number-in-title+title | 0.833 |
| /akn/ma/bill/projet-de-loi/2026-05-20/038-25 | government | 1.26.24 | 7523 | number-in-title+title | 0.545 |
| /akn/ma/bill/projet-de-loi/2026-05-20/66-23 | government | 1.26.75 | 7536 | number-in-title+title | 0.600 |
| /akn/ma/bill/projet-de-loi/2026-05-20/87-21 | government | 1.26.65 | 7533 | number-in-title+title | 0.625 |
| /akn/ma/bill/projet-de-loi/2026-05-26/041-26 | government | 1.26.23 | 7523 | number-in-title+title | 0.875 |
| /akn/ma/bill/projet-de-loi/2026-06-09/02-25 | government | 1.26.44 | 7534 | number-in-title+title | 0.722 |
| /akn/ma/bill/projet-de-loi/2026-06-09/033-25 | government | 1.26.52 | 7534 | number-in-title+title | 0.870 |
| /akn/ma/bill/projet-de-loi/2026-06-09/039-25 | government | 1.26.53 | 7534 | number-in-title+title | 0.875 |
| /akn/ma/bill/projet-de-loi/2026-06-09/08-25 | government | 1.26.45 | 7534 | number-in-title+title | 0.792 |
| /akn/ma/bill/projet-de-loi/2026-06-09/10-25 | government | 1.26.46 | 7534 | number-in-title+title | 0.812 |
| /akn/ma/bill/projet-de-loi/2026-06-09/12-25 | government | 1.26.48 | 7534 | number-in-title+title | 0.812 |
| /akn/ma/bill/projet-de-loi/2026-06-09/13-24 | government | 1.26.32 | 7534 | number-in-title+title | 0.812 |
| /akn/ma/bill/projet-de-loi/2026-06-09/13-25 | government | 1.26.49 | 7534 | number-in-title+title | 0.824 |
| /akn/ma/bill/projet-de-loi/2026-06-09/18-25 | government | 1.26.50 | 7534 | number-in-title+title | 0.800 |
| /akn/ma/bill/projet-de-loi/2026-06-09/27-26 | government | 1.26.29 | 7526 | number-in-title+title | 0.857 |
| /akn/ma/bill/projet-de-loi/2026-06-09/28-24 | government | 1.26.33 | 7534 | number-in-title+title | 0.824 |
| /akn/ma/bill/projet-de-loi/2026-06-09/34-21 | government | 1.26.61 | 7533 | number-in-title+title | 0.933 |
| /akn/ma/bill/projet-de-loi/2026-06-09/47-24 | government | 1.26.34 | 7534 | number-in-title+title | 0.850 |
| /akn/ma/bill/projet-de-loi/2026-06-09/48-24 | government | 1.26.35 | 7534 | number-in-title+title | 0.850 |
| /akn/ma/bill/projet-de-loi/2026-06-09/49-24 | government | 1.26.36 | 7534 | number-in-title+title | 0.786 |
| /akn/ma/bill/projet-de-loi/2026-06-09/50-24 | government | 1.26.37 | 7534 | number-in-title+title | 0.824 |
| /akn/ma/bill/projet-de-loi/2026-06-09/51-24 | government | 1.26.38 | 7534 | number-in-title+title | 0.812 |
| /akn/ma/bill/projet-de-loi/2026-06-09/53-24 | government | 1.26.39 | 7534 | number-in-title+title | 0.762 |
| /akn/ma/bill/projet-de-loi/2026-06-09/57-25 | government | 1.26.62 | 7533 | number-in-title+title | 0.600 |
| /akn/ma/bill/projet-de-loi/2026-06-09/62-24 | government | 1.26.40 | 7534 | number-in-title+title | 0.850 |
| /akn/ma/bill/projet-de-loi/2026-06-09/63-24 | government | 1.26.41 | 7534 | number-in-title+title | 0.893 |
| /akn/ma/bill/projet-de-loi/2026-06-09/64-24 | government | 1.26.42 | 7534 | number-in-title+title | 0.824 |
| /akn/ma/bill/projet-de-loi/2026-06-09/68-25 | government | 1.26.25 | 7523 | number-in-title+title | 0.917 |
| /akn/ma/bill/projet-de-loi/2026-06-16/041-25 | government | 1.26.30 | 7526 | number-in-title+title | 0.875 |
| /akn/ma/bill/projet-de-loi/2026-06-23/34-25 | government | 1.26.56 | 7533 | number-in-title+title | 0.786 |
| /akn/ma/bill/projet-de-loi/2026-06-30/19-25 | government | 1.26.55 | 7533 | number-in-title+title | 0.625 |
| /akn/ma/bill/projet-de-loi/2026-07-06/04-26 | government | 1.26.57 | 7533 | number-in-title+title | 1.000 |
| /akn/ma/bill/projet-de-loi/2026-07-06/046-26 | government | 1.26.71 | 7533 | number-in-title+title | 0.667 |
| /akn/ma/bill/projet-de-loi/2026-07-06/047-26 | government | 1.26.70 | 7533 | number-in-title+title | 0.800 |
| /akn/ma/bill/projet-de-loi/2026-07-06/051-26 | government | 1.26.58 | 7533 | number-in-title+title | 0.800 |
| /akn/ma/bill/projet-de-loi/2026-07-06/06-26 | government | 1.26.69 | 7533 | number-in-title+title | 0.889 |
| /akn/ma/bill/projet-de-loi/2026-07-06/76-19 | government | 1.26.72 | 7534 | number-in-title+title | 0.824 |
| /akn/ma/bill/projet-de-loi/2026-07-07/013-26 | government | 1.26.68 | 7533 | number-in-title+title | 0.500 |
| /akn/ma/bill/projet-de-loi/2026-07-07/027-25 | government | 1.26.67 | 7533 | number-in-title+title | 0.545 |
| /akn/ma/bill/projet-de-loi/2026-07-07/045-26 | government | 1.26.66 | 7533 | number-in-title+title | 0.875 |
| /akn/ma/bill/projet-de-loi/2026-07-07/51-25 | government | 1.26.54 | 7533 | number-in-title+title | 0.840 |

## Election windows

Bill version activity in the 180 days before and after each parliamentary election (by version date):

| election | date | versions before | versions after | bills first seen before | bills first seen after |
|---|---|---|---|---|---|
| 2011 | 2011-11-25 | 0 | 0 | 0 | 0 |
| 2016 | 2016-10-07 | 0 | 0 | 0 | 0 |
| 2021 | 2021-09-08 | 1 | 2 | 1 | 2 |

Versions per year:

| year | version rows |
|---|---|
| 2000 | 1 |
| 2016 | 1 |
| 2021 | 2 |
| 2022 | 2 |
| 2024 | 4 |
| 2025 | 59 |
| 2026 | 173 |

## Method notes

- Bills are grouped by Work IRI; each registry row is one expression (a version, in a language).
- Stage wording is a heuristic read from the title (`كما أحيل` = referred, `كما وافق عليه` = approved by the chamber, `كما رفضه` = rejected, `كما وضع لدى المكتب` = tabled, `تمت الموافقة`/`صادق` = approved). It is not a certified status; typos in the source titles are tolerated by normalisation.
- `approved-in-chamber` means the Chamber of Councillors approved the last version the corpus holds; it does not certify promulgation.
- The pass heuristic is not a vote record: the corpus carries texts and titles, not votes.
- Time in passage is the span between the first and the last dated version of a work, not the constitutional delays.
- Enacted-law matching is cautious (see above); an unmatched bill is not a failed bill, only an unmatched one.

## Limits

- The corpus pipeline is still running: bill coverage is partial and may grow between runs; `meta.total` is never assumed final.
- The bill documents come from the Chamber of Councillors (Arabic edition); the Chamber of Representatives, committee reports and votes are not in the bill slice.
- Titles are the source's own wording, with typos and inconsistent stage phrasing; the stage and pass heuristics inherit that noise.
- A version in the corpus is a text the source published, not necessarily an amendment; article-level diffs between versions are not available yet.
- Election-window counts reflect what the corpus holds for those dates, not what parliament did; old dates are sparse, so the windows around 2011 and 2016 are mostly empty for coverage reasons.
- Enacted-law matching depends on the Bulletin's index entries and their numbers/titles; it is reported as a rate, never forced.
- The corpus API is a live production service; when it is unavailable the script keeps the last good outputs rather than overwriting them with empty data.
