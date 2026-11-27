"""
01_build_database.py
====================
Κατεβάζει πραγματικά δεδομένα από το Χρηματιστήριο Αθηνών και φτιάχνει
τη βάση SQLite `athex.db`.

ΤΡΕΞΕ ΤΟ ΠΡΩΤΟ:  python 01_build_database.py

Τι φτιάχνει (star schema -- ένας πίνακας με τα "γεγονότα" και γύρω του
πίνακες με τις "περιγραφές"):

    securities  : ποια μετοχή είναι ποια (όνομα, κλάδος)      <- dimension
    calendar    : ημερολόγιο με χρόνο/μήνα/τρίμηνο            <- dimension
    prices      : οι τιμές κάθε μετοχής κάθε μέρα             <- fact

Αυτή η δομή λέγεται star schema και είναι ο κανόνας σε κάθε σύστημα
Business Intelligence. Ο λόγος: το Power BI (και κάθε BI εργαλείο) το
διαβάζει άμεσα, χωρίς να χρειάζεται να εξηγήσεις τις σχέσεις.
"""

from __future__ import annotations

import base64
import os
import sqlite3
import ssl
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "athex.db"

START_DATE = "2023-01-01"      # από πού ξεκινά το ιστορικό
END_DATE = datetime.now().strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Το universe: 25 μετοχές του ΧΑ + ο Γενικός Δείκτης.
#
# Ο Γενικός Δείκτης (GD.AT) μπαίνει στον ίδιο πίνακα με τις μετοχές, με
# σημαία is_index = 1. Έτσι συγκρίνουμε κάθε μετοχή με την αγορά χωρίς
# δεύτερο πίνακα -- και αυτό είναι ακριβώς η λογική ενός dimension:
# ίδια δομή, διαφορετικό χαρακτηριστικό.
# ---------------------------------------------------------------------------
UNIVERSE: list[tuple[str, str, str, str, int]] = [
    # (ticker,        english name,                 ελληνικό όνομα,        κλάδος,         is_index)
    ("GD.AT",        "ATHEX Composite Index",      "Γενικός Δείκτης ΧΑ",  "Index",         1),
    # --- Τράπεζες ---
    ("ETE.AT",       "National Bank of Greece",    "Εθνική Τράπεζα",      "Banks",         0),
    ("EUROB.AT",     "Eurobank Holdings",          "Eurobank",            "Banks",         0),
    ("TPEIR.AT",     "Piraeus Financial Holdings", "Τράπεζα Πειραιώς",    "Banks",         0),
    # --- Τηλεπικοινωνίες ---
    ("HTO.AT",       "OTE / Cosmote",              "ΟΤΕ",                 "Telecom",       0),
    # --- Ενέργεια & Υπηρεσίες κοινής ωφέλειας ---
    ("PPC.AT",       "Public Power Corporation",   "ΔΕΗ",                 "Utilities",     0),
    ("ADMIE.AT",     "ADMIE Holding",              "ΑΔΜΗΕ",               "Utilities",     0),
    ("ELPE.AT",      "HELLENiQ ENERGY",            "ΕΛΠΕ",                "Energy",        0),
    ("MOH.AT",       "Motor Oil Hellas",           "Motor Oil",           "Energy",        0),
    ("CENER.AT",     "Cenergy Holdings",           "Cenergy",             "Industrials",   0),
    # --- Βιομηχανία & Κατασκευές ---
    ("TITC.AT",      "Titan Cement International", "ΤΙΤΑΝ",               "Construction",  0),
    ("GEKTERNA.AT",  "GEK TERNA",                  "ΓΕΚ ΤΕΡΝΑ",           "Construction",  0),
    ("VIO.AT",       "Viohalco",                   "Viohalco",            "Industrials",   0),
    ("ELHA.AT",      "Elvalhalcor",                "ΕΛΒΑΛΧΑΛΚΟΡ",         "Industrials",   0),
    # --- Λιανική & Καταναλωτικά ---
    ("BELA.AT",      "Jumbo",                      "Jumbo",               "Retail",        0),
    ("SAR.AT",       "Sarantis",                   "Σαράντης",            "Consumer",      0),
    # --- Ακίνητα ---
    ("LAMDA.AT",     "Lamda Development",          "Lamda Development",   "Real Estate",   0),
    # --- Μεταφορές ---
    ("AEGN.AT",      "Aegean Airlines",            "Aegean Airlines",     "Transport",     0),
    ("OTOEL.AT",     "Autohellas",                 "Autohellas",          "Transport",     0),
    # --- Ύδρευση ---
    ("EYDAP.AT",     "EYDAP",                      "ΕΥΔΑΠ",               "Utilities",     0),
    ("EYAPS.AT",     "EYATH",                      "ΕΥΑΘ",                "Utilities",     0),
    # --- Τεχνολογία & Λοιπά ---
    ("QUEST.AT",     "Quest Holdings",             "Quest",               "Technology",    0),
    ("INTRK.AT",     "Intracom Holdings",          "Intracom",            "Technology",    0),
    ("OLYMP.AT",     "Olympia Financial Group",    "Olympia",             "Financials",    0),
    ("PLAT.AT",      "Thrace Plastics",            "Πλαστικά Θράκης",     "Industrials",   0),
]


