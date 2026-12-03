"""SQLite úložiště: aktuální ceny + historie změn.

Ceny se ukládají v haléřích (int), aby nevznikaly chyby zaokrouhlení.
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from .products import PRODUCT_IDS

DB_PATH = os.environ.get("SHELLQA_DB", os.path.join(os.path.dirname(__file__), "shellqa.db"))


@contextmanager
def _conn():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db() -> None:
    with _conn() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS prices (
                product TEXT PRIMARY KEY,
                cents INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                changed_at TEXT NOT NULL,
                product TEXT NOT NULL,
                old_cents INTEGER,
                new_cents INTEGER NOT NULL,
                user TEXT,
                source TEXT,
                totem_status TEXT
            );
            """
        )


def get_prices() -> dict:
    """Vrátí {"prices": {id: cents|None}, "updated_at": iso|None}."""
    with _conn() as con:
        rows = con.execute("SELECT product, cents, updated_at FROM prices").fetchall()
    prices = {pid: None for pid in PRODUCT_IDS}
    updated = None
    for r in rows:
        if r["product"] in prices:
            prices[r["product"]] = r["cents"]
            updated = max(updated or "", r["updated_at"])
    return {"prices": prices, "updated_at": updated}


def set_prices(new: dict, user: str, source: str) -> list[int]:
    """Uloží nové ceny, zapíše historii jen pro změněné produkty. Vrátí id záznamů historie."""
    now = datetime.now().isoformat(timespec="seconds")
    old = get_prices()["prices"]
    ids = []
    with _conn() as con:
        for pid, cents in new.items():
            con.execute(
                "INSERT INTO prices(product, cents, updated_at) VALUES(?,?,?) "
                "ON CONFLICT(product) DO UPDATE SET cents=excluded.cents, updated_at=excluded.updated_at",
                (pid, cents, now),
            )
            if old.get(pid) != cents:
                cur = con.execute(
                    "INSERT INTO price_history(changed_at, product, old_cents, new_cents, user, source) "
                    "VALUES(?,?,?,?,?,?)",
                    (now, pid, old.get(pid), cents, user, source),
                )
                ids.append(cur.lastrowid)
    return ids


def set_totem_status(history_ids: list[int], status: str) -> None:
    if not history_ids:
        return
    with _conn() as con:
        con.executemany(
            "UPDATE price_history SET totem_status=? WHERE id=?", [(status, i) for i in history_ids]
        )


def get_history(limit: int = 100) -> list[dict]:
    with _conn() as con:
        rows = con.execute(
            "SELECT * FROM price_history ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]
