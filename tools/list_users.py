r"""Show the registered users (name, email, created, sessions) straight from the app database.

    python tools\list_users.py            # print the table
    python tools\list_users.py --csv      # also write users_export.csv next to this script
    python tools\list_users.py --db "C:\path\to\app.db"
Passwords are stored only as salted hashes, so they cannot be shown.
"""
import argparse
import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from database.db import DB_PATH  # noqa: E402


def candidate_paths(explicit):
    if explicit:
        return [Path(explicit)]
    import os

    packaged = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "SmartEyeFatigue" / "app.db"
    return [DB_PATH, packaged]  # source run first, then the installed .exe's data folder


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db")
    parser.add_argument("--csv", action="store_true")
    args = parser.parse_args()
    found = [p for p in candidate_paths(args.db) if p.exists()]
    if not found:
        print("No database found yet. Register an account in the app first.")
        return 1
    for path in found:
        conn = sqlite3.connect(path)
        rows = conn.execute(
            """SELECT u.id, u.username, u.email, u.created_at, COUNT(s.id)
               FROM User u LEFT JOIN Session s ON s.user_id = u.id GROUP BY u.id ORDER BY u.id"""
        ).fetchall()
        conn.close()
        print(f"\nDatabase: {path}\n{len(rows)} user(s)\n")
        print(f"{'ID':<4}{'Name':<22}{'Email':<34}{'Created':<21}Sessions")
        for row in rows:
            print(f"{row[0]:<4}{row[1]:<22}{row[2]:<34}{row[3]:<21}{row[4]}")
        if args.csv:
            out = Path(__file__).resolve().parent / "users_export.csv"
            with open(out, "w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.writer(handle)
                writer.writerow(["id", "name", "email", "created_at", "sessions"])
                writer.writerows(rows)
            print(f"\nSaved {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
