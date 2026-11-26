"""The Machine's memory: one SQLite database, three layers.

1. Canonical entities  - competitions, venues, teams, players, referees, aliases
2. Temporal feeds      - every row carries ingested_at_utc (when the Machine
                         learned it) and source_timestamp_utc (when the source
                         says it happened). Feature queries only ever see rows
                         ingested strictly before kickoff.
3. Simulation, containment and audit - model registry, simulation runs, the
                         black-box outputs and an append-only audit ledger.

SQLite keeps it free and zero-config; the file lives in the repo
(data/vigil.db). Raw API payloads are archived gzipped beside it.
"""
from __future__ import annotations

import gzip
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "vigil.db"
RAW = ROOT / "data" / "raw"

SCHEMA = """
CREATE TABLE IF NOT EXISTS competitions (id TEXT PRIMARY KEY, name TEXT, country TEXT, tier INTEGER,
    historical_predictability_score REAL);
CREATE TABLE IF NOT EXISTS venues (id TEXT PRIMARY KEY, name TEXT, city TEXT, country TEXT, latitude REAL,
    longitude REAL, altitude_m REAL, surface_type TEXT);
CREATE TABLE IF NOT EXISTS teams (id TEXT PRIMARY KEY, canonical_name TEXT, venue_id TEXT, country TEXT);
CREATE TABLE IF NOT EXISTS players (id TEXT PRIMARY KEY, canonical_name TEXT, primary_position TEXT, foot TEXT);
CREATE TABLE IF NOT EXISTS referees (id TEXT PRIMARY KEY, canonical_name TEXT, country TEXT);
CREATE TABLE IF NOT EXISTS entity_aliases (entity_type TEXT, canonical_id TEXT, source_name TEXT,
    external_id TEXT, external_name TEXT, manual INTEGER DEFAULT 0,
    PRIMARY KEY (entity_type, source_name, external_name));

CREATE TABLE IF NOT EXISTS matches (id TEXT PRIMARY KEY, competition_id TEXT, season TEXT, home_team_id TEXT,
    away_team_id TEXT, venue_id TEXT, referee_id TEXT, kickoff_utc TEXT, status TEXT, home_goals INTEGER,
    away_goals INTEGER, home_xg REAL, away_xg REAL, home_corners INTEGER, away_corners INTEGER,
    home_cards INTEGER, away_cards INTEGER, ingested_at_utc TEXT);
CREATE TABLE IF NOT EXISTS match_lineups_and_injuries (match_id TEXT, team_id TEXT, player_id TEXT,
    player_name TEXT, status TEXT, is_starter INTEGER, detail TEXT, ingested_at_utc TEXT);
CREATE TABLE IF NOT EXISTS team_elo_snapshots (team_id TEXT, source TEXT, elo_rating REAL, snapshot_date TEXT,
    ingested_at_utc TEXT);
CREATE TABLE IF NOT EXISTS odds_snapshots (match_id TEXT, source TEXT, bookmaker TEXT, market_type TEXT,
    selection TEXT, decimal_odds REAL, no_vig_prob REAL, snapshot_utc TEXT, ingested_at_utc TEXT);
CREATE TABLE IF NOT EXISTS weather_snapshots (match_id TEXT, kickoff_temp_c REAL, wind_kmh REAL, precip_mm REAL,
    humidity_pct REAL, is_forecast INTEGER, ingested_at_utc TEXT);
CREATE TABLE IF NOT EXISTS sentiment_snapshots (match_id TEXT, team_id TEXT, article_count_24h INTEGER,
    avg_tone_score REAL, tone_zscore REAL, ingested_at_utc TEXT);
CREATE TABLE IF NOT EXISTS referee_snapshots (match_id TEXT, referee_id TEXT, games INTEGER, cards_per_game REAL,
    pens_per_game REAL, strictness REAL, ingested_at_utc TEXT);
CREATE TABLE IF NOT EXISTS raw_payload_archive (id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, endpoint TEXT,
    payload_path TEXT, ingested_at_utc TEXT);

CREATE TABLE IF NOT EXISTS model_registry (version_id TEXT PRIMARY KEY, role TEXT, artifact_path TEXT,
    sha256_hash TEXT, calibration_brier_score REAL, logloss REAL, promoted_at_utc TEXT, is_sealed INTEGER,
    notes TEXT);
CREATE TABLE IF NOT EXISTS simulation_runs (run_id TEXT PRIMARY KEY, match_id TEXT, model_version_id TEXT,
    iterations_count INTEGER, base_probs_json TEXT, adversarial_min_probs_json TEXT, market_edge REAL,
    classification TEXT, run_at_utc TEXT);
CREATE TABLE IF NOT EXISTS black_box_outputs (output_id TEXT PRIMARY KEY, match_id TEXT, run_id TEXT,
    market_pick TEXT, selection_id TEXT, min_fair_odds REAL, goalscorers_json TEXT, correct_score TEXT,
    published_at_utc TEXT, withdrawn_at_utc TEXT);
CREATE TABLE IF NOT EXISTS audit_ledger (ledger_id INTEGER PRIMARY KEY AUTOINCREMENT, output_id TEXT,
    match_id TEXT, actual_result TEXT, market_won TEXT, p_worst REAL, p_novig REAL, odds_taken REAL,
    closing_line_value REAL, graded_at_utc TEXT);
CREATE TRIGGER IF NOT EXISTS ledger_no_update BEFORE UPDATE ON audit_ledger
    BEGIN SELECT RAISE(ABORT, 'audit_ledger is append-only'); END;
CREATE TRIGGER IF NOT EXISTS ledger_no_delete BEFORE DELETE ON audit_ledger
    BEGIN SELECT RAISE(ABORT, 'audit_ledger is append-only'); END;
CREATE TABLE IF NOT EXISTS api_quota_log (source TEXT, period_key TEXT, requests_used INTEGER, last_call_utc TEXT,
    PRIMARY KEY (source, period_key));

CREATE INDEX IF NOT EXISTS ix_odds ON odds_snapshots(match_id, ingested_at_utc);
CREATE INDEX IF NOT EXISTS ix_lineup ON match_lineups_and_injuries(match_id, ingested_at_utc);
CREATE INDEX IF NOT EXISTS ix_matches ON matches(kickoff_utc);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path | None = None) -> sqlite3.Connection:
    p = path or DB
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


@contextmanager
def session(path: Path | None = None):
    c = connect(path)
    try:
        yield c
        c.commit()
    finally:
        c.close()


def insert(c: sqlite3.Connection, table: str, rows: list[dict] | dict, replace: bool = False):
    rows = [rows] if isinstance(rows, dict) else rows
    if not rows:
        return
    stamp = now()
    cols = list(rows[0])
    with_stamp = "ingested_at_utc" in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
    if with_stamp and "ingested_at_utc" not in cols:
        cols.append("ingested_at_utc")
    verb = "INSERT OR REPLACE" if replace else "INSERT OR IGNORE"
    c.executemany(f"{verb} INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                  [[r.get(k, stamp if k == "ingested_at_utc" else None) for k in cols] for r in rows])


def point_in_time(c: sqlite3.Connection, table: str, match_id: str, kickoff_utc: str, where: str = "",
                  args: tuple = ()) -> list[sqlite3.Row]:
    """Rows the Machine knew strictly before kickoff, never after."""
    return c.execute(f"SELECT * FROM {table} WHERE match_id = ? AND ingested_at_utc < ? {where}",
                     (match_id, kickoff_utc, *args)).fetchall()


# ------------------------------------------------------------------ quotas
QUOTAS = {"api_football": ("day", 100), "odds_api": ("month", 500), "football_data_org": ("minute", 10),
          "oddspapi": ("month", 250), "gdelt": ("day", 2000)}
RESERVE = {"api_football": 6, "odds_api": 20}


def period(source: str) -> str:
    unit = QUOTAS.get(source, ("day", 0))[0]
    t = datetime.now(timezone.utc)
    return t.strftime({"day": "%Y-%m-%d", "month": "%Y-%m", "minute": "%Y-%m-%dT%H:%M"}[unit])


def quota_left(c: sqlite3.Connection, source: str) -> int:
    limit = QUOTAS.get(source, ("day", 10 ** 9))[1]
    r = c.execute("SELECT requests_used FROM api_quota_log WHERE source=? AND period_key=?",
                  (source, period(source))).fetchone()
    return limit - (r[0] if r else 0)


def spend(c: sqlite3.Connection, source: str, n: int = 1, set_used: int | None = None):
    pk = period(source)
    if set_used is not None:
        c.execute("INSERT OR REPLACE INTO api_quota_log VALUES (?,?,?,?)", (source, pk, set_used, now()))
    else:
        c.execute("INSERT INTO api_quota_log VALUES (?,?,?,?) ON CONFLICT(source, period_key) DO UPDATE SET "
                  "requests_used = requests_used + ?, last_call_utc = ?", (source, pk, n, now(), n, now()))
    c.commit()


def archive(c: sqlite3.Connection, source: str, endpoint: str, payload) -> None:
    """Immutable copy of every raw response (gzipped files, indexed in the DB)."""
    stamp = now()
    day = stamp[:10]
    d = RAW / day / source
    d.mkdir(parents=True, exist_ok=True)
    n = len(list(d.iterdir()))
    p = d / f"{n:04d}.json.gz"
    with gzip.open(p, "wt") as fh:
        json.dump({"endpoint": endpoint, "payload": payload}, fh)
    c.execute("INSERT INTO raw_payload_archive (source, endpoint, payload_path, ingested_at_utc) VALUES (?,?,?,?)",
              (source, endpoint, str(p.relative_to(ROOT)), stamp))


# ---------------------------------------------------------- entity aliases
def resolve(c: sqlite3.Connection, entity_type: str, source: str, name: str, external_id: str | None = None,
            create: bool = True) -> str | None:
    """One canonical id per team/player/referee/venue, whatever the source calls it."""
    from .teams import match, norm
    r = c.execute("SELECT canonical_id FROM entity_aliases WHERE entity_type=? AND source_name=? AND external_name=?",
                  (entity_type, source, name)).fetchone()
    if r:
        return r[0]
    table = {"team": "teams", "player": "players", "referee": "referees", "venue": "venues"}[entity_type]
    col = "name" if table == "venues" else "canonical_name"
    known = {row[1]: row[0] for row in c.execute(f"SELECT id, {col} FROM {table}")}
    hit = match(name, list(known)) if known and entity_type in ("team", "venue") else \
        next((k for k in known if norm(k) == norm(name)), None)
    if hit:
        cid = known[hit]
    elif create:
        cid = f"{entity_type[0]}:{norm(name).replace(' ', '-')}"
        c.execute(f"INSERT OR IGNORE INTO {table} (id, {col}) VALUES (?, ?)", (cid, name))
    else:
        return None
    c.execute("INSERT OR IGNORE INTO entity_aliases VALUES (?,?,?,?,?,0)", (entity_type, cid, source, external_id, name))
    return cid
