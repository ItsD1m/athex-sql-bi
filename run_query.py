"""
run_query.py
============
Τρέχει τα ερωτήματα του 02_queries.sql και δείχνει το αποτέλεσμα σε πίνακα.

ΧΡΗΣΗ
-----
    python run_query.py            -- λίστα με όλα τα ερωτήματα
    python run_query.py 7          -- τρέχει το ερώτημα 7
    python run_query.py 7 --sql    -- δείχνει και τον κώδικα SQL
    python run_query.py 7 --why    -- δείχνει την εξήγηση
    python run_query.py all        -- τρέχει όλα με τη σειρά
    python run_query.py "SELECT * FROM securities LIMIT 5"    -- δικό σου SQL

Το τελευταίο είναι το πιο χρήσιμο για να μάθεις: γράψε δικά σου ερωτήματα
και δες αμέσως τι βγάζουν.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "athex.db"
SQL_PATH = HERE / "02_queries.sql"

MAX_ROWS = 40          # πόσες γραμμές να δείχνει πριν κόψει
MAX_COL_WIDTH = 46     # πόσο φαρδιά μπορεί να γίνει μια στήλη


# --- Windows terminal: χωρίς αυτό τα ελληνικά βγαίνουν σαν ερωτηματικά ------
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class Query:
    __slots__ = ("num", "level", "topic", "explanation", "sql")

    def __init__(self, num: int, level: str, topic: str, explanation: str, sql: str):
        self.num = num
        self.level = level
        self.topic = topic
        self.explanation = explanation
        self.sql = sql


def parse_queries() -> list[Query]:
    """Διαβάζει το 02_queries.sql και βγάζει τα ερωτήματα.

    Η δομή που ψάχνει:
        /* ... @query N | ΕΠΙΠΕΔΟ | θέμα
           ...εξήγηση...
        */
        SELECT ... ;
    """
    if not SQL_PATH.exists():
        print(f"ΣΦΑΛΜΑ: δεν βρέθηκε το {SQL_PATH.name}")
        sys.exit(1)

    text = SQL_PATH.read_text(encoding="utf-8")

    # Κάθε ερώτημα ξεκινά με έναν header μέσα σε σχόλιο.
    header_re = re.compile(
        r"@query\s+(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^\r\n]+)", re.MULTILINE
    )

    matches = list(header_re.finditer(text))
    queries: list[Query] = []

    for i, m in enumerate(matches):
        num = int(m.group(1))
        level = m.group(2).strip()
        topic = m.group(3).strip()

        # Το block αυτού του ερωτήματος: από τον header μέχρι τον επόμενο
        block_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[m.end():block_end]

        # Η εξήγηση είναι ό,τι μένει στο σχόλιο, το SQL ό,τι ακολουθεί το */
        close = block.find("*/")
        if close == -1:
            continue

        comment_body = block[:close]
        sql_body = block[close + 2:]

        # Καθάρισμα της εξήγησης από τα διακοσμητικά
        explanation_lines = []
        for line in comment_body.splitlines():
            stripped = line.strip().lstrip("-").strip()
            if stripped and not set(stripped) <= {"-", "=", " "}:
                explanation_lines.append(line.rstrip())

        # Το SQL: μέχρι το ερωτηματικό που κλείνει τη δήλωση. Κρατάμε
        # μόνο μέχρι το τελευταίο ';' για να μην μπει επόμενο σχόλιο.
        last_semicolon = sql_body.rfind(";")
        if last_semicolon != -1:
            sql_body = sql_body[: last_semicolon + 1]

        queries.append(
            Query(num, level, topic, "\n".join(explanation_lines), sql_body.strip())
        )

    return sorted(queries, key=lambda q: q.num)


def render_table(columns: list[str], rows: list[tuple]) -> str:
    """Φτιάχνει πίνακα κειμένου με σωστά στοιχισμένες στήλες."""
    if not rows:
        return "  (καμία γραμμή)"

    def cell(v) -> str:
        if v is None:
            return "·"                    # τα NULL ορατά, όχι κενά
        if isinstance(v, float):
            return f"{v:,.2f}" if abs(v) < 1e7 else f"{v:,.0f}"
        if isinstance(v, int):
            return f"{v:,}"
        return str(v)

    body = [[cell(v) for v in row] for row in rows]

    widths = []
    for i, col in enumerate(columns):
        w = max([len(col)] + [len(r[i]) for r in body])
        widths.append(min(w, MAX_COL_WIDTH))

    # Οι αριθμητικές στήλες στοιχίζονται δεξιά, το κείμενο αριστερά.
    numeric = [
        all(
            rows[r][i] is None or isinstance(rows[r][i], (int, float))
            for r in range(len(rows))
        )
        for i in range(len(columns))
    ]

    def fmt_row(cells: list[str]) -> str:
        out = []
        for i, c in enumerate(cells):
            c = c[: widths[i]]
            out.append(c.rjust(widths[i]) if numeric[i] else c.ljust(widths[i]))
        return "  " + " │ ".join(out)

    sep = "  " + "─┼─".join("─" * w for w in widths)

    lines = [fmt_row(list(columns)), sep]
    for r in body[:MAX_ROWS]:
        lines.append(fmt_row(r))

    if len(body) > MAX_ROWS:
        lines.append(f"  ... και άλλες {len(body) - MAX_ROWS} γραμμές")

    return "\n".join(lines)


def run_sql(conn: sqlite3.Connection, sql: str) -> tuple[list[str], list[tuple]] | None:
    try:
        cur = conn.execute(sql)
    except sqlite3.Error as exc:
        print(f"\n  ΣΦΑΛΜΑ SQL: {exc}\n")
        return None

    cols = [d[0] for d in cur.description] if cur.description else []
    return cols, cur.fetchall()


def show_query(conn: sqlite3.Connection, q: Query, show_sql: bool, show_why: bool) -> None:
    print()
    print("═" * 78)
    print(f"  ΕΡΩΤΗΜΑ {q.num}  [{q.level}]  {q.topic}")
    print("═" * 78)

    if show_why and q.explanation:
        print(q.explanation)
        print("-" * 78)

    if show_sql:
        print()
        for line in q.sql.splitlines():
            print(f"  │ {line}")
        print()

    result = run_sql(conn, q.sql)
    if result is None:
        return

    cols, rows = result
    print()
    print(render_table(cols, rows))
    print(f"\n  → {len(rows)} γραμμές")


def main() -> int:
    if not DB_PATH.exists():
        print("ΣΦΑΛΜΑ: δεν υπάρχει η βάση athex.db")
        print("Τρέξε πρώτα:  python 01_build_database.py")
        return 1

    args = [a for a in sys.argv[1:]]
    show_sql = "--sql" in args
    show_why = "--why" in args
    args = [a for a in args if not a.startswith("--")]

    conn = sqlite3.connect(DB_PATH)
    queries = parse_queries()

    # --- χωρίς όρισμα: η λίστα -----------------------------------------
    if not args:
        print()
        print("═" * 78)
        print("  ATHEX SQL -- 12 ερωτήματα")
        print("═" * 78)
        print()
        current_level = None
        for q in queries:
            if q.level != current_level:
                print(f"  ── {q.level} " + "─" * (70 - len(q.level)))
                current_level = q.level

            # Η πρώτη γραμμή ΕΡΩΤΗΣΗ: από την εξήγηση
            question = ""
            for line in q.explanation.splitlines():
                if "ΕΡΩΤΗΣΗ" in line:
                    question = line.split(":", 1)[1].strip()
                    break

            print(f"  {q.num:>2}. {q.topic}")
            if question:
                print(f"      {question}")
        print()
        print("─" * 78)
        print("  python run_query.py 7          τρέχει το 7")
        print("  python run_query.py 7 --sql --why    με τον κώδικα και την εξήγηση")
        print("  python run_query.py all        όλα με τη σειρά")
        print()
        conn.close()
        return 0

    target = args[0]

    # --- all ------------------------------------------------------------
    if target.lower() == "all":
        for q in queries:
            show_query(conn, q, show_sql, show_why)
        conn.close()
        return 0

    # --- αριθμός ερωτήματος ---------------------------------------------
    if target.isdigit():
        n = int(target)
        match = next((q for q in queries if q.num == n), None)
        if match is None:
            print(f"Δεν υπάρχει ερώτημα {n}. Διαθέσιμα: 1-{len(queries)}")
            conn.close()
            return 1
        show_query(conn, match, show_sql, show_why)
        conn.close()
        return 0

    # --- δικό του SQL ---------------------------------------------------
    print()
    print("═" * 78)
    print("  ΔΙΚΟ ΣΟΥ ΕΡΩΤΗΜΑ")
    print("═" * 78)
    result = run_sql(conn, target)
    if result is None:
        conn.close()
        return 1

    cols, rows = result
    print()
    print(render_table(cols, rows))
    print(f"\n  → {len(rows)} γραμμές\n")

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
