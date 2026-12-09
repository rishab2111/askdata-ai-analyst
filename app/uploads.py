"""
Bring your own data: turn uploaded files (CSV, Excel, JSON, Parquet) into a SQLite
database the agent can query.

    tables = load_files([("sales.csv", raw_bytes)], Path("data/uploads/abc.db"))

What it does to each file, and why:
  * one table per file (one per sheet for Excel), with a clean snake_case name
  * column names cleaned to snake_case, so the LLM can write SQL without quoting;
    the ORIGINAL header is kept as a comment in the schema the LLM reads
  * text that is really numbers ("1,299", "₹450", "12%") is converted to numbers
  * text that is really dates ("03/01/2024", "2024-01-03 10:00") becomes 'YYYY-MM-DD'
  * every column comment lists a few example values: the single biggest help for
    writing correct WHERE clauses on someone else's data

The database is written once, then only ever opened read-only by the agent.
"""

from __future__ import annotations

import io
import json
import re
import sqlite3
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

ALLOWED_EXT = {".csv", ".tsv", ".txt", ".xlsx", ".xls", ".json", ".parquet"}
MAX_FILES = 10
MAX_ROWS = 1_000_000
MAX_COLS = 200
RESERVED = {"select", "from", "where", "group", "order", "by", "table", "index", "limit", "join", "values",
            "insert", "update", "delete", "case", "when", "then", "else", "end", "and", "or", "not", "null"}


class UploadError(ValueError):
    pass


@dataclass
class TableInfo:
    name: str
    source: str  # "sales.xlsx › Sheet1"
    rows: int
    columns: list[tuple[str, str, str]]  # (clean name, original header, kind: number | date | text)
    fixes: list[str] = field(default_factory=list)


# ---------------- names ----------------
def snake(text: str, fallback: str = "col") -> str:
    s = re.sub(r"[^0-9a-zA-Z]+", "_", str(text)).strip("_").lower()
    s = re.sub(r"_+", "_", s)
    if not s:
        s = fallback
    if s[0].isdigit():
        s = f"{fallback}_{s}"
    if s in RESERVED:
        s = f"{s}_"
    return s[:60]


