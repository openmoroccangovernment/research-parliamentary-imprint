#!/usr/bin/env python3
"""Parliament's Imprint.

What the Moroccan parliament changes: the bill versions the journal.omg.ma
corpus holds, government bills versus members' bills, time in passage, the
stages visible between versions, and activity around the 2011, 2016 and 2021
elections.

Standard library only (Python 3.12). Reads the read-only corpus API
(JSON:API 1.1) and writes data/versions.csv, data/bills.csv, data/passage.csv
and report.md deterministically: sorted rows, fixed float formats, no
wall-clock timestamps.

    CORPUS_API=https://api.journal.openmoroccangovernment.site python sync.py
"""

from __future__ import annotations

import csv
import gzip
import json
import os
import re
import statistics
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

API = (os.environ.get("CORPUS_API") or "https://api.journal.openmoroccangovernment.site").rstrip("/")
# A pinned corpus dataset (services/datasets of journal.omg.ma): a published directory
# (DATASET_DIR, its latest.json) or a version served at /dataset/{version} (DATASET_VERSION).
DATASET_DIR = os.environ.get("DATASET_DIR") or None
DATASET_VERSION = os.environ.get("DATASET_VERSION") or None
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PAGE_SIZE = 100
TIMEOUT = 60
MAX_PAGES = 10000
USER_AGENT = (
    "research-parliamentary-imprint/1.0 "
    "(+https://github.com/openmoroccangovernment/research-parliamentary-imprint)"
)

# Moroccan parliamentary elections (legislative). The window is symmetric.
ELECTIONS = (
    ("2011", date(2011, 11, 25)),
    ("2016", date(2016, 10, 7)),
    ("2021", date(2021, 9, 8)),
)
WINDOW_DAYS = 180

# The Bulletin's index types that carry enacted laws. `dahir` is where a law's
# promulgating dahir is indexed, `loi` and `dahir-loi` where the law itself is.
ENACTED_TYPES = "loi,dahir,dahir-loi"

CHAMBER_BY_SOURCE = {
    "chambredesconseillers.ma": "chambre-des-conseillers",
    "chambredesrepresentants.ma": "chambre-des-representants",
    "sgg.gov.ma": "bulletin-officiel",
}


# ---------------------------------------------------------------------------
# HTTP and pagination
# ---------------------------------------------------------------------------


class CorpusError(RuntimeError):
    """A source could not be read."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def http_get(url: str, accept: str = "application/vnd.api+json", retries: int = 5) -> bytes:
    headers = {"User-Agent": USER_AGENT, "Accept": accept}
    last: CorpusError | None = None
    for attempt in range(retries):
        request = urllib.request.Request(url, headers=headers)
        delay = 2 * (attempt + 1)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            last = CorpusError(f"HTTP {exc.code} for {url}", exc.code)
            # A missing route or a rejected query will not heal on retry.
            if exc.code in (400, 401, 403, 404, 410):
                break
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    delay = max(delay, float(retry_after))
                except (TypeError, ValueError):
                    delay = max(delay, 15 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = CorpusError(f"{exc} for {url}")
        if attempt + 1 < retries:
            time.sleep(delay)
    raise last or CorpusError(f"could not read {url}")


def get_json(url: str, retries: int = 3):
    return json.loads(http_get(url, retries=retries))


def fetch_collection(path: str, params: dict | None = None):
    """Fully paginate a JSON:API collection, following links.next until null.

    Returns (rows, pages, meta_total). meta.total is whatever the first page
    said: the corpus pipeline is still running, so it is never assumed final.
    """
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params, doseq=True)
    rows: list[dict] = []
    pages = 0
    total = None
    seen: set[str] = set()
    while url and pages < MAX_PAGES:
        if url in seen:
            break
        seen.add(url)
        document = get_json(url)
        if total is None:
            total = (document.get("meta") or {}).get("total")
        data = document.get("data") or []
        if isinstance(data, dict):
            data = [data]
        rows.extend(data)
        pages += 1
        next_link = (document.get("links") or {}).get("next")
        url = urllib.parse.urljoin(url, next_link) if next_link else None
    return rows, pages, total


def probe_bills_endpoint() -> tuple[bool, str]:
    """Probe for a future /bills endpoint: GET it, or read the OpenAPI text.

    The registry path keeps working whether or not it appears.
    """
    try:
        query = urllib.parse.urlencode({"page[size]": 1})
        document = get_json(f"{API}/bills?{query}", retries=1)
        if isinstance(document.get("data"), list):
            return True, "GET /bills answered"
    except CorpusError:
        pass
    try:
        body = http_get(f"{API}/openapi.yaml", accept="text/yaml, text/plain, */*", retries=1)
        if re.search(r"^\s{2}/bills:\s*$", body.decode("utf-8", "replace"), re.MULTILINE):
            return True, "openapi.yaml declares /bills"
    except CorpusError:
        pass
    return False, "absent (registry path used)"


# ---------------------------------------------------------------------------
# Dataset
# ---------------------------------------------------------------------------


def dataset_manifest() -> dict | None:
    """The pinned dataset's manifest, from DATASET_DIR or DATASET_VERSION."""
    if DATASET_DIR:
        with open(os.path.join(DATASET_DIR, "latest.json"), encoding="utf-8") as handle:
            return json.load(handle)
    if DATASET_VERSION:
        return get_json(f"{API}/dataset/{urllib.parse.quote(DATASET_VERSION, safe='')}")
    return None


