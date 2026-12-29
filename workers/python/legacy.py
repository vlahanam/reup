"""Stream a consistent, read-only v0.1 snapshot to the Rust migration transaction."""

import json
import sqlite3
import sys
from pathlib import Path


def export(path):
    queries = {
        "config": "SELECT prefs, token FROM config WHERE single = 1",
        "jobs": "SELECT id,status,step,progress,payload,error,created FROM jobs ORDER BY id",
        "events": "SELECT job,stage,status,at FROM events ORDER BY rowid",
        "translations": "SELECT k,v FROM translations",
    }
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("BEGIN")
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"jobs", "config", "events"}.issubset(tables):
            raise ValueError("Unrecognized Reup 0.1 database")
        for name, query in queries.items():
            if name in tables:
                for row in db.execute(query):
                    print(json.dumps([name, row], default=list))
    finally:
        db.close()


if __name__ == "__main__":
    export(Path(sys.argv[1]))