# ---------------------------------------------------------------------------
# Το Avast (και κάθε antivirus που κάνει έλεγχο HTTPS) αντικαθιστά το
# πιστοποιητικό κάθε ιστοσελίδας με δικό του. Η Python δεν το αναγνωρίζει
# και πετάει CERTIFICATE_VERIFY_FAILED.
#
# Η λύση: εξάγουμε τα πιστοποιητικά των Windows -- όπου το Avast έχει
# εγκαταστήσει το δικό του root -- σε ένα αρχείο .pem και λέμε στη
# βιβλιοθήκη δικτύου να το χρησιμοποιήσει.
# ---------------------------------------------------------------------------
def setup_ssl_for_antivirus() -> str | None:
    if sys.platform != "win32":
        return None

    pem_blocks: list[str] = []
    for store_name in ("ROOT", "CA"):
        try:
            for cert_bytes, encoding, _trust in ssl.enum_certificates(store_name):
                if encoding == "x509_asn":
                    b64 = base64.b64encode(cert_bytes).decode("ascii")
                    body = "\n".join(b64[i:i + 64] for i in range(0, len(b64), 64))
                    pem_blocks.append(
                        f"-----BEGIN CERTIFICATE-----\n{body}\n-----END CERTIFICATE-----\n"
                    )
        except Exception:
            pass

    if not pem_blocks:
        return None

    bundle = Path(tempfile.gettempdir()) / "win_ca_bundle.pem"
    bundle.write_text("".join(pem_blocks), encoding="ascii")

    # Το yfinance χρησιμοποιεί curl_cffi εσωτερικά, άρα CURL_CA_BUNDLE.
    # Τα άλλα δύο καλύπτουν requests/urllib αν αλλάξει η υλοποίηση.
    for var in ("CURL_CA_BUNDLE", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
        os.environ[var] = str(bundle)

    return f"{len(pem_blocks)} πιστοποιητικά"


# ---------------------------------------------------------------------------
# Το schema.
#
# Γράφεται ως SQL κείμενο και όχι μέσα από τη pandas, επίτηδες: οι τύποι,
# τα κλειδιά και οι περιορισμοί είναι μέρος του project και πρέπει να
# φαίνονται. Ένα `df.to_sql()` θα έφτιαχνε πίνακες χωρίς primary key,
# χωρίς foreign key και με λάθος τύπους.
# ---------------------------------------------------------------------------
SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

DROP VIEW  IF EXISTS v_daily_returns;
DROP TABLE IF EXISTS prices;
DROP TABLE IF EXISTS calendar;
DROP TABLE IF EXISTS securities;

-- ===========================================================================
-- securities : DIMENSION -- μία γραμμή ανά μετοχή
-- ===========================================================================
CREATE TABLE securities (
    ticker      TEXT    PRIMARY KEY,          -- π.χ. 'ETE.AT'
    name        TEXT    NOT NULL,             -- διεθνής ονομασία
    name_gr     TEXT    NOT NULL,             -- ελληνική ονομασία
    sector      TEXT    NOT NULL,             -- κλάδος: Banks, Energy, ...
    is_index    INTEGER NOT NULL DEFAULT 0,   -- 1 = δείκτης, 0 = μετοχή

    CHECK (is_index IN (0, 1))
);

-- ===========================================================================
-- calendar : DIMENSION -- μία γραμμή ανά ημερομηνία συναλλαγών
--
-- Γιατί ξεχωριστός πίνακας ημερολογίου; Επειδή στο Power BI θέλεις να
-- ομαδοποιείς "ανά μήνα" ή "ανά τρίμηνο" με ένα κλικ. Αν ο μήνας δεν
-- υπάρχει ως στήλη, πρέπει να τον υπολογίζεις κάθε φορά. Κάθε σοβαρό
-- μοντέλο BI έχει πίνακα ημερολογίου.
-- ===========================================================================
CREATE TABLE calendar (
    trade_date   TEXT    PRIMARY KEY,         -- 'YYYY-MM-DD'
    year         INTEGER NOT NULL,
    quarter      INTEGER NOT NULL,
    month        INTEGER NOT NULL,
    month_name   TEXT    NOT NULL,            -- 'Ιανουάριος' (για τα φίλτρα)
    year_month   TEXT    NOT NULL,            -- '2026-10' (για σωστή ταξινόμηση)
    day_name     TEXT    NOT NULL,            -- 'Δευτέρα'
    day_of_week  INTEGER NOT NULL,            -- 1 = Δευτέρα
    is_month_end INTEGER NOT NULL DEFAULT 0,  -- τελευταία μέρα συναλλαγών του μήνα

    CHECK (quarter BETWEEN 1 AND 4),
    CHECK (month   BETWEEN 1 AND 12)
);

-- ===========================================================================
-- prices : FACT -- μία γραμμή ανά μετοχή ανά ημέρα
--
-- Το "grain" (κοκκομετρία) του πίνακα: μετοχή x ημέρα. Αυτό δηλώνεται
-- με το σύνθετο PRIMARY KEY, το οποίο κάνει αδύνατη τη διπλοεγγραφή.
-- Αν τρέξεις το script δύο φορές, δεν θα διπλασιαστούν τα δεδομένα.
-- ===========================================================================
CREATE TABLE prices (
    ticker      TEXT    NOT NULL,
    trade_date  TEXT    NOT NULL,
    open        REAL,
    high        REAL,
    low         REAL,
    close       REAL    NOT NULL,
    adj_close   REAL    NOT NULL,   -- προσαρμοσμένη για split/μερίσματα
    volume      INTEGER,

    PRIMARY KEY (ticker, trade_date),
    FOREIGN KEY (ticker)     REFERENCES securities (ticker),
    FOREIGN KEY (trade_date) REFERENCES calendar  (trade_date),

    -- Λογικοί έλεγχοι: το ψηλό δεν μπορεί να είναι κάτω από το χαμηλό,
    -- και η τιμή δεν μπορεί να είναι μηδέν ή αρνητική.
    CHECK (high IS NULL OR low IS NULL OR high >= low),
    CHECK (close > 0 AND adj_close > 0),
    CHECK (volume IS NULL OR volume >= 0)
);

-- Ευρετήρια. Χωρίς αυτά, κάθε ερώτημα διαβάζει όλον τον πίνακα.
CREATE INDEX idx_prices_date   ON prices (trade_date);
CREATE INDEX idx_prices_ticker ON prices (ticker, trade_date);

-- ===========================================================================
-- v_daily_returns : VIEW -- οι ημερήσιες αποδόσεις
--
-- Ένα VIEW είναι αποθηκευμένο ερώτημα: δεν κρατά δεδομένα, τα υπολογίζει
-- όταν το ρωτήσεις. Το κρατάμε εδώ γιατί η απόδοση χρησιμοποιείται σε
-- σχεδόν κάθε ανάλυση, και δεν θέλουμε να ξαναγράφουμε το LAG() κάθε φορά.
--
-- LAG(adj_close) OVER (PARTITION BY ticker ORDER BY trade_date)
--   = "η τιμή κλεισίματος της προηγούμενης μέρας, για την ίδια μετοχή"
--
-- PARTITION BY ticker είναι κρίσιμο: χωρίς αυτό, η πρώτη μέρα της Alpha
-- θα συγκρινόταν με την τελευταία της Εθνικής και θα έβγαζε απόδοση
-- εκατοντάδων τοις εκατό.
-- ===========================================================================
CREATE VIEW v_daily_returns AS
SELECT
    p.ticker,
    p.trade_date,
    p.adj_close,
    LAG(p.adj_close) OVER (PARTITION BY p.ticker ORDER BY p.trade_date) AS prev_close,
    -- Ημερήσια απόδοση σε ποσοστό
    ROUND(
        100.0 * (p.adj_close - LAG(p.adj_close) OVER (PARTITION BY p.ticker ORDER BY p.trade_date))
              / LAG(p.adj_close) OVER (PARTITION BY p.ticker ORDER BY p.trade_date)
    , 4) AS daily_return_pct,
    p.volume,
    -- Αξία συναλλαγών: τεμάχια x τιμή. Συγκρίσιμη μεταξύ μετοχών, σε
    -- αντίθεση με τον όγκο (10.000 τεμάχια ΟΤΕ δεν είναι 10.000 ΕΥΔΑΠ).
    ROUND(p.volume * p.close, 2) AS turnover_eur
FROM prices AS p;
"""


def greek_month(m: int) -> str:
    return ["Ιανουάριος", "Φεβρουάριος", "Μάρτιος", "Απρίλιος", "Μάιος", "Ιούνιος",
            "Ιούλιος", "Αύγουστος", "Σεπτέμβριος", "Οκτώβριος", "Νοέμβριος", "Δεκέμβριος"][m - 1]


def greek_day(iso_weekday: int) -> str:
    return ["Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη", "Παρασκευή",
            "Σάββατο", "Κυριακή"][iso_weekday - 1]


def main() -> int:
    print("=" * 70)
    print("  ATHEX SQL + Power BI -- Δημιουργία βάσης δεδομένων")
    print("=" * 70)

    # --- 1. SSL ---------------------------------------------------------
    info = setup_ssl_for_antivirus()
    print(f"\n[1/5] Ρύθμιση HTTPS για antivirus ... {info or 'δεν χρειάζεται'}")

    try:
        import pandas as pd
        import yfinance as yf
    except ImportError as exc:
        print(f"\nΣΦΑΛΜΑ: λείπει βιβλιοθήκη ({exc.name}).")
        print("Τρέξε:  python -m pip install pandas yfinance")
        return 1

    # --- 2. Κατέβασμα ---------------------------------------------------
    tickers = [row[0] for row in UNIVERSE]
    print(f"\n[2/5] Κατέβασμα {len(tickers)} τίτλων από {START_DATE} έως {END_DATE} ...")
    print("      (παίρνει 1-2 λεπτά)")

    raw = yf.download(
        tickers,
        start=START_DATE,
        end=END_DATE,
        progress=False,
        auto_adjust=False,
        group_by="ticker",
        threads=True,
    )

    if raw.empty:
        print("\nΣΦΑΛΜΑ: δεν κατέβηκαν δεδομένα. Έλεγξε τη σύνδεση στο internet.")
        return 1

    # Από το "wide" σχήμα του yfinance (στήλες ανά μετοχή) σε "long"
    # (μία γραμμή ανά μετοχή/ημέρα) -- τη μορφή που θέλει μια βάση.
    frames = []
    for tk in tickers:
        if tk not in raw.columns.get_level_values(0):
            print(f"      ! {tk}: δεν βρέθηκε, παραλείπεται")
            continue

        df = raw[tk].copy().dropna(subset=["Close"])
        if df.empty:
            print(f"      ! {tk}: κενό, παραλείπεται")
            continue

        df = df.reset_index()
        df["ticker"] = tk
        frames.append(df)

    if not frames:
        print("\nΣΦΑΛΜΑ: κανένας τίτλος δεν επέστρεψε δεδομένα.")
        return 1

    long = pd.concat(frames, ignore_index=True)
    long["trade_date"] = pd.to_datetime(long["Date"]).dt.strftime("%Y-%m-%d")

    print(f"      OK: {len(long):,} γραμμές τιμών, {long['ticker'].nunique()} τίτλοι")

    # --- 3. Schema ------------------------------------------------------
    print(f"\n[3/5] Δημιουργία schema στο {DB_PATH.name} ...")

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_SQL)

    sqlite_version = conn.execute("SELECT sqlite_version()").fetchone()[0]
    print(f"      SQLite {sqlite_version}  (window functions: "
          f"{'ναι' if tuple(map(int, sqlite_version.split('.'))) >= (3, 25) else 'ΟΧΙ -- χρειάζεται 3.25+'})")

    # --- 4. Φόρτωση -----------------------------------------------------
    print("\n[4/5] Φόρτωση δεδομένων ...")

    loaded = set(long["ticker"].unique())
    conn.executemany(
        "INSERT INTO securities (ticker, name, name_gr, sector, is_index) VALUES (?,?,?,?,?)",
        [row for row in UNIVERSE if row[0] in loaded],
    )
    print(f"      securities : {conn.total_changes} γραμμές")

    # Ημερολόγιο: μόνο ημέρες που υπάρχουν στα δεδομένα, δηλαδή ημέρες
    # που το χρηματιστήριο ήταν ανοιχτό. Έτσι δεν χρειάζεται λίστα αργιών.
    dates = sorted(long["trade_date"].unique())
    cal_rows = []
    for d in dates:
        dt = datetime.strptime(d, "%Y-%m-%d")
        cal_rows.append((
            d, dt.year, (dt.month - 1) // 3 + 1, dt.month, greek_month(dt.month),
            f"{dt.year}-{dt.month:02d}", greek_day(dt.isoweekday()), dt.isoweekday(), 0,
        ))

    conn.executemany(
        """INSERT INTO calendar (trade_date, year, quarter, month, month_name,
                                 year_month, day_name, day_of_week, is_month_end)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        cal_rows,
    )
    print(f"      calendar   : {len(cal_rows):,} ημέρες συναλλαγών")

    # Σημαίωση της τελευταίας ημέρας συναλλαγών κάθε μήνα. Χρήσιμο για
    # μηνιαίες αποδόσεις: θέλεις την τιμή της 31ης, όχι τον μέσο όρο.
    conn.execute("""
        UPDATE calendar SET is_month_end = 1
        WHERE trade_date IN (
            SELECT MAX(trade_date) FROM calendar GROUP BY year_month
        )
    """)

    price_rows = long[["ticker", "trade_date", "Open", "High", "Low",
                       "Close", "Adj Close", "Volume"]].where(long.notna(), None)

    conn.executemany(
        """INSERT INTO prices (ticker, trade_date, open, high, low, close, adj_close, volume)
           VALUES (?,?,?,?,?,?,?,?)""",
        price_rows.itertuples(index=False, name=None),
    )
    conn.commit()

    n_prices = conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
    print(f"      prices     : {n_prices:,} γραμμές")

    # --- 5. Έλεγχοι ποιότητας ------------------------------------------
    # Μια βάση που δεν ελέγχεις είναι μια βάση που δεν εμπιστεύεσαι.
    print("\n[5/5] Έλεγχοι ποιότητας ...")

    checks = [
        ("Τιμές χωρίς μετοχή στον πίνακα securities",
         "SELECT COUNT(*) FROM prices p LEFT JOIN securities s USING (ticker) WHERE s.ticker IS NULL"),
        ("Τιμές χωρίς ημερομηνία στο ημερολόγιο",
         "SELECT COUNT(*) FROM prices p LEFT JOIN calendar c USING (trade_date) WHERE c.trade_date IS NULL"),
        ("Διπλές εγγραφές (μετοχή + ημέρα)",
         "SELECT COUNT(*) FROM (SELECT ticker, trade_date FROM prices GROUP BY 1,2 HAVING COUNT(*) > 1)"),
        ("Μηδενικές ή αρνητικές τιμές",
         "SELECT COUNT(*) FROM prices WHERE close <= 0 OR adj_close <= 0"),
        ("Ημερήσιες μεταβολές άνω του 35% (ύποπτες)",
         """SELECT COUNT(*) FROM v_daily_returns
            WHERE daily_return_pct IS NOT NULL AND ABS(daily_return_pct) > 35"""),
    ]

    all_ok = True
    for label, sql in checks:
        n = conn.execute(sql).fetchone()[0]
        flag = "OK  " if n == 0 else "ΠΡΟΣΟΧΗ"
        if n:
            all_ok = False
        print(f"      [{flag}] {label}: {n}")

    # Σύνοψη περιεχομένου
    print("\n" + "-" * 70)
    rows = conn.execute("""
        SELECT s.sector,
               COUNT(DISTINCT s.ticker) AS securities,
               COUNT(p.trade_date)      AS price_rows
        FROM securities s
        LEFT JOIN prices p USING (ticker)
        GROUP BY s.sector
        ORDER BY price_rows DESC
    """).fetchall()

    print(f"  {'ΚΛΑΔΟΣ':<16}{'ΤΙΤΛΟΙ':>8}{'ΓΡΑΜΜΕΣ':>10}")
    for sector, n_sec, n_rows in rows:
        print(f"  {sector:<16}{n_sec:>8}{n_rows:>10,}")

    date_range = conn.execute("SELECT MIN(trade_date), MAX(trade_date) FROM prices").fetchone()
    print(f"\n  Περίοδος: {date_range[0]}  έως  {date_range[1]}")
    print(f"  Αρχείο  : {DB_PATH}")
    print(f"  Μέγεθος : {DB_PATH.stat().st_size / 1024:.0f} KB")

    conn.close()

    print("\n" + "=" * 70)
    print("  ΕΤΟΙΜΟ" + ("" if all_ok else "  (με προειδοποιήσεις -- δες παραπάνω)"))
    print("=" * 70)
    print("\nΕπόμενο βήμα:  python run_query.py 1")
    print("               (ή άνοιξε το 02_queries.sql για να δεις τα ερωτήματα)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