def dataset_rows(manifest: dict, name: str) -> list[dict]:
    """One table of the pinned dataset, as the database rows it carries."""
    entry = next((table for table in manifest.get("tables") or [] if table["name"] == name), None)
    if entry is None:
        return []
    version = manifest["version"]
    if DATASET_DIR:
        path = os.path.join(DATASET_DIR, version, entry["file"])
        if not os.path.exists(path):
            return []
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]
    url = f"{API}/dataset/{urllib.parse.quote(version, safe='')}/{urllib.parse.quote(entry['file'], safe='')}"
    body = http_get(url, accept="application/gzip")
    return [json.loads(line) for line in body.decode("utf-8").splitlines() if line.strip()]


def registry_resource(row: dict) -> dict:
    """A SourceDocument row as the api's registry resource (the shape norm_row reads)."""
    return {
        "type": "registry",
        "id": f"{row.get('kind')}/{row.get('key')}",
        "attributes": dict(row),
    }


def entry_resource(row: dict) -> dict:
    """An Entry row as the api's entry resource (the shape norm_entry reads)."""
    attributes = dict(row)
    attributes["issue"] = row.get("number")
    return {
        "type": "entries",
        "id": f"{row.get('language')}/{row.get('number')}/{row.get('position')}",
        "attributes": attributes,
    }


# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------


def text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def norm_row(row: dict, origin: str) -> dict:
    attributes = row.get("attributes") or {}
    return {
        "origin": origin,
        "id": text(row.get("id")),
        "kind": text(attributes.get("kind")),
        "key": text(attributes.get("key")),
        "source": text(attributes.get("source")),
        "type": text(attributes.get("type")),
        "name": text(attributes.get("name")),
        "actor": text(attributes.get("actor")),
        "status": text(attributes.get("status")),
        "work": text(attributes.get("work")),
        "expression": text(attributes.get("expression")),
        "language": text(attributes.get("language")),
        "date": text(attributes.get("date"))[:10],
        "version": text(attributes.get("version"))[:10],
        "number": text(attributes.get("number")),
        "title": text(attributes.get("title")),
        "url": text(attributes.get("url")),
    }


def norm_entry(row: dict) -> dict:
    attributes = row.get("attributes") or {}
    return {
        "language": text(attributes.get("language")),
        "issue": text(attributes.get("issue")),
        "position": attributes.get("position") or 0,
        "type": text(attributes.get("type")),
        "text_number": text(attributes.get("textNumber")),
        "date": text(attributes.get("date"))[:10],
        "title": text(attributes.get("title")),
    }


def row_identity(row: dict) -> tuple:
    if row["expression"]:
        return ("expression", row["expression"], row["language"])
    if row["work"]:
        return ("row", row["work"], row["key"], row["version"], row["language"])
    return ("id", row["id"] or row["key"])


def merge_rows(primary: list[dict], secondary: list[dict]) -> list[dict]:
    merged: dict[tuple, dict] = {}
    for row in primary + secondary:
        key = row_identity(row)
        if key not in merged:
            merged[key] = dict(row)
        else:
            for field, value in row.items():
                if value and not merged[key].get(field):
                    merged[key][field] = value
    return list(merged.values())


# ---------------------------------------------------------------------------
# Dates, Arabic normalisation and title heuristics
# ---------------------------------------------------------------------------

DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def parse_date(value: str) -> date | None:
    match = DATE_RE.match(value or "")
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = DIACRITICS.sub("", value)
    value = (
        value.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ٱ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
    )
    value = value.lower()
    value = re.sub(r"[^\w\u0600-\u06FF]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def stage_of(title: str) -> str:
    """A documented heuristic over the title's wording, not a certified status."""
    normalized = normalize_text(title)
    if "رفض" in normalized:
        return "rejected"
    if "وافق" in normalized or "وفق عليه" in normalized or "تمت الموافقه" in normalized or "صادق" in normalized:
        return "approved"
    if "احيل" in normalized:
        return "referred"
    if "وضع" in normalized:
        return "tabled"
    return "unknown"


def subject_of(title: str) -> str:
    """The bill's subject, with the stage suffix the corpus appends removed."""
    for separator in ("—", " - ", "كما "):
        if separator in title:
            title = title.split(separator)[0]
    return title.strip(" -—")


STOPWORDS = {
    # Arabic function and legal words (normalised forms).
    "في", "من", "على", "الى", "عن", "ان", "هذا", "هذه", "ذلك", "التي", "الذي",
    "كما", "مع", "بشان", "رقم", "قانون", "مشروع", "مقترح", "تنظيمي", "المتعلق",
    "المتعلقه", "يتعلق", "بموجب", "ظهير", "شريف", "صادر", "بتاريخ", "المؤرخ",
    "سنه", "لسنه", "للسنه", "مجلس", "المستشارين", "النواب", "الوزراء", "حكومه",
    "المملكه", "المغربيه", "بين", "خلال", "بعد", "قبل", "عند", "كل", "اي", "لا",
    "ما", "هو", "هي", "تم", "تمت", "وقد", "قد", "او", "الموافقه", "وافق", "عليه",
    "احيل", "رفضه", "رفض", "وضع", "لدى", "مكتب", "قراءه", "ثانيه", "اطار",
    "المشروع", "المقترح", "النص", "نص", "الماده", "الفصل", "بشانه", "بشأنه",
    # French and English function and legal words.
    "les", "des", "du", "de", "et", "en", "pour", "sur", "dans", "aux", "au",
    "un", "une", "par", "avec", "est", "sont", "relatif", "relative", "loi",
    "projet", "proposition", "portant", "modifiant", "complete", "completant",
    "modification", "texte", "chambre", "conseillers", "representants",
    "gouvernement", "maroc", "marocain", "marocaine", "que", "qui", "dont",
    "the", "and", "of", "for", "bill", "law", "draft",
}

TOKEN_RE = re.compile(r"[a-z0-9]+|[\u0600-\u06FF]+")


def stem(token: str) -> str:
    if token[:1] in "\u0600\u0601":  # never true; kept explicit for clarity
        return token
    for prefix in ("وال", "بال", "كال", "فال", "لل", "ال"):
        if token.startswith(prefix) and len(token) - len(prefix) >= 3:
            return token[len(prefix):]
    return token


def title_tokens(value: str) -> set[str]:
    tokens = set()
    for token in TOKEN_RE.findall(normalize_text(value)):
        if len(token) < 3 or token in STOPWORDS:
            continue
        token = stem(token)
        if len(token) >= 3 and token not in STOPWORDS:
            tokens.add(token)
    return tokens


def similarity(left: set[str], right: set[str]) -> tuple[float, int]:
    if not left or not right:
        return 0.0, 0
    shared = len(left & right)
    union = len(left | right)
    return (shared / union if union else 0.0), shared


def digit_groups(value: str) -> tuple[str, ...]:
    value = value or ""
    value = value.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    return tuple(str(int(group)) for group in re.findall(r"\d+", value))


def number_key(value: str) -> str:
    groups = digit_groups(value)
    return ".".join(groups) if groups else ""


# ---------------------------------------------------------------------------
# The study
# ---------------------------------------------------------------------------


def group_by_work(rows: list[dict]) -> tuple[dict[str, list[dict]], int]:
    groups: dict[str, list[dict]] = defaultdict(list)
    ungrouped = 0
    for row in rows:
        if row["work"]:
            groups[row["work"]].append(row)
        else:
            ungrouped += 1
    return groups, ungrouped


def classify(names: list[str], titles: list[str]) -> tuple[str, bool]:
    name_text = " ".join(name for name in names if name).lower()
    title_text = " ".join(title for title in titles if title)
    organic = "organique" in name_text or "تنظيمي" in title_text or "organique" in title_text.lower()
    if "proposition" in name_text:
        classification = "members"
    elif "projet" in name_text:
        classification = "government"
    elif "اقتراح" in title_text or "مقترح" in title_text:
        classification = "members"
    elif "مشروع" in title_text:
        classification = "government"
    else:
        classification = "unknown"
    return classification, organic


def build_bill(work: str, rows: list[dict]) -> dict:
    rows = sorted(
        rows,
        key=lambda row: (
            row["version"] or row["date"] or "",
            row["language"],
            row["key"],
            row["expression"],
        ),
    )
    names = sorted({row["name"] for row in rows if row["name"]})
    sources = sorted({row["source"] for row in rows if row["source"]})
    actors = sorted({row["actor"] for row in rows if row["actor"]})
    languages = sorted({row["language"] for row in rows if row["language"]})
    titles = [row["title"] for row in rows if row["title"]]
    classification, organic = classify(names, titles)

    chambers = sorted(
        {actor for actor in actors}
        | {CHAMBER_BY_SOURCE.get(source, source) for source in sources}
    )

    numbers = Counter(row["number"] for row in rows if row["number"])
    number = ""
    if numbers:
        number = sorted(numbers.items(), key=lambda item: (-item[1], item[0]))[0][0]

    dates = [parse_date(row["version"] or row["date"]) for row in rows]
    dates = [day for day in dates if day]
    first_date = min(dates) if dates else None
    last_date = max(dates) if dates else None
    # A duration needs at least two dated versions; one version is no span.
    days = (last_date - first_date).days if len(dates) >= 2 else None

    latest = rows[-1]
    latest_stage = stage_of(latest["title"])
    n_versions = len({row["expression"] or row["key"] or row["id"] for row in rows})

    # The longest subject is the most informative for matching an enacted law.
    subjects = [subject_of(row["title"]) for row in rows if row["title"]]
    match_title = max(subjects, key=len) if subjects else ""

    return {
        "work": work,
        "classification": classification,
        "organic": "yes" if organic else "no",
        "number": number,
        "names": ";".join(names),
        "sources": ";".join(sources),
        "actors": ";".join(actors),
        "chambers": ";".join(chambers),
        "languages": ";".join(languages),
        "n_versions": n_versions,
        "first_date": first_date,
        "last_date": last_date,
        "days": days,
        "latest_title": latest["title"],
        "latest_stage": latest_stage,
        "match_title": match_title,
        "rows": rows,
    }


def match_enacted(bills: list[dict], entries: list[dict]) -> tuple[dict[str, dict], dict[str, dict]]:
    """A cautious match of bills to enacted-law entries.

    In Morocco a law keeps the bill's number, and the Bulletin's entry for its
    promulgating dahir cites it in the title ("بتنفيذ القانون رقم 54.25 ...").
    That citation is the strong signal: a bill's number digit groups must appear
    contiguously in the entry title, plus a Jaccard similarity of at least 0.3
    on distinctive title tokens, the same language, and an entry date not
    before the bill's first version.  Title-only matches are kept as weak
    candidates (at least five shared tokens, similarity 0.6) and are reported
    but never counted in the match rate.  Strong matches claimed by more than
    one bill are marked ambiguous and excluded from the rate.

    Returns (strong_matches, weak_matches).
    """
    usable = [entry for entry in entries if entry["title"] and entry["language"]]
    tokens = [title_tokens(entry["title"]) for entry in usable]
    date_objs = [parse_date(entry["date"]) for entry in usable]

    by_number: dict[str, list[int]] = defaultdict(list)
    by_title_number: dict[tuple, set[int]] = defaultdict(set)
    by_token: dict[str, set[int]] = defaultdict(set)
    for index, entry in enumerate(usable):
        key = number_key(entry["text_number"])
        if key:
            by_number[key].append(index)
        groups = digit_groups(entry["title"])
        for size in (2, 3):
            for start in range(len(groups) - size + 1):
                by_title_number[groups[start:start + size]].add(index)
        for token in tokens[index]:
            by_token[token].add(index)

    strong: dict[str, dict] = {}
    weak: dict[str, dict] = {}
    for bill in bills:
        if not bill["match_title"]:
            continue
        bill_tokens = title_tokens(bill["match_title"])
        if not bill_tokens:
            continue
        languages = set(bill["languages"].split(";")) if bill["languages"] else set()
        bill_groups = digit_groups(bill["number"])
        best = None  # (score, shared, -rank, index, basis)
        best_weak = None

        def consider(index: int, basis: str, rank: int, minimum: float) -> None:
            nonlocal best
            if languages and usable[index]["language"] not in languages:
                return
            if date_objs[index] and bill["first_date"] and date_objs[index] < bill["first_date"]:
                return
            score, shared = similarity(bill_tokens, tokens[index])
            if score < minimum:
                return
            candidate = (score, shared, -rank, index, basis)
            if best is None or candidate[:3] > best[:3]:
                best = candidate

        key = number_key(bill["number"])
        if key:
            for index in by_number.get(key, []):
                consider(index, "number+title", 0, 0.5)
        if len(bill_groups) in (2, 3):
            for index in by_title_number.get(bill_groups, set()):
                consider(index, "number-in-title+title", 0, 0.3)

        counts = Counter()
        for token in bill_tokens:
            for index in by_token.get(token, ()):
                counts[index] += 1
        for index, shared in counts.items():
            if shared < 5:
                continue
            if languages and usable[index]["language"] not in languages:
                continue
            if date_objs[index] and bill["first_date"] and date_objs[index] < bill["first_date"]:
                continue
            score, _ = similarity(bill_tokens, tokens[index])
            if score < 0.6:
                continue
            candidate = (score, shared, index)
            if best_weak is None or candidate[:2] > best_weak[:2]:
                best_weak = candidate

        if best is not None:
            score, shared, _, index, basis = best
            entry = usable[index]
            strong[bill["work"]] = {
                "index": index,
                "basis": basis,
                "similarity": score,
                "shared": shared,
                "number": entry["text_number"],
                "issue": entry["issue"],
                "position": entry["position"],
                "ambiguous": False,
            }
        elif best_weak is not None:
            score, shared, index = best_weak
            entry = usable[index]
            weak[bill["work"]] = {
                "index": index,
                "basis": "title",
                "similarity": score,
                "shared": shared,
                "number": entry["text_number"],
                "issue": entry["issue"],
                "position": entry["position"],
                "ambiguous": False,
            }

    claims: dict[int, list[str]] = defaultdict(list)
    for work, match in strong.items():
        claims[match["index"]].append(work)
    for match in strong.values():
        if len(claims[match["index"]]) > 1:
            match["ambiguous"] = True
    return strong, weak


def outcome_of(bill: dict, match: dict | None) -> str:
    if match and not match["ambiguous"]:
        return "enacted-match"
    if bill["latest_stage"] == "approved":
        return "approved-in-chamber"
    if bill["latest_stage"] == "rejected":
        return "rejected-in-chamber"
    if bill["latest_stage"] == "referred":
        return "pending"
    if bill["latest_stage"] == "tabled":
        return "tabled"
    return "unknown"


def enacted_label(work: str, matches: dict, weak_matches: dict) -> str:
    match = matches.get(work)
    if match:
        return "ambiguous" if match["ambiguous"] else "yes"
    return "weak" if work in weak_matches else "no"


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------


def fmt_number(value) -> str:
    if value is None:
        return ""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.1f}"