def _unique(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for n in names:
        if n in seen:
            seen[n] += 1
            n = f"{n}_{seen[n]}"
        else:
            seen[n] = 1
        out.append(n)
    return out


# ---------------- reading ----------------
def _read_text_table(raw: bytes, sep: str | None) -> pd.DataFrame:
    last: Exception | None = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
        except UnicodeDecodeError as e:
            last = e
            continue
        try:
            if sep:
                return pd.read_csv(io.StringIO(text), sep=sep)
            return pd.read_csv(io.StringIO(text), sep=None, engine="python")  # sniff , ; | or tab
        except Exception as e:  # malformed CSV
            last = e
    raise UploadError(f"Could not read this as a CSV file ({last})")


def read_file(filename: str, raw: bytes) -> list[tuple[str, pd.DataFrame]]:
    """Return (label, dataframe) pairs: one per table in the file."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise UploadError(f"{filename}: unsupported file type. Use CSV, Excel, JSON or Parquet.")
    if not raw:
        raise UploadError(f"{filename} is empty")
    stem = Path(filename).stem
    if ext in (".csv", ".txt"):
        return [(stem, _read_text_table(raw, None))]
    if ext == ".tsv":
        return [(stem, _read_text_table(raw, "\t"))]
    if ext in (".xlsx", ".xls"):
        try:
            sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None)
        except Exception as e:
            raise UploadError(f"{filename}: could not read the Excel file ({e})") from e
        sheets = {k: v for k, v in sheets.items() if not v.dropna(how="all").empty}
        if not sheets:
            raise UploadError(f"{filename}: every sheet is empty")
        if len(sheets) == 1:
            return [(stem, next(iter(sheets.values())))]
        return [(f"{stem} {name}", df) for name, df in sheets.items()]
    if ext == ".parquet":
        return [(stem, pd.read_parquet(io.BytesIO(raw)))]
    # JSON: a list of records, {"key": [records]}, or JSON lines
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        try:
            return [(stem, pd.read_json(io.BytesIO(raw), lines=True))]
        except ValueError as e:
            raise UploadError(f"{filename}: not valid JSON") from e
    if isinstance(data, dict):
        lists = {k: v for k, v in data.items() if isinstance(v, list) and v and isinstance(v[0], dict)}
        if lists:
            return [(f"{stem} {k}" if len(lists) > 1 else stem, pd.json_normalize(v)) for k, v in lists.items()]
        data = [data]
    if not isinstance(data, list) or not data:
        raise UploadError(f"{filename}: expected a list of records")
    return [(stem, pd.json_normalize(data))]


# ---------------- cleaning ----------------
_NUM_JUNK = re.compile(r"[,\s₹$€£¥%]|^(rs\.?|inr|usd)", re.I)


def _as_number(s: pd.Series) -> pd.Series | None:
    """'1,299' / '₹450' / '12%' / '(30)' -> numbers, if (almost) every non-empty value converts."""
    text = s.dropna().astype(str).str.strip()
    text = text[text != ""]
    if text.empty:
        return None
    cleaned = text.str.replace(r"^\((.*)\)$", r"-\1", regex=True).str.replace(_NUM_JUNK, "", regex=True)
    num = pd.to_numeric(cleaned, errors="coerce")
    if num.notna().mean() < 0.97:
        return None
    full = s.astype(str).str.strip().str.replace(r"^\((.*)\)$", r"-\1", regex=True).str.replace(_NUM_JUNK, "", regex=True)
    return pd.to_numeric(full, errors="coerce")


def _day_first(text: pd.Series) -> bool:
    """Is 03/01/2025 the 3rd of January or the 1st of March? Look for proof (a 13+ in either place).
    With no proof either way, assume day-first: the convention in India and most of the world."""
    parts = text.str.extract(r"^\s*(\d{1,2})[-/.](\d{1,2})[-/.]\d{2,4}").dropna().astype(int)
    if parts.empty:
        return False  # ISO dates (2025-01-03) or month names: dayfirst does not matter
    if (parts[1] > 12).any() and not (parts[0] > 12).any():
        return False  # e.g. 01/15/2025 -> US style
    return True


def _as_date(s: pd.Series, name: str) -> pd.Series | None:
    text = s.dropna().astype(str).str.strip()
    text = text[text != ""]
    if text.empty or text.str.len().median() < 6 or text.str.fullmatch(r"-?\d+(\.\d+)?").mean() > 0.5:
        return None  # plain numbers are not dates
    if not (re.search(r"date|time|day|month|created|updated|_at$|_on$|dob|period", name, re.I)
            or text.str.contains(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}").mean() > 0.9):
        return None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(s, errors="coerce", dayfirst=_day_first(text), format="mixed")
    if parsed.notna().sum() < 0.95 * len(text):
        return None
    has_time = (parsed.dropna().dt.time.astype(str) != "00:00:00").any()
    return parsed.dt.strftime("%Y-%m-%d %H:%M:%S" if has_time else "%Y-%m-%d")


def clean_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, list[tuple[str, str, str]], list[str]]:
    df = df.dropna(how="all").dropna(axis=1, how="all").copy()
    fixes: list[str] = []
    if df.shape[1] > MAX_COLS:
        raise UploadError(f"Too many columns ({df.shape[1]}); the limit is {MAX_COLS}")
    if len(df) > MAX_ROWS:
        raise UploadError(f"Too many rows ({len(df):,}); the limit is {MAX_ROWS:,}")
    originals = [str(c) if not str(c).startswith("Unnamed:") else "" for c in df.columns]
    names = _unique([snake(o, f"column_{i + 1}") for i, o in enumerate(originals)])
    df.columns = names
    renamed = sum(1 for o, n in zip(originals, names) if o != n)
    if renamed:
        fixes.append(f"Renamed {renamed} column header{'s' if renamed > 1 else ''} to SQL-friendly names")
    kinds = []
    for col, orig in zip(names, originals):
        s = df[col]
        if pd.api.types.is_bool_dtype(s):
            df[col] = s.astype("Int64")
            kinds.append("number")
        elif pd.api.types.is_numeric_dtype(s):
            kinds.append("number")
        elif pd.api.types.is_datetime64_any_dtype(s):
            has_time = (s.dropna().dt.time.astype(str) != "00:00:00").any()
            df[col] = s.dt.strftime("%Y-%m-%d %H:%M:%S" if has_time else "%Y-%m-%d")
            kinds.append("date")
        else:
            s = s.where(s.isna(), s.astype(str).str.strip())
            s = s.replace("", None)
            num = _as_number(s)
            if num is not None:
                df[col] = num
                kinds.append("number")
                fixes.append(f"'{orig or col}': text like '{s.dropna().iloc[0]}' converted to numbers")
                continue
            date = _as_date(s, orig or col)
            if date is not None:
                df[col] = date
                kinds.append("date")
                fixes.append(f"'{orig or col}': dates standardised to YYYY-MM-DD")
                continue
            df[col] = s
            kinds.append("text")
    before = len(df)
    df = df.drop_duplicates()
    if len(df) < before:
        fixes.append(f"Removed {before - len(df):,} exact duplicate row{'s' if before - len(df) > 1 else ''}")
    return df, list(zip(names, originals, kinds)), fixes


# ---------------- writing ----------------
def _comment(df: pd.DataFrame, col: str, orig: str, kind: str) -> str:
    s = df[col].dropna()
    bits = []
    if orig and orig != col:
        bits.append(f'original header "{orig}"')
    if kind == "text" and not s.empty:
        top = s.astype(str).value_counts().head(4).index
        bits.append(f"{s.nunique():,} distinct, e.g. " + ", ".join(f"'{v[:30]}'" for v in top))
    elif kind == "number" and not s.empty:
        bits.append(f"{s.min():,.4g} to {s.max():,.4g}")
    elif kind == "date" and not s.empty:
        bits.append(f"{s.min()} to {s.max()}")
    if len(s) < len(df):
        bits.append(f"{len(df) - len(s):,} empty")
    return "; ".join(bits).replace("\n", " ").replace("--", "-")


def _sql_type(s: pd.Series, kind: str) -> str:
    if kind != "number":
        return "TEXT"
    v = s.dropna()
    return "INTEGER" if v.empty or (v % 1 == 0).all() else "REAL"


def load_files(files: list[tuple[str, bytes]], db_path: Path) -> list[TableInfo]:
    if not files:
        raise UploadError("No files uploaded")
    if len(files) > MAX_FILES:
        raise UploadError(f"Upload at most {MAX_FILES} files at once")
    frames: list[tuple[str, str, pd.DataFrame]] = []
    for filename, raw in files:
        for label, df in read_file(filename, raw):
            source = filename if label == Path(filename).stem else f"{filename} › {label[len(Path(filename).stem) + 1:]}"
            frames.append((label, source, df))

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    tables: list[TableInfo] = []
    used: set[str] = set()
    try:
        for label, source, raw_df in frames:
            df, cols, fixes = clean_frame(raw_df)
            if df.empty:
                continue
            name = snake(label, "table")
            if name.startswith("sqlite"):
                name = f"t_{name}"
            base, i = name, 2
            while name in used:
                name, i = f"{base}_{i}", i + 1
            used.add(name)
            types = {c: _sql_type(df[c], k) for c, _, k in cols}
            lines = [f'  "{c}" {types[c]}{"," if j < len(cols) - 1 else ""}  -- {_comment(df, c, o, k)}'
                     for j, (c, o, k) in enumerate(cols)]
            con.execute(f'CREATE TABLE "{name}" (  -- from {source}\n' + "\n".join(lines) + "\n)")
            out = df.copy()
            for c in cols:
                if types[c[0]] == "INTEGER":
                    out[c[0]] = out[c[0]].astype("Int64")
            out = out.astype(object).where(out.notna(), None)
            con.executemany(f'INSERT INTO "{name}" VALUES ({",".join("?" * len(cols))})',
                            out.itertuples(index=False, name=None))
            tables.append(TableInfo(name, source, len(df), cols, fixes))
        con.commit()
    finally:
        con.close()
    if not tables:
        raise UploadError("The uploaded files contain no data")
    return tables


# ---------------- suggested questions ----------------
# column-name hints, best first: what people usually want to add up / compare / group by
_MEASURES = [r"revenue|sales|amount|total|value|profit|spend|income|salary|fare",
             r"qty|quantity|units|count",
             r"price|cost|duration|weight|marks|age"]
_SCORES = r"rating|score|satisfaction|nps|marks"
_GROUPS = r"category|type|region|city|state|country|outlet|store|branch|segment|department|channel|"           r"product|brand|team|status|mode|method|gender|class|grade"


def _rank(cols: list[str], patterns: list[str]) -> list[str]:
    def key(c: str) -> int:
        return next((i for i, p in enumerate(patterns) if re.search(p, c, re.I)), len(patterns))
    return sorted(cols, key=key)


def _h(c: str) -> str:
    return c.replace("_", " ")


def suggest_questions(db_path: Path, tables: list[TableInfo], n: int = 6) -> list[str]:
    """Simple, data-aware starter questions so the user sees what is possible."""
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    info = {}
    try:
        for t in tables:
            nums = [c for c, _, k in t.columns if k == "number" and not re.search(r"(^|_)(id|code|zip|pin|year)$", c)]
            scores = [c for c in nums if re.search(_SCORES, c, re.I)]
            cats = [c for c, _, k in t.columns if k == "text" and 2 <= con.execute(
                f'SELECT COUNT(DISTINCT "{c}") FROM "{t.name}"').fetchone()[0] <= 40]
            info[t.name] = {"label": _h(t.name), "scores": scores, "cols": {c for c, _, _ in t.columns},
                            "measures": _rank([c for c in nums if c not in scores], _MEASURES),
                            "dates": [c for c, _, k in t.columns if k == "date"], "cats": _rank(cats, [_GROUPS])}
    finally:
        con.close()

    first: list[str] = []   # the most interesting questions
    later: list[str] = []   # overview questions, used to fill up
    # across tables: a number in one table, a grouping in another, linked by a shared column (e.g. emp_id)
    for a, ia in info.items():
        for b, ib in info.items():
            if a != b and ia["measures"] and ib["cats"] and not ia["cats"] and ia["cols"] & ib["cols"]:
                first.append(f"What is the average {_h(ia['measures'][0])} by {_h(ib['cats'][0])}?")
    for i in info.values():
        m, cats = i["measures"], i["cats"]
        if m and cats:
            mm = _h(m[0])
            first.append(f"What is the {mm if mm.startswith('total') else 'total ' + mm} by {_h(cats[0])}?")
        if m and i["dates"]:
            first.append(f"Show the monthly trend of {_h(m[0])}")
        if i["scores"] and cats:
            first.append(f"Which {_h(cats[0])} has the highest average {_h(i['scores'][0])}?")
        if m and len(cats) > 1:
            first.append(f"Which {_h(cats[1])} brings in the most {_h(m[0])}?")
        if len(cats) > 2:
            first.append(f"What share of {i['label']} comes from each {_h(cats[2])}?")
        if cats and not m:
            first.append(f"How many {i['label']} rows are there for each {_h(cats[0])}?")
        if i["dates"]:
            later.append(f"What time period does the {i['label']} data cover?")
        later.append(f"Give me a quick summary of the {i['label']} data")
    seen, uniq = set(), []
    for q in first + later:
        if q not in seen:
            seen.add(q)
            uniq.append(q)
    return uniq[:n]
