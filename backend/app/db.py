import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def _path():
    return os.getenv("PAKKA_DB", "pakka.db")


@contextmanager
def connect():
    con = sqlite3.connect(_path())
    try:
        con.execute("CREATE TABLE IF NOT EXISTS project (device TEXT PRIMARY KEY, data TEXT NOT NULL)")
        con.execute("""CREATE TABLE IF NOT EXISTS ledger (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       device TEXT NOT NULL, kind TEXT NOT NULL, value REAL NOT NULL, day TEXT NOT NULL)""")
        with con:
            yield con
    finally:
        con.close()


def today() -> str:
    return datetime.now(IST).date().isoformat()


def save_project(device, data):
    with connect() as c:
        c.execute("INSERT INTO project VALUES (?,?) ON CONFLICT(device) DO UPDATE SET data=excluded.data",
                  (device, json.dumps(data, ensure_ascii=False)))


def get_project(device):
    with connect() as c:
        row = c.execute("SELECT data FROM project WHERE device=?", (device,)).fetchone()
    return json.loads(row[0]) if row else None


def add_entry(device, kind, value):
    with connect() as c:
        c.execute("INSERT INTO ledger (device,kind,value,day) VALUES (?,?,?,?)", (device, kind, value, today()))


def undo_last(device):
    with connect() as c:
        c.execute("DELETE FROM ledger WHERE id=(SELECT MAX(id) FROM ledger WHERE device=?)", (device,))


def month_entries(device):
    with connect() as c:
        return c.execute("SELECT kind,value,day FROM ledger WHERE device=? AND day LIKE ? ORDER BY id DESC",
                         (device, today()[:7] + "%")).fetchall()


def delete_all(device):
    with connect() as c:
        c.execute("DELETE FROM project WHERE device=?", (device,))
        c.execute("DELETE FROM ledger WHERE device=?", (device,))
