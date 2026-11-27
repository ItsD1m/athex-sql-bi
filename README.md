# athex-sql-bi

SQL and Power BI analytics on the Athens Exchange, built on real prices.

**25 securities · 936 trading days · 23,382 price rows · January 2023 → October 2026**

Twelve SQL queries ordered from `SELECT` to rolling beta, each annotated with what it
does and why that technique matters. A SQLite database with integrity enforced in the
schema, a star-schema export, and 36 DAX measures behind a Power BI dashboard.

> Ελληνικός οδηγός, με την πλήρη εξήγηση κάθε ερωτήματος: [`README.el.md`](README.el.md)

---

## The database

Three tables and a view, built by `01_build_database.py` (438 lines):

```
securities        25 rows    ticker, name, name_gr, sector, is_index
calendar         936 rows    trade_date, year, quarter, month, month_name, weekday
prices        23,382 rows    ticker, trade_date, open, high, low, close, adj_close, volume
v_daily_returns   view       ticker, trade_date, daily_return_pct, turnover_eur
```

Data quality is a **schema constraint, not a cleanup script**:

```sql
CHECK (high IS NULL OR low IS NULL OR high >= low)
CHECK (close > 0 AND adj_close > 0)
CHECK (volume IS NULL OR volume >= 0)
CHECK (quarter BETWEEN 1 AND 4)
CHECK (month   BETWEEN 1 AND 12)
```

A bad row cannot enter the table. Indexed on `(trade_date)` and `(ticker, trade_date)`.

## The twelve queries

`02_queries.sql` — 759 lines. 28 joins, 21 window functions, 13 `PARTITION BY`,
11 `LAG`, 8 CTEs, 6 `NTILE`, 5 `RANK`.

| # | Level | Technique | Question it answers |
|---|---|---|---|
| 1 | easy | `SELECT`, `WHERE`, `ORDER BY` | Which bank stocks are in the database? |
| 2 | easy | Subquery, `LIMIT` | The 10 most expensive stocks on the latest session |
| 3 | easy | `GROUP BY`, aggregates, `HAVING` | Which ATHEX sectors concentrate the most turnover? |
| 4 | medium | Three-table `JOIN` | How did each sector perform, year by year? |
| 5 | medium | `CASE WHEN` | Up days versus down days per stock |
| 6 | medium | Time grouping, compounding | The General Index's true monthly return |
| 7 | **hard** | `LAG`, `PARTITION BY` | The 15 largest single-day moves, and on what news |
| 8 | **hard** | Rolling averages, crossovers | Where the 20-day average crossed the 50-day |
| 9 | **hard** | Running maximum | Drawdown from each stock's own high |
| 10 | mid | CTE, standard deviation, annualisation | Best return per unit of risk |
| 11 | mid | `RANK`, `DENSE_RANK`, `NTILE` | 12-month performance ranking, split into quintiles |
| 12 | mid+ | Beta, correlation, index comparison | How closely each stock tracks the market, and who beats it |

### Query 12, actual output

```
ticker       name              sector        days  beta    r2   stock%  index%  alpha%  note
TPEIR.AT     Piraeus Bank      Banks          934  1.72  0.72    60.9    28.6    13.9
EUROB.AT     Eurobank          Banks          918  1.49  0.67    47.3    28.6     6.2
ETE.AT       National Bank     Banks          935  1.46  0.63    47.9    28.8     7.4
VIO.AT       Viohalco          Industrials    935  1.19  0.38    45.0    28.8    11.3
PPC.AT       PPC               Utilities      935  1.09  0.50    39.0    28.8     7.9
CENER.AT     Cenergy           Industrials    935  0.98  0.29    60.6    28.8    32.3
MOH.AT       Motor Oil         Energy         935  0.74  0.22    41.1    28.8    18.8   low R2 — beta unreliable
SAR.AT       Sarantis          Consumer       935  0.55  0.13    21.1    28.8     3.7   low R2 — beta unreliable
EYDAP.AT     EYDAP             Utilities      935  0.54  0.14    19.3    28.8     2.2   low R2 — beta unreliable
```

The query **flags its own unreliable output**. Greek banks move with the index and the
regression holds (β 1.46-1.72 at R² 0.63-0.72), so their beta means something.
Defensive names sit at R² 0.13-0.29 — a beta computed there is noise, and the query
says so in its own result set rather than leaving the reader to discover it.

## Power BI layer

`03_export_for_powerbi.py` exports a **star schema** — `fact_prices`,
`fact_risk_metrics`, `dim_securities`, `dim_calendar` — and `dax_measures.txt` carries
**36 DAX measures** (index level, period return, average daily turnover, rolling
volatility, drawdown), each with an explanation of the pattern it uses.
[`ODIGOS_POWERBI.md`](ODIGOS_POWERBI.md) is a step-by-step build guide for the dashboard.

## Running it

```bash
python -m pip install pandas yfinance

python 01_build_database.py        # fetch prices, build athex.db with validation  (~2 min)
python run_query.py                # list the 12 queries
python run_query.py 12             # run one
python run_query.py 12 --sql       # run one and show its SQL
python run_query.py all            # run all, in order
python 03_export_for_powerbi.py    # write the star-schema CSVs
```

SQLite ships with Python — nothing to install for the database itself.

`01_build_database.py` also contains `setup_ssl_for_antivirus()`, which rebuilds the
certificate bundle from the Windows certificate store. Some antivirus products
man-in-the-middle HTTPS and break Python's TLS verification; without this the fetch
fails with `CERTIFICATE_VERIFY_FAILED` on an otherwise healthy machine.

## Data

Prices come from Yahoo Finance and are **not redistributed here** — `athex.db` and
`exports/` are generated, git-ignored, and rebuilt from source by the two commands
above.

---

MIT licensed.
