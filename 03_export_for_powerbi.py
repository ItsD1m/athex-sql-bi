"""
03_export_for_powerbi.py
========================
Εξάγει τα δεδομένα από τη βάση σε CSV, στη μορφή που θέλει το Power BI.

ΤΡΕΞΕ ΤΟ ΔΕΥΤΕΡΟ:  python 03_export_for_powerbi.py

ΓΙΑΤΙ CSV ΚΑΙ ΟΧΙ ΑΠΕΥΘΕΙΑΣ ΣΥΝΔΕΣΗ
-----------------------------------
Το Power BI δεν διαβάζει SQLite χωρίς να εγκαταστήσεις ODBC driver. Το CSV
δουλεύει αμέσως, παντού, και είναι ο τρόπος που δουλεύουν πάρα πολλές
ομάδες BI στην πραγματικότητα -- η βάση βγάζει extract, το BI το διαβάζει.

ΤΙ ΒΓΑΖΕΙ (star schema -- 4 αρχεία)
-----------------------------------
    dim_securities.csv    25 γραμμές     ποια μετοχή είναι ποια
    dim_calendar.csv      936 γραμμές    το ημερολόγιο
    fact_prices.csv       23.382 γραμμές τιμές + ημερήσιες αποδόσεις
    fact_risk_metrics.csv 24 γραμμές     beta, Sharpe, drawdown ανά μετοχή

Τα δύο "dim" είναι οι περιγραφές, τα δύο "fact" τα νούμερα. Στο Power BI
θα συνδέσεις τα fact με τα dim -- αυτό είναι το μοντέλο.

ΓΙΑΤΙ ΞΕΧΩΡΙΣΤΟ fact_risk_metrics
---------------------------------
Το beta και το Sharpe απαιτούν συνδιασπορά και τυπική απόκλιση πάνω σε
ολόκληρη τη σειρά. Το DAX μπορεί να τα κάνει, αλλά γίνεται δυσανάγνωστο
και αργό. Ο κανόνας που ακολουθούν οι ομάδες BI: ό,τι είναι σταθερό
υπολογισμένο στη βάση, ό,τι πρέπει να αντιδρά στα φίλτρα σε DAX.
"""

