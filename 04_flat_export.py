"""
Ενώνει τα 4 CSV του exports/ σε ΕΝΑ επίπεδο αρχείο για Power BI.

Σκοπός: μηδενική μοντελοποίηση στο Power BI. Ούτε σχέσεις, ούτε Power Query,
ούτε διόρθωση τύπων. Φορτώνεις το αρχείο και σέρνεις πεδία.

Μορφή εξόδου: ελληνικά Windows — διαχωριστικό ';', υποδιαστολή ',', UTF-8 με BOM.
Έτσι το Power BI με ελληνικά regional settings το διαβάζει σωστά χωρίς ρυθμίσεις.

Τρέξιμο:  python 04_flat_export.py
Έξοδος:   exports/athex_flat.csv
"""

from pathlib import Path

import pandas as pd

EXPORTS = Path(__file__).parent / "exports"
OUT = EXPORTS / "athex_flat.csv"


def main():
    prices = pd.read_csv(EXPORTS / "fact_prices.csv")
    securities = pd.read_csv(EXPORTS / "dim_securities.csv")
    calendar = pd.read_csv(EXPORTS / "dim_calendar.csv")
    risk = pd.read_csv(EXPORTS / "fact_risk_metrics.csv")

    df = (
        prices.merge(securities, on="ticker", how="left")
        .merge(calendar, on="trade_date", how="left")
        .merge(risk, on="ticker", how="left")
    )

    # Μία στήλη ανά έννοια, με ελληνικά ονόματα: ό,τι βλέπεις στο Power BI
    # είναι ό,τι γράφει εδώ.
    out = pd.DataFrame(
        {
            "Ημερομηνία": df["trade_date"],
            "Σύμβολο": df["ticker"],
            "Μετοχή": df["security_name_gr"],
            "Κλάδος": df["sector"],
            "Είναι δείκτης": df["is_index"].map({0: "Όχι", 1: "Ναι"}),
            "Έτος": df["year"],
            "Τρίμηνο": df["year_quarter"],
            "Μήνας": df["year_month"],
            "Όνομα μήνα": df["month_name"],
            "Τιμή κλεισίματος": df["close_price"],
            "Ημερήσια απόδοση %": df["daily_return_pct"],
            "Όγκος": df["volume"],
            "Τζίρος €": df["turnover_eur"],
            "MA20": df["ma20"],
            "MA50": df["ma50"],
            "Drawdown %": df["drawdown_pct"],
            # Δείκτες ρίσκου: ίδιοι για κάθε μέρα της ίδιας μετοχής.
            # Στο Power BI χρησιμοποίησέ τους πάντα με Average, όχι Sum.
            "Ετήσια απόδοση %": df["annual_return_pct"],
            "Ετήσια μεταβλητότητα %": df["annual_volatility_pct"],
            "Sharpe": df["sharpe_ratio"],
            "Sortino": df["sortino_ratio"],
            "Beta": df["beta"],
            "Max drawdown %": df["max_drawdown_pct"],
        }
    )

    out = out.sort_values(["Ημερομηνία", "Σύμβολο"])

    # sep=';' και decimal=',' = η μορφή που περιμένουν τα ελληνικά Windows.
    # BOM ώστε να μη σπάσουν τα ελληνικά ονόματα στηλών.
    out.to_csv(OUT, index=False, sep=";", decimal=",", encoding="utf-8-sig")

    print(f"OK  {OUT}")
    print(f"    {len(out):,} γραμμές x {len(out.columns)} στήλες")
    print(f"    {out['Σύμβολο'].nunique()} μετοχές, "
          f"{out['Ημερομηνία'].min()} έως {out['Ημερομηνία'].max()}")


if __name__ == "__main__":
    main()