def fmt_float(value, digits: int = 1) -> str:
    if value is None:
        return ""
    return f"{value:.{digits}f}"


def md_table(headers: list[str], rows: list[list]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in rows:
        cells = [str(cell).replace("|", "\\|") for cell in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def percentile(values: list[int], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def write_report(study: dict, sources: dict) -> str:
    bills = study["bills"]
    versions = study["versions"]
    matches = study["matches"]

    lines: list[str] = []
    lines.append("# Parliament's Imprint")
    lines.append("")
    lines.append(
        "What the Moroccan parliament changes: government bills versus members' "
        "bills, the versions between them, time in passage, and activity around "
        "the 2011, 2016 and 2021 elections."
    )
    lines.append("")
    if study["as_of"]:
        lines.append(
            f"As of {study['as_of']}: the latest bill version date the corpus holds. "
            "The corpus pipeline is still running, so counts are not final."
        )
        lines.append("")

    lines.append("## Data used")
    lines.append("")
    if sources.get("dataset_version"):
        lines.append(
            f"- Dataset: `{sources['dataset_version']}` (pinned; cut "
            f"{sources.get('dataset_as_of') or 'unknown'}), read instead of the api."
        )
        lines.append(
            "- Bills: the dataset's `source-documents` where type is bill "
            f"({sources['registry_rows']} rows)."
        )
        lines.append(
            f"- Enacted laws: the dataset's `entries` filtered to `{ENACTED_TYPES}` "
            f"({sources['entries_rows']} rows)."
        )
    else:
        lines.append(f"- Corpus API: `{API}` (read-only, JSON:API 1.1).")
        lines.append(
            "- Bills: `/registry?filter[type]=bill`, fully paginated "
            f"({sources['registry_rows']} rows over {sources['registry_pages']} pages; "
            f"`meta.total` said {fmt_number(sources['registry_total'])})."
        )
        lines.append(
            f"- `/bills` endpoint: {sources['bills_note']}; the script probes for it "
            "and would use it when it appears, while the registry path keeps working."
        )
        if sources["entries_error"]:
            lines.append(
                f"- Enacted laws: `/entries` was unavailable this run ({sources['entries_error']}); "
                "no matching was attempted."
            )
        else:
            lines.append(
                f"- Enacted laws: `/entries` filtered to the Bulletin's law-carrying index "
                f"types (`{ENACTED_TYPES}`), fully paginated "
                f"({sources['entries_rows']} rows over {sources['entries_pages']} pages; "
                f"`meta.total` said {fmt_number(sources['entries_total'])})."
            )
        if sources["counts_total"] is not None:
            lines.append(
                f"- Registry counts: {fmt_number(sources['counts_total'])} documents across the corpus."
            )
    lines.append(
        "- Elections: the parliamentary elections of 25 November 2011, 7 October 2016 "
        "and 8 September 2021; activity windows of 180 days on each side."
    )
    lines.append("")

    if study["availability"]:
        lines.append("## Availability this run")
        lines.append("")
        lines.append(md_table(["source", "status"], study["availability"]))
        lines.append("")

    if not bills:
        lines.append("## Bills")
        lines.append("")
        lines.append(
            "No bill documents were available this run, so the study is empty. "
            "The outputs are still valid (headers only)."
        )
        lines.append("")
        lines.append("## Limits")
        lines.append("")
        lines.extend(LIMITS)
        lines.append("")
        return "\n".join(lines)

    lines.append("## Bills")
    lines.append("")
    by_class = Counter(bill["classification"] for bill in bills)
    class_rows = []
    for classification in ("government", "members", "unknown"):
        group = [bill for bill in bills if bill["classification"] == classification]
        if not group and classification == "unknown":
            continue
        durations = [bill["days"] for bill in group if bill["days"] is not None]
        versions_per_bill = [bill["n_versions"] for bill in group]
        class_rows.append(
            [
                classification,
                len(group),
                sum(bill["n_versions"] for bill in group),
                fmt_number(statistics.median(versions_per_bill)) if versions_per_bill else "",
                len(durations),
                fmt_number(statistics.median(durations)) if durations else "",
            ]
        )
    lines.append(
        md_table(
            ["classification", "bills", "versions", "median versions", "with duration", "median days"],
            class_rows,
        )
    )
    lines.append("")
    organic = [bill for bill in bills if bill["organic"] == "yes"]
    lines.append(
        f"Organic variants: {len(organic)} bill(s) "
        f"({sum(1 for bill in organic if bill['classification'] == 'government')} government, "
        f"{sum(1 for bill in organic if bill['classification'] == 'members')} members). "
        f"Ungrouped bill rows (no Work IRI): {study['ungrouped']}."
    )
    lines.append("")

    lines.append("## Versions and passage")
    lines.append("")
    versions_per_bill = [bill["n_versions"] for bill in bills]
    durations = [bill["days"] for bill in bills if bill["days"] is not None]
    lines.append(
        md_table(
            ["measure", "value"],
            [
                ["bills (works)", len(bills)],
                ["bill version rows", len(versions)],
                ["versions per bill: median", fmt_number(statistics.median(versions_per_bill))],
                ["versions per bill: mean", fmt_float(statistics.mean(versions_per_bill))],
                ["versions per bill: max", max(versions_per_bill)],
                ["bills with one version", sum(1 for count in versions_per_bill if count == 1)],
                ["bills with a duration (>=2 dated versions)", len(durations)],
                ["days first-to-last: median", fmt_number(statistics.median(durations)) if durations else ""],
                ["days first-to-last: mean", fmt_float(statistics.mean(durations)) if durations else ""],
                ["days first-to-last: p25", fmt_number(percentile(durations, 0.25))],
                ["days first-to-last: p75", fmt_number(percentile(durations, 0.75))],
                ["days first-to-last: max", max(durations) if durations else ""],
            ],
        )
    )
    lines.append("")

    language_rows = []
    language_sets = Counter(bill["languages"] or "(none)" for bill in bills)
    version_languages = Counter(row["language"] or "(none)" for row in versions)
    for languages, count in sorted(language_sets.items()):
        language_rows.append([languages, count, version_languages.get(languages, "")])
    lines.append("Language coverage of bills (languages per bill):")
    lines.append("")
    lines.append(md_table(["languages", "bills", "version rows in that exact set"], language_rows))
    lines.append("")

    lines.append("## Stages on the latest version")
    lines.append("")
    stage_counts = Counter(bill["latest_stage"] for bill in bills)
    lines.append(
        md_table(
            ["stage (heuristic)", "bills"],
            [[stage, stage_counts.get(stage, 0)] for stage in ("approved", "rejected", "referred", "tabled", "unknown")],
        )
    )
    lines.append("")
    outcome_counts = Counter(study["outcomes"].values())
    lines.append("Outcome heuristic (latest version wording, or an enacted-law match):")
    lines.append("")
    lines.append(
        md_table(
            ["outcome", "bills"],
            [[outcome, outcome_counts.get(outcome, 0)] for outcome in
             ("enacted-match", "approved-in-chamber", "rejected-in-chamber", "pending", "tabled", "unknown")],
        )
    )
    lines.append("")

    lines.append("## Enacted-law matching")
    lines.append("")
    matched = [bill for bill in bills if bill["work"] in matches and not matches[bill["work"]]["ambiguous"]]
    ambiguous = [bill for bill in bills if bill["work"] in matches and matches[bill["work"]]["ambiguous"]]
    weak = [bill for bill in bills if bill["work"] in study["weak_matches"]]
    with_number = [bill for bill in bills if bill["number"]]
    number_matched = [bill for bill in matched if matches[bill["work"]]["basis"].startswith("number")]
    title_matched = [bill for bill in matched if matches[bill["work"]]["basis"] == "title"]
    entries_with_number = study["entries_with_number"]
    lines.append(
        md_table(
            ["measure", "value"],
            [
                ["enacted-law entries read", study["entries_count"]],
                ["entries with a text number", entries_with_number],
                ["bills", len(bills)],
                ["bills with a number", len(with_number)],
                ["matched by the bill number in the entry title", len(number_matched)],
                ["matched by exact number + title", len([bill for bill in matched if matches[bill["work"]]["basis"] == "number+title"])],
                ["ambiguous matches (excluded)", len(ambiguous)],
                ["weak title-only candidates (excluded)", len(weak)],
                ["match rate over all bills", f"{len(matched) / len(bills):.1%}"],
                [
                    "match rate over bills with a number",
                    f"{len(number_matched) / len(with_number):.1%}" if with_number else "n/a",
                ],
            ],
        )
    )
    lines.append("")
    lines.append(
        "A law keeps the bill's number in Morocco, and the Bulletin's entry for the "
        "promulgating dahir cites it (\"بتنفيذ القانون رقم 54.25 ...\"). A strong match "
        "therefore needs the bill's number in the entry title, a title similarity of "
        "at least 0.3, the same language, and an entry date after the bill's first "
        "version. Title-only candidates are reported as weak and never counted; a "
        "match claimed by more than one bill is ambiguous and excluded."
    )
    if matched:
        lines.append("")
        lines.append(
            md_table(
                ["bill", "classification", "enacted number", "issue", "basis", "similarity"],
                [
                    [
                        bill["work"],
                        bill["classification"],
                        matches[bill["work"]]["number"],
                        matches[bill["work"]]["issue"],
                        matches[bill["work"]]["basis"],
                        fmt_float(matches[bill["work"]]["similarity"], 3),
                    ]
                    for bill in sorted(matched, key=lambda item: item["work"])
                ],
            )
        )
    lines.append("")

    lines.append("## Election windows")
    lines.append("")
    lines.append(
        f"Bill version activity in the {WINDOW_DAYS} days before and after each "
        "parliamentary election (by version date):"
    )
    lines.append("")
    lines.append(
        md_table(
            ["election", "date", "versions before", "versions after", "bills first seen before", "bills first seen after"],
            [
                [label, day, before, after, first_before, first_after]
                for label, day, before, after, first_before, first_after in study["elections"]
            ],
        )
    )
    lines.append("")
    lines.append("Versions per year:")
    lines.append("")
    lines.append(md_table(["year", "version rows"], [[year, count] for year, count in study["years"]]))
    lines.append("")

    lines.append("## Method notes")
    lines.append("")
    lines.extend(METHOD_NOTES)
    lines.append("")

    lines.append("## Limits")
    lines.append("")
    lines.extend(LIMITS)
    lines.append("")
    return "\n".join(lines)


METHOD_NOTES = [
    "- Bills are grouped by Work IRI; each registry row is one expression (a version, in a language).",
    "- Stage wording is a heuristic read from the title (`كما أحيل` = referred, `كما وافق عليه` = approved by the chamber, `كما رفضه` = rejected, `كما وضع لدى المكتب` = tabled, `تمت الموافقة`/`صادق` = approved). It is not a certified status; typos in the source titles are tolerated by normalisation.",
    "- `approved-in-chamber` means the Chamber of Councillors approved the last version the corpus holds; it does not certify promulgation.",
    "- The pass heuristic is not a vote record: the corpus carries texts and titles, not votes.",
    "- Time in passage is the span between the first and the last dated version of a work, not the constitutional delays.",
    "- Enacted-law matching is cautious (see above); an unmatched bill is not a failed bill, only an unmatched one.",
]

LIMITS = [
    "- The corpus pipeline is still running: bill coverage is partial and may grow between runs; `meta.total` is never assumed final.",
    "- The bill documents come from the Chamber of Councillors (Arabic edition); the Chamber of Representatives, committee reports and votes are not in the bill slice.",
    "- Titles are the source's own wording, with typos and inconsistent stage phrasing; the stage and pass heuristics inherit that noise.",
    "- A version in the corpus is a text the source published, not necessarily an amendment; article-level diffs between versions are not available yet.",
    "- Election-window counts reflect what the corpus holds for those dates, not what parliament did; old dates are sparse, so the windows around 2011 and 2016 are mostly empty for coverage reasons.",
    "- Enacted-law matching depends on the Bulletin's index entries and their numbers/titles; it is reported as a rate, never forced.",
    "- The corpus API is a live production service; when it is unavailable the script keeps the last good outputs rather than overwriting them with empty data.",
]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def csv_has_rows(path: Path) -> bool:
    try:
        with path.open(encoding="utf-8") as handle:
            return sum(1 for _ in handle) > 1
    except OSError:
        return False


def main() -> int:
    DATA.mkdir(parents=True, exist_ok=True)

    sources = {
        "registry_rows": 0,
        "registry_pages": 0,
        "registry_total": None,
        "registry_error": None,
        "entries_rows": 0,
        "entries_pages": 0,
        "entries_total": None,
        "entries_error": None,
        "bills_present": False,
        "bills_note": "",
        "counts_total": None,
        "counts_error": None,
        "dataset_version": None,
        "dataset_as_of": None,
    }
    availability = []

    dataset = None
    if DATASET_DIR or DATASET_VERSION:
        try:
            dataset = dataset_manifest()
        except (OSError, json.JSONDecodeError, CorpusError) as exc:
            sources["registry_error"] = f"dataset: {exc}"
        if dataset:
            sources["dataset_version"] = dataset.get("version")
            sources["dataset_as_of"] = dataset.get("asOf")
            availability.append(
                ["corpus dataset", f"{dataset.get('version')} (cut {dataset.get('asOf')})"]
            )

    # Bills: the registry path is the one that keeps working.
    registry_raw: list[dict] = []
    if dataset:
        registry_raw = [
            registry_resource(row)
            for row in dataset_rows(dataset, "source-documents")
            if (row.get("type") or "") == "bill"
        ]
        sources.update(
            registry_rows=len(registry_raw), registry_pages=0, registry_total=len(registry_raw)
        )
        availability.append(
            ["dataset source-documents (type=bill)", f"ok ({len(registry_raw)} rows)"]
        )
    else:
        try:
            registry_raw, pages, total = fetch_collection(
                "/registry",
                {"filter[type]": "bill", "page[size]": PAGE_SIZE, "sort": "kind,key"},
            )
            sources.update(registry_rows=len(registry_raw), registry_pages=pages, registry_total=total)
            availability.append(["/registry?filter[type]=bill", f"ok ({len(registry_raw)} rows)"])
        except CorpusError as exc:
            sources["registry_error"] = str(exc)
            availability.append(["/registry?filter[type]=bill", f"unavailable: {exc}"])
            if csv_has_rows(DATA / "bills.csv"):
                print(
                    "sync: /registry is unavailable and data/bills.csv holds the last good "
                    "outputs; keeping them instead of overwriting them with empty data.",
                    file=sys.stderr,
                )
                return 1

    # A future /bills endpoint, probed every run that reads the api.
    bills_raw: list[dict] = []
    if dataset:
        sources["bills_note"] = "not probed (pinned dataset)"
        availability.append(["/bills", sources["bills_note"]])
    else:
        bills_present, bills_note = probe_bills_endpoint()
        sources["bills_present"] = bills_present
        sources["bills_note"] = bills_note
        availability.append(["/bills", "ok" if bills_present else bills_note])
        if bills_present:
            try:
                bills_raw, _, _ = fetch_collection("/bills", {"page[size]": PAGE_SIZE})
            except CorpusError as exc:
                sources["bills_note"] = f"declared but unreadable ({exc}); registry path used"
                availability[-1] = ["/bills", sources["bills_note"]]

    # Enacted laws: optional for the primary study, required only for matching.
    entries_raw: list[dict] = []
    if dataset:
        wanted = set(ENACTED_TYPES.split(","))
        entries_raw = [
            entry_resource(row)
            for row in dataset_rows(dataset, "entries")
            if (row.get("type") or "") in wanted
        ]
        sources.update(
            entries_rows=len(entries_raw), entries_pages=0, entries_total=len(entries_raw)
        )
        availability.append(
            ["dataset entries (law-carrying types)", f"ok ({len(entries_raw)} rows)"]
        )
    else:
        try:
            entries_raw, pages, total = fetch_collection(
                "/entries",
                {"filter[type]": ENACTED_TYPES, "page[size]": PAGE_SIZE, "sort": "issue,position"},
            )
            sources.update(entries_rows=len(entries_raw), entries_pages=pages, entries_total=total)
            availability.append(["/entries (law-carrying types)", f"ok ({len(entries_raw)} rows)"])
        except CorpusError as exc:
            sources["entries_error"] = str(exc)
            availability.append(["/entries (law-carrying types)", f"unavailable: {exc}"])
            if csv_has_rows(DATA / "bills.csv"):
                print(
                    "sync: /entries is unavailable and data/bills.csv holds the last good "
                    "outputs; keeping them instead of dropping the matching section.",
                    file=sys.stderr,
                )
                return 1

    counts_raw = None
    if dataset:
        availability.append(["/registry/counts", "skipped (pinned dataset)"])
    else:
        try:
            counts_document = get_json(f"{API}/registry/counts")
            counts_raw = counts_document
            sources["counts_total"] = (counts_document.get("meta") or {}).get("total")
            availability.append(["/registry/counts", "ok"])
        except CorpusError as exc:
            sources["counts_error"] = str(exc)
            availability.append(["/registry/counts", f"unavailable: {exc}"])

    # Normalise and group.
    rows = merge_rows(
        [norm_row(row, "registry") for row in registry_raw],
        [norm_row(row, "bills") for row in bills_raw],
    )
    groups, ungrouped = group_by_work(rows)
    bills = [build_bill(work, group) for work, group in sorted(groups.items())]

    entries = [norm_entry(row) for row in entries_raw]
    if entries:
        matches, weak_matches = match_enacted(bills, entries)
    else:
        matches, weak_matches = {}, {}

    outcomes = {bill["work"]: outcome_of(bill, matches.get(bill["work"])) for bill in bills}
    as_of_dates = [bill["last_date"] for bill in bills if bill["last_date"]]
    as_of = max(as_of_dates).isoformat() if as_of_dates else ""

    version_dates = [
        day
        for bill in bills
        for day in [parse_date(row["version"] or row["date"]) for row in bill["rows"]]
        if day
    ]
    first_dates = [bill["first_date"] for bill in bills if bill["first_date"]]
    elections = []
    for label, day in ELECTIONS:
        start = day - timedelta(days=WINDOW_DAYS)
        end = day + timedelta(days=WINDOW_DAYS)
        elections.append(
            (
                label,
                day.isoformat(),
                sum(1 for value in version_dates if start <= value < day),
                sum(1 for value in version_dates if day <= value < end),
                sum(1 for value in first_dates if start <= value < day),
                sum(1 for value in first_dates if day <= value < end),
            )
        )
    years = sorted(Counter(day.year for day in version_dates).items())

    study = {
        "bills": bills,
        "versions": [row for bill in bills for row in bill["rows"]],
        "matches": matches,
        "weak_matches": weak_matches,
        "outcomes": outcomes,
        "ungrouped": ungrouped,
        "entries_count": len(entries),
        "entries_with_number": sum(1 for entry in entries if number_key(entry["text_number"])),
        "as_of": as_of,
        "elections": elections,
        "years": years,
        "availability": availability if any(
            "unavailable" in str(item[1]) for item in availability
        ) else [],
    }

    # data/versions.csv
    version_rows = []
    for bill in bills:
        for row in bill["rows"]:
            version_rows.append(
                {
                    "work": bill["work"],
                    "expression": row["expression"],
                    "language": row["language"],
                    "version_date": row["version"] or row["date"],
                    "document_date": row["date"],
                    "number": row["number"],
                    "title": row["title"],
                    "source": row["source"],
                    "status": row["status"],
                    "stage_heuristic": stage_of(row["title"]),
                    "url": row["url"],
                }
            )
    version_rows.sort(
        key=lambda row: (
            row["work"],
            row["version_date"],
            row["language"],
            row["expression"],
            row["title"],
        )
    )
    write_csv(
        DATA / "versions.csv",
        ["work", "expression", "language", "version_date", "document_date", "number",
         "title", "source", "status", "stage_heuristic", "url"],
        version_rows,
    )

    # data/bills.csv
    bill_rows = []
    for bill in bills:
        match = matches.get(bill["work"])
        weak = weak_matches.get(bill["work"])
        shown = match or weak
        bill_rows.append(
            {
                "work": bill["work"],
                "classification": bill["classification"],
                "organic": bill["organic"],
                "number": bill["number"],
                "names": bill["names"],
                "sources": bill["sources"],
                "actors": bill["actors"],
                "chambers": bill["chambers"],
                "languages": bill["languages"],
                "n_versions": bill["n_versions"],
                "first_version": bill["first_date"].isoformat() if bill["first_date"] else "",
                "last_version": bill["last_date"].isoformat() if bill["last_date"] else "",
                "days_in_passage": "" if bill["days"] is None else bill["days"],
                "latest_title": bill["latest_title"],
                "latest_stage": bill["latest_stage"],
                "outcome_heuristic": outcomes[bill["work"]],
                "enacted_match": enacted_label(bill["work"], matches, weak_matches),
                "enacted_number": shown["number"] if shown else "",
                "enacted_issue": shown["issue"] if shown else "",
                "enacted_position": shown["position"] if shown else "",
                "match_basis": shown["basis"] if shown else "",
                "match_similarity": fmt_float(shown["similarity"], 3) if shown else "",
                "match_ambiguous": "yes" if match and match["ambiguous"] else "no",
            }
        )
    write_csv(
        DATA / "bills.csv",
        ["work", "classification", "organic", "number", "names", "sources", "actors",
         "chambers", "languages", "n_versions", "first_version", "last_version",
         "days_in_passage", "latest_title", "latest_stage", "outcome_heuristic",
         "enacted_match", "enacted_number", "enacted_issue", "enacted_position",
         "match_basis", "match_similarity", "match_ambiguous"],
        bill_rows,
    )

    # data/passage.csv
    passage_rows = [
        {
            "work": bill["work"],
            "classification": bill["classification"],
            "organic": bill["organic"],
            "n_versions": bill["n_versions"],
            "first_version": bill["first_date"].isoformat(),
            "last_version": bill["last_date"].isoformat(),
            "days_in_passage": bill["days"],
            "outcome_heuristic": outcomes[bill["work"]],
            "enacted_match": enacted_label(bill["work"], matches, weak_matches),
        }
        for bill in bills
        if bill["days"] is not None
    ]
    passage_rows.sort(key=lambda row: (-row["days_in_passage"], row["work"]))
    write_csv(
        DATA / "passage.csv",
        ["work", "classification", "organic", "n_versions", "first_version",
         "last_version", "days_in_passage", "outcome_heuristic", "enacted_match"],
        passage_rows,
    )

    report = write_report(study, sources)
    (ROOT / "report.md").write_text(report.rstrip() + "\n", encoding="utf-8")

    print(
        f"sync: {len(bills)} bills, {len(version_rows)} versions, "
        f"{len(passage_rows)} with a duration, {len(matches)} enacted-law match(es); "
        f"{len(entries)} law entries read."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