from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "athex.db"
OUT_DIR = HERE / "exports"

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Τα τέσσερα extracts.
#
# Οι επικεφαλίδες είναι σκόπιμα στα αγγλικά και με κάτω παύλα: το Power BI
# τις χρησιμοποιεί ως ονόματα στηλών στο μοντέλο, και ελληνικά ή κενά
# κάνουν τα DAX measures άσχημα να γραφτούν ([Daily Return %] vs
# [daily_return_pct]). Τις ελληνικές ετικέτες τις βάζεις στο Power BI.
# ---------------------------------------------------------------------------
EXPORTS: dict[str, str] = {

    # --- DIMENSION 1: οι μετοχές -------------------------------------------
    "dim_securities": """
        SELECT
            ticker,
            name        AS security_name,
            name_gr     AS security_name_gr,
            sector,
            is_index
        FROM securities
        ORDER BY is_index, sector, ticker
    """,

    # --- DIMENSION 2: το ημερολόγιο ----------------------------------------
    "dim_calendar": """
        SELECT
            trade_date,
            year,
            quarter,
            month,
            month_name,
            year_month,
            day_name,
            day_of_week,
            is_month_end,
            -- Ετικέτα τριμήνου, έτοιμη για άξονα γραφήματος
            year || '-Q' || quarter AS year_quarter
        FROM calendar
        ORDER BY trade_date
    """,

    # --- FACT 1: τιμές και ημερήσιες αποδόσεις -----------------------------
    "fact_prices": """
        SELECT
            p.ticker,
            p.trade_date,
            ROUND(p.open, 4)        AS open_price,
            ROUND(p.high, 4)        AS high_price,
            ROUND(p.low, 4)         AS low_price,
            ROUND(p.close, 4)       AS close_price,
            ROUND(p.adj_close, 4)   AS adj_close,
            p.volume,
            ROUND(p.volume * p.close, 2) AS turnover_eur,

            -- Ημερήσια απόδοση
            ROUND(
                100.0 * (p.adj_close - LAG(p.adj_close) OVER w)
                      / LAG(p.adj_close) OVER w
            , 4) AS daily_return_pct,

            -- Κινητοί μέσοι, για γραμμές τάσης στο γράφημα
            ROUND(AVG(p.adj_close) OVER (
                PARTITION BY p.ticker ORDER BY p.trade_date
                ROWS BETWEEN 19 PRECEDING AND CURRENT ROW), 4) AS ma20,
            ROUND(AVG(p.adj_close) OVER (
                PARTITION BY p.ticker ORDER BY p.trade_date
                ROWS BETWEEN 49 PRECEDING AND CURRENT ROW), 4) AS ma50,

            -- Το υψηλό μέχρι σήμερα και το drawdown από αυτό.
            -- Υπολογισμένο εδώ επειδή το running maximum σε DAX απαιτεί
            -- EARLIER() ή μεταβλητές και γίνεται δυσανάγνωστο.
            ROUND(MAX(p.adj_close) OVER (
                PARTITION BY p.ticker ORDER BY p.trade_date
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 4) AS peak_to_date,
            ROUND(100.0 * (p.adj_close / MAX(p.adj_close) OVER (
                PARTITION BY p.ticker ORDER BY p.trade_date
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) - 1), 3) AS drawdown_pct

        FROM prices AS p
        WINDOW w AS (PARTITION BY p.ticker ORDER BY p.trade_date)
        ORDER BY p.ticker, p.trade_date
    """,

    # --- FACT 2: οι δείκτες ρίσκου ανά μετοχή ------------------------------
    "fact_risk_metrics": """
        WITH stock AS (
            SELECT
                p.ticker,
                p.trade_date,
                (p.adj_close / LAG(p.adj_close) OVER (PARTITION BY p.ticker ORDER BY p.trade_date) - 1) AS ret
            FROM prices AS p
            JOIN securities AS s ON s.ticker = p.ticker
            WHERE s.is_index = 0
        ),
        market AS (
            SELECT
                trade_date,
                (adj_close / LAG(adj_close) OVER (ORDER BY trade_date) - 1) AS mkt_ret
            FROM prices
            WHERE ticker = 'GD.AT'
        ),
        paired AS (
            SELECT st.ticker, st.ret, mk.mkt_ret
            FROM stock  AS st
            JOIN market AS mk ON mk.trade_date = st.trade_date
            WHERE st.ret IS NOT NULL AND mk.mkt_ret IS NOT NULL
        ),
        moments AS (
            SELECT
                ticker,
                COUNT(*)                                               AS obs,
                AVG(ret)                                               AS mean_ret,
                AVG(ret * ret) - AVG(ret) * AVG(ret)                   AS var_ret,
                AVG(mkt_ret * mkt_ret) - AVG(mkt_ret) * AVG(mkt_ret)   AS var_mkt,
                AVG(ret * mkt_ret) - AVG(ret) * AVG(mkt_ret)           AS covar,
                AVG(CASE WHEN ret < 0 THEN ret * ret ELSE 0 END)       AS downside_var,
                AVG(mkt_ret)                                           AS mean_mkt
            FROM paired
            GROUP BY ticker
        ),
        drawdown AS (
            SELECT
                ticker,
                MIN(100.0 * (adj_close / peak - 1)) AS max_drawdown_pct
            FROM (
                SELECT
                    p.ticker,
                    p.adj_close,
                    MAX(p.adj_close) OVER (
                        PARTITION BY p.ticker ORDER BY p.trade_date
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS peak
                FROM prices AS p
                JOIN securities AS s ON s.ticker = p.ticker
                WHERE s.is_index = 0
            )
            GROUP BY ticker
        )
        SELECT
            m.ticker,
            m.obs                                                      AS observations,
            ROUND(100 * m.mean_ret * 252, 3)                           AS annual_return_pct,
            ROUND(100 * SQRT(m.var_ret) * SQRT(252), 3)                AS annual_volatility_pct,
            ROUND(100 * SQRT(m.downside_var) * SQRT(252), 3)           AS downside_volatility_pct,
            ROUND((m.mean_ret * 252 - 0.0325) / (SQRT(m.var_ret) * SQRT(252)), 4)      AS sharpe_ratio,
            ROUND((m.mean_ret * 252 - 0.0325) / (SQRT(m.downside_var) * SQRT(252)), 4) AS sortino_ratio,
            ROUND(m.covar / m.var_mkt, 4)                              AS beta,
            ROUND(POW(m.covar / (SQRT(m.var_ret) * SQRT(m.var_mkt)), 2), 4) AS r_squared,
            ROUND(100 * (m.mean_ret * 252 - 0.0325
                         - (m.covar / m.var_mkt) * (m.mean_mkt * 252 - 0.0325)), 3) AS alpha_pct,
            ROUND(d.max_drawdown_pct, 3)                               AS max_drawdown_pct,
            -- Calmar: ετήσια απόδοση προς το χειρότερο drawdown.
            ROUND((m.mean_ret * 252) / ABS(d.max_drawdown_pct / 100.0), 4) AS calmar_ratio
        FROM moments  AS m
        JOIN drawdown AS d ON d.ticker = m.ticker
        ORDER BY sharpe_ratio DESC
    """,
}


def main() -> int:
    print("=" * 70)
    print("  Εξαγωγή δεδομένων για Power BI")
    print("=" * 70)

    if not DB_PATH.exists():
        print("\nΣΦΑΛΜΑ: δεν υπάρχει η βάση athex.db")
        print("Τρέξε πρώτα:  python 01_build_database.py")
        return 1

    OUT_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    total_rows = 0
    for name, sql in EXPORTS.items():
        try:
            cur = conn.execute(sql)
        except sqlite3.Error as exc:
            print(f"\n  ΣΦΑΛΜΑ στο {name}: {exc}")
            conn.close()
            return 1

        columns = [d[0] for d in cur.description]
        rows = cur.fetchall()
        path = OUT_DIR / f"{name}.csv"

        # utf-8-sig (με BOM): χωρίς αυτό το Power BI και το Excel στα
        # Windows διαβάζουν τα ελληνικά σαν κινέζικα.
        # Τελικά κενή γραμμή: newline="" για να μην μπουν διπλά \r\n.
        with path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh, delimiter=",", quoting=csv.QUOTE_MINIMAL)
            writer.writerow(columns)
            writer.writerows(rows)

        size_kb = path.stat().st_size / 1024
        total_rows += len(rows)
        print(f"\n  {name}.csv")
        print(f"      {len(rows):>7,} γραμμές | {len(columns):>2} στήλες | {size_kb:>8,.0f} KB")
        print(f"      στήλες: {', '.join(columns[:6])}{' ...' if len(columns) > 6 else ''}")

    conn.close()

    print("\n" + "-" * 70)
    print(f"  Σύνολο: {total_rows:,} γραμμές σε {len(EXPORTS)} αρχεία")
    print(f"  Φάκελος: {OUT_DIR}")
    print("\n" + "=" * 70)
    print("  ΕΤΟΙΜΟ")
    print("=" * 70)
    print("\nΕπόμενο βήμα: άνοιξε το ODIGOS_POWERBI.md και ακολούθησε τα βήματα.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
