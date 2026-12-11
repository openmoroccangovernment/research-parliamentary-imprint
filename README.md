# research-parliamentary-imprint

**Parliament's Imprint** - what the Moroccan parliament actually changes.
The study reads the journal.omg.ma corpus (the open Moroccan legal corpus) and
writes a reproducible report on bill versions, government versus members'
bills, time in passage, and activity around elections.

The full brief is in [BRIEF.md](BRIEF.md); the generated study is in
[report.md](report.md).

## Run

Python 3.12, standard library only.

```sh
python sync.py
```

`CORPUS_API` overrides the corpus API base (default
`https://api.journal.openmoroccangovernment.site`). The script paginates the
JSON:API collections itself and writes `data/versions.csv`, `data/bills.csv`,
`data/passage.csv` and `report.md`. Re-running on unchanged data produces no
diff.

A pinned corpus dataset can feed it instead of the API (the version is then
recorded in the report):

```sh
DATASET_VERSION=v20261211T005423Z python sync.py   # through /dataset/{version}
DATASET_DIR=/tmp/datasets python sync.py            # a local publication (its latest.json)
```

A daily GitHub Actions workflow (`.github/workflows/sync.yml`) runs the sync
and commits the outputs when they changed; it can also be dispatched by hand.

## Data source

The read-only corpus API of journal.omg.ma, JSON:API 1.1: `/registry` (bill
documents, `filter[type]=bill`), `/registry/counts` and `/entries` (the
Bulletin officiel index). The script also probes for a future `/bills`
endpoint and uses it automatically when it appears, while the registry path
keeps working.

## Layout

```
sync.py                     the study: fetch, compute, write
report.md                   the generated report
data/versions.csv           one row per bill version
data/bills.csv              one row per bill (work)
data/passage.csv            bills with a measurable passage time
BRIEF.md                    question, method, data, outputs, partners, limits
backoffice.json             the research-project entry payload for the site
.github/workflows/sync.yml  daily sync and commit
```

## Notes

- The corpus pipeline is still running; counts are not final.
- Stage and outcome labels are heuristics over title wording, not certified
  statuses.
- If the corpus API is unavailable, the script keeps the last good outputs
  rather than committing empty data.
