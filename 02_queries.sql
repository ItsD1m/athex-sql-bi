/* ===========================================================================
   02_queries.sql  --  12 ερωτήματα SQL, από το απλό στο σύνθετο
   ===========================================================================

   ΠΩΣ ΤΑ ΤΡΕΧΕΙΣ
   --------------
       python run_query.py 1        <- ένα ερώτημα
       python run_query.py all      <- όλα, με τη σειρά
       python run_query.py 7 --sql  <- δείχνει και τον κώδικα SQL

   ΓΙΑΤΙ ΑΥΤΑ ΤΑ 12
   ----------------
   Δεν είναι τυχαία. Είναι οι έννοιες που ρωτούν σε συνεντεύξεις για θέσεις
   Data Analyst και BI Developer, με αυτή τη σειρά δυσκολίας:

       1-3    SELECT, WHERE, ORDER BY, GROUP BY         -- τα βασικά
       4-6    JOIN, CASE WHEN, ομαδοποίηση ανά χρόνο    -- το ψωμοτύρι
       7-9    Window functions (LAG, AVG OVER, MAX OVER) -- εδώ ξεχωρίζεις
       10-12  CTE, RANK, NTILE, σύνθετοι υπολογισμοί     -- επίπεδο mid

   Το 90% των υποψηφίων κολλάει στα window functions. Αν καταλάβεις τα
   ερωτήματα 7 έως 9, είσαι μπροστά από τους περισσότερους.

   Η ΒΑΣΗ
   ------
       securities (25 γραμμές)  : ticker, name, name_gr, sector, is_index
       calendar   (936 γραμμές) : trade_date, year, quarter, month, month_name, ...
       prices     (23.382)      : ticker, trade_date, open, high, low, close,
                                  adj_close, volume
       v_daily_returns (view)   : ticker, trade_date, daily_return_pct, turnover_eur

   =========================================================================== */


/* ===========================================================================
   @query 1 | ΕΥΚΟΛΟ | SELECT, WHERE, ORDER BY
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Ποιες τραπεζικές μετοχές έχουμε στη βάση;

   ΜΑΘΑΙΝΕΙΣ: Τη σκελετική δομή κάθε ερωτήματος SQL. Διαβάζεται έτσι:
                SELECT  -> ποιες στήλες θέλω
                FROM    -> από ποιον πίνακα
                WHERE   -> ποιες γραμμές κρατώ
                ORDER BY-> με τι σειρά τις δείχνω

              Η SQL εκτελείται με άλλη σειρά από αυτή που γράφεται: πρώτα
              βρίσκει τον πίνακα (FROM), μετά φιλτράρει (WHERE), μετά
              διαλέγει στήλες (SELECT), τελευταία ταξινομεί (ORDER BY).
              Αυτό εξηγεί γιατί δεν μπορείς να χρησιμοποιήσεις ένα alias
              του SELECT μέσα στο WHERE.
   =========================================================================== */
SELECT
    ticker,
    name_gr    AS onoma,
    name       AS name_intl,
    sector     AS klados
FROM securities
WHERE sector = 'Banks'
ORDER BY name_gr;


/* ===========================================================================
   @query 2 | ΕΥΚΟΛΟ | Υποερώτημα (subquery), LIMIT
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Ποιες είναι οι 10 ακριβότερες μετοχές στην τελευταία
              συνεδρίαση, και πόσο απέχουν από το υψηλό της περιόδου;

   ΜΑΘΑΙΝΕΙΣ: Υποερώτημα στο WHERE. Το
                  WHERE trade_date = (SELECT MAX(trade_date) FROM prices)
              σημαίνει "κράτα μόνο την πιο πρόσφατη μέρα". Το γράφουμε
              έτσι και όχι με σταθερή ημερομηνία ώστε το ερώτημα να
              δουλεύει και αύριο, χωρίς αλλαγή.

              ΠΡΟΣΟΧΗ σε αυτό που ΔΕΝ κάναμε: δεν γράψαμε
              ORDER BY close DESC LIMIT 10 πάνω σε όλον τον πίνακα. Αυτό
              θα έδινε τις 10 ακριβότερες *τιμές όλων των ημερών*, που
              μπορεί να είναι 10 γραμμές της ίδιας μετοχής. Κλασική
              παγίδα σε συνεντεύξεις.
   =========================================================================== */
SELECT
    p.ticker,
    s.name_gr                                   AS onoma,
    s.sector                                    AS klados,
    ROUND(p.close, 2)                           AS timi_kleisimatos,
    ROUND(p.volume / 1000.0, 1)                 AS ogkos_xiliades,
    -- Το υψηλό όλης της περιόδου για τη συγκεκριμένη μετοχή. Ένα
    -- συσχετισμένο υποερώτημα: εκτελείται μία φορά για κάθε γραμμή και
    -- βλέπει το p.ticker της εξωτερικής γραμμής.
    ROUND((SELECT MAX(h.high) FROM prices h WHERE h.ticker = p.ticker), 2) AS ypsilo_periodou,
    ROUND(100.0 * (p.close / (SELECT MAX(h.high) FROM prices h WHERE h.ticker = p.ticker) - 1), 1)
                                                AS apostasi_apo_ypsilo_pct
FROM prices AS p
JOIN securities AS s ON s.ticker = p.ticker
WHERE p.trade_date = (SELECT MAX(trade_date) FROM prices)
  AND s.is_index = 0                -- έξω ο δείκτης, συγκρίνουμε μετοχές
ORDER BY p.close DESC
LIMIT 10;


/* ===========================================================================
   @query 3 | ΕΥΚΟΛΟ | GROUP BY, συναρτήσεις συνάθροισης, HAVING
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Ποιοι κλάδοι του ΧΑ συγκεντρώνουν τον περισσότερο τζίρο;

   ΜΑΘΑΙΝΕΙΣ: GROUP BY = "σπάσε τα δεδομένα σε ομάδες και δώσε μου έναν
              αριθμό για κάθε ομάδα". Οι συναρτήσεις COUNT, SUM, AVG, MIN,
              MAX δουλεύουν πάνω σε κάθε ομάδα.

              Η διαφορά WHERE / HAVING, που ρωτιέται συνεχώς:
                  WHERE  φιλτράρει ΓΡΑΜΜΕΣ, πριν την ομαδοποίηση
                  HAVING φιλτράρει ΟΜΑΔΕΣ, μετά την ομαδοποίηση
              Δεν μπορείς να γράψεις WHERE SUM(...) > 100 -- το SUM δεν
              υπάρχει ακόμα όταν εκτελείται το WHERE.
   =========================================================================== */
SELECT
    s.sector                                        AS klados,
    COUNT(DISTINCT s.ticker)                        AS metoxes,
    -- Μέσος ημερήσιος τζίρος του κλάδου, σε εκατομμύρια ευρώ
    ROUND(SUM(p.volume * p.close) / 1e6 / COUNT(DISTINCT p.trade_date), 2)
                                                    AS mesos_imerisios_tziros_ekat,
    ROUND(AVG(p.close), 2)                          AS mesi_timi,
    MIN(p.trade_date)                               AS apo,
    MAX(p.trade_date)                               AS eos
FROM prices AS p
JOIN securities AS s ON s.ticker = p.ticker
WHERE s.is_index = 0
GROUP BY s.sector
HAVING COUNT(DISTINCT s.ticker) >= 1               -- κράτα κλάδους με τουλάχιστον 1 μετοχή
ORDER BY mesos_imerisios_tziros_ekat DESC;


/* ===========================================================================
   @query 4 | ΜΕΣΑΙΟ | JOIN τριών πινάκων
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Πώς πήγε κάθε κλάδος ανά έτος;

   ΜΑΘΑΙΝΕΙΣ: Το JOIN ενώνει πίνακες. Εδώ ενώνουμε και τους τρεις:
                  prices (τα νούμερα)
                    + securities (ποια μετοχή είναι, σε ποιον κλάδο)
                    + calendar   (ποια χρονιά είναι)

              Αυτό είναι ακριβώς το star schema σε δράση: ο κεντρικός
              πίνακας γεγονότων ενώνεται με τους περιγραφικούς.

              Τύποι JOIN:
                  INNER JOIN -> μόνο ό,τι ταιριάζει και στους δύο (το
                                προεπιλεγμένο όταν γράφεις απλό JOIN)
                  LEFT JOIN  -> όλα από τον αριστερό, NULL όπου δεν βρεθεί
              Εδώ INNER είναι σωστό: μια τιμή χωρίς μετοχή ή χωρίς
              ημερομηνία θα ήταν σφάλμα δεδομένων, όχι χρήσιμη γραμμή.
   =========================================================================== */
SELECT
    c.year                                          AS etos,
    s.sector                                        AS klados,
    COUNT(DISTINCT s.ticker)                        AS metoxes,
    COUNT(*)                                        AS grammes,
    ROUND(AVG(r.daily_return_pct), 4)               AS mesi_imerisia_apodosi_pct,
    -- Άθροισμα ημερήσιων αποδόσεων: πρόχειρη εκτίμηση της ετήσιας.
    -- Δεν είναι ακριβής (δεν ανατοκίζει), αλλά για σύγκριση κλάδων αρκεί.
    ROUND(SUM(r.daily_return_pct), 1)               AS athroisma_apodoseon_pct
FROM v_daily_returns AS r
JOIN securities AS s ON s.ticker     = r.ticker
JOIN calendar   AS c ON c.trade_date = r.trade_date
WHERE s.is_index = 0
  AND r.daily_return_pct IS NOT NULL               -- η 1η μέρα δεν έχει προηγούμενη
GROUP BY c.year, s.sector
ORDER BY c.year DESC, athroisma_apodoseon_pct DESC;


/* ===========================================================================
   @query 5 | ΜΕΣΑΙΟ | CASE WHEN -- συνθήκες μέσα στο ερώτημα
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Πόσες μέρες ανεβαίνει και πόσες κατεβαίνει κάθε μετοχή; Και
              όταν ανεβαίνει, ανεβαίνει περισσότερο από όσο πέφτει;

   ΜΑΘΑΙΝΕΙΣ: Το CASE WHEN είναι το "if" της SQL. Το κόλπο που πρέπει να
              ξέρεις είναι ο συνδυασμός με SUM:

                  SUM(CASE WHEN συνθήκη THEN 1 ELSE 0 END)

              μετράει πόσες γραμμές πληρούν τη συνθήκη. Λέγεται
              "conditional aggregation" και σου επιτρέπει να βγάλεις
              πολλά διαφορετικά μετρήματα σε ένα πέρασμα, αντί για
              πολλαπλά ερωτήματα.

              ΓΙΑΤΙ ΕΝΔΙΑΦΕΡΕΙ: μια μετοχή μπορεί να ανεβαίνει τις
              περισσότερες μέρες και να χάνει χρήματα, αν οι λίγες
              πτωτικές μέρες είναι πολύ μεγάλες. Αυτή η ασυμμετρία είναι
              το πρώτο πράγμα που κοιτάζει ένας risk manager.
   =========================================================================== */
SELECT
    r.ticker,
    s.name_gr                                                           AS onoma,
    COUNT(*)                                                            AS imeres,
    SUM(CASE WHEN r.daily_return_pct > 0 THEN 1 ELSE 0 END)             AS anodikes,
    SUM(CASE WHEN r.daily_return_pct < 0 THEN 1 ELSE 0 END)             AS kathodikes,
    ROUND(100.0 * SUM(CASE WHEN r.daily_return_pct > 0 THEN 1 ELSE 0 END) / COUNT(*), 1)
                                                                        AS pct_anodikon,
    -- Μέσο κέρδος στις ανοδικές και μέση ζημιά στις καθοδικές.
    -- Το CASE μέσα στο AVG αγνοεί τις υπόλοιπες γραμμές (γίνονται NULL,
    -- και το AVG παραβλέπει τα NULL).
    ROUND(AVG(CASE WHEN r.daily_return_pct > 0 THEN r.daily_return_pct END), 3)
                                                                        AS meso_kerdos_pct,
    ROUND(AVG(CASE WHEN r.daily_return_pct < 0 THEN r.daily_return_pct END), 3)
                                                                        AS mesi_zimia_pct,
    -- Λόγος κέρδους/ζημιάς. Πάνω από 1 = τα κέρδη είναι μεγαλύτερα από
    -- τις ζημιές κατά μέσο όρο.
    ROUND(
        AVG(CASE WHEN r.daily_return_pct > 0 THEN r.daily_return_pct END)
        / ABS(AVG(CASE WHEN r.daily_return_pct < 0 THEN r.daily_return_pct END))
    , 2)                                                                AS logos_kerdos_zimia
FROM v_daily_returns AS r
JOIN securities AS s ON s.ticker = r.ticker
WHERE r.daily_return_pct IS NOT NULL
  AND s.is_index = 0
GROUP BY r.ticker, s.name_gr
ORDER BY logos_kerdos_zimia DESC;


/* ===========================================================================
   @query 6 | ΜΕΣΑΙΟ | Ομαδοποίηση ανά χρόνο, σωστές μηνιαίες αποδόσεις
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Ποια ήταν η πραγματική μηνιαία απόδοση του Γενικού Δείκτη;

   ΜΑΘΑΙΝΕΙΣ: Πώς υπολογίζεις σωστά απόδοση περιόδου. Η λάθος μέθοδος
              είναι να αθροίσεις τις ημερήσιες αποδόσεις. Η σωστή είναι
              να πάρεις την τιμή της τελευταίας μέρας του μήνα και να τη
              συγκρίνεις με την τελευταία του προηγούμενου.

              Γι' αυτό ο πίνακας calendar έχει τη στήλη is_month_end:
              σημειώνει την τελευταία *ημέρα συναλλαγών* κάθε μήνα, που
              δεν είναι η 30ή/31η αν πέφτει Σαββατοκύριακο ή αργία.

              Το LAG() εδώ είναι η πρώτη γεύση από window function:
              "δώσε μου την τιμή της προηγούμενης γραμμής".
   =========================================================================== */
WITH month_end_prices AS (
    SELECT
        c.year_month,
        c.year,
        c.month_name,
        p.adj_close
    FROM prices   AS p
    JOIN calendar AS c ON c.trade_date = p.trade_date
    WHERE p.ticker = 'GD.AT'
      AND c.is_month_end = 1
)
SELECT
    year_month                                              AS minas,
    year                                                    AS etos,
    month_name                                              AS onoma_mina,
    ROUND(adj_close, 1)                                     AS deiktis,
    ROUND(LAG(adj_close) OVER (ORDER BY year_month), 1)      AS proigoumenos_minas,
    ROUND(100.0 * (adj_close / LAG(adj_close) OVER (ORDER BY year_month) - 1), 2)
                                                            AS miniaia_apodosi_pct,
    -- Οπτικό μπαρ: κάθε αστερίσκος είναι 1%. Τυπώνεται στο τερματικό και
    -- δίνει αμέσως εικόνα χωρίς γράφημα.
    CASE
        WHEN LAG(adj_close) OVER (ORDER BY year_month) IS NULL THEN ''
        WHEN adj_close >= LAG(adj_close) OVER (ORDER BY year_month)
            THEN '+' || SUBSTR('++++++++++++++++++++', 1,
                 CAST(100.0 * (adj_close / LAG(adj_close) OVER (ORDER BY year_month) - 1) AS INTEGER))
        ELSE '-' || SUBSTR('--------------------', 1,
                 CAST(ABS(100.0 * (adj_close / LAG(adj_close) OVER (ORDER BY year_month) - 1)) AS INTEGER))
    END                                                     AS grafima
FROM month_end_prices
ORDER BY year_month DESC
LIMIT 24;


/* ===========================================================================
   @query 7 | ΔΥΣΚΟΛΟ | WINDOW FUNCTIONS -- LAG και PARTITION BY
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Ποιες ήταν οι 15 μεγαλύτερες ημερήσιες κινήσεις στο ΧΑ, και
              τι συνέβαινε εκείνη τη μέρα στην αγορά συνολικά;

   ΜΑΘΑΙΝΕΙΣ: Τα window functions είναι η πιο σημαντική έννοια SQL για
              δουλειά σε δεδομένα, και η πιο συχνή ερώτηση συνέντευξης.

              Η διαφορά από το GROUP BY:
                  GROUP BY -> 100 γραμμές γίνονται 5 (χάνεις λεπτομέρεια)
                  WINDOW   -> 100 γραμμές μένουν 100, αλλά κάθε μία
                              απέκτησε έναν αριθμό υπολογισμένο από τις
                              γειτονικές της

              Η σύνταξη:
                  LAG(στήλη) OVER (PARTITION BY ομάδα ORDER BY σειρά)
                             ^^^^           ^^^^^^^^        ^^^^^
                             |              |               με τι σειρά
                             |              χώρισε σε ομάδες
                             το "παράθυρο"

              Το PARTITION BY ticker είναι ΖΩΤΙΚΟ. Χωρίς αυτό, η SQL θα
              έβαζε όλες τις μετοχές σε μια σειρά και θα σύγκρινε την
              πρώτη μέρα της Eurobank με την τελευταία της Εθνικής.
              Αποτέλεσμα: αποδόσεις +300%. Είναι το #1 λάθος αρχαρίων.
   =========================================================================== */
WITH returns_calc AS (
    SELECT
        p.ticker,
        p.trade_date,
        p.adj_close,
        -- Η τιμή της προηγούμενης συνεδρίασης, για την ΙΔΙΑ μετοχή
        LAG(p.adj_close) OVER (PARTITION BY p.ticker ORDER BY p.trade_date) AS prev_close,
        p.volume,
        -- Ο μέσος όγκος των τελευταίων 20 ημερών για την ίδια μετοχή.
        -- Το "ROWS BETWEEN 19 PRECEDING AND CURRENT ROW" ορίζει ένα
        -- κυλιόμενο παράθυρο 20 γραμμών.
        AVG(p.volume) OVER (
            PARTITION BY p.ticker ORDER BY p.trade_date
            ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
        ) AS avg_volume_20d
    FROM prices AS p
    JOIN securities AS s ON s.ticker = p.ticker
    WHERE s.is_index = 0
),
market_day AS (
    -- Η απόδοση του δείκτη ανά ημέρα, για να δούμε αν η κίνηση της
    -- μετοχής ήταν μέρος γενικού ράλι ή μεμονωμένο γεγονός.
    SELECT
        trade_date,
        ROUND(100.0 * (adj_close / LAG(adj_close) OVER (ORDER BY trade_date) - 1), 2)
            AS index_return_pct
    FROM prices
    WHERE ticker = 'GD.AT'
)
SELECT
    r.trade_date                                        AS imerominia,
    c.day_name                                          AS imera,
    r.ticker,
    s.name_gr                                           AS onoma,
    ROUND(r.prev_close, 2)                              AS timi_prin,
    ROUND(r.adj_close, 2)                               AS timi_meta,
    ROUND(100.0 * (r.adj_close / r.prev_close - 1), 2)  AS metavoli_pct,
    m.index_return_pct                                  AS deiktis_pct,
    -- Πόσες φορές πάνω από τον συνηθισμένο όγκο. Μεγάλη κίνηση με
    -- κανονικό όγκο είναι ύποπτη· με 5x όγκο είναι πραγματικό γεγονός.
    ROUND(r.volume / r.avg_volume_20d, 1)               AS ogkos_x_sinithous,
    CASE
        WHEN ABS(m.index_return_pct) > 2 THEN 'κίνηση όλης της αγοράς'
        WHEN r.volume / r.avg_volume_20d > 3 THEN 'ειδική είδηση, μεγάλος όγκος'
        ELSE 'μεμονωμένη κίνηση'
    END                                                 AS ermineia
FROM returns_calc AS r
JOIN securities AS s ON s.ticker     = r.ticker
JOIN calendar   AS c ON c.trade_date = r.trade_date
LEFT JOIN market_day AS m ON m.trade_date = r.trade_date
WHERE r.prev_close IS NOT NULL
ORDER BY ABS(r.adj_close / r.prev_close - 1) DESC
LIMIT 15;


/* ===========================================================================
   @query 8 | ΔΥΣΚΟΛΟ | Κυλιόμενοι μέσοι όροι και σήματα διασταύρωσης
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Σε ποιες μετοχές ο μέσος όρος 20 ημερών πέρασε πάνω από τον
              μέσο όρο 50 ημερών πρόσφατα; (ανοδικό σήμα)

   ΜΑΘΑΙΝΕΙΣ: Κυλιόμενα παράθυρα (rolling windows) -- ο πυρήνας κάθε
              χρονοσειριακής ανάλυσης, από τιμές μετοχών μέχρι πωλήσεις
              καταστημάτων.

                  ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                  = αυτή η γραμμή και οι 19 προηγούμενες = 20 συνολικά

              Ο συνδυασμός δύο window functions στην ίδια γραμμή -- ένα
              κυλιόμενο AVG και ένα LAG πάνω στο αποτέλεσμά του -- είναι
              αυτό που κάνει το "πότε συνέβη η διασταύρωση" εφικτό σε ένα
              ερώτημα. Στο Excel θα ήθελε τρεις βοηθητικές στήλες.

              ΤΟ ΚΑΜΠΑΝΑΚΙ: αυτό είναι περιγραφικό, όχι συμβουλή. Τα
              σήματα διασταύρωσης δουλεύουν πολύ χειρότερα μετά τις
              προμήθειες απ' ό,τι φαίνονται σε backtest.
   =========================================================================== */
WITH moving_averages AS (
    SELECT
        p.ticker,
        p.trade_date,
        p.adj_close,
        AVG(p.adj_close) OVER (
            PARTITION BY p.ticker ORDER BY p.trade_date
            ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
        ) AS ma20,
        AVG(p.adj_close) OVER (
            PARTITION BY p.ticker ORDER BY p.trade_date
            ROWS BETWEEN 49 PRECEDING AND CURRENT ROW
        ) AS ma50,
        -- Πόσες γραμμές υπάρχουν πριν από αυτή. Χρειάζεται για να μην
        -- εμπιστευτούμε έναν "μέσο όρο 50 ημερών" που υπολογίστηκε από
        -- 7 ημέρες -- στην αρχή της σειράς το παράθυρο δεν είναι γεμάτο.
        ROW_NUMBER() OVER (PARTITION BY p.ticker ORDER BY p.trade_date) AS day_num
    FROM prices AS p
    JOIN securities AS s ON s.ticker = p.ticker
    WHERE s.is_index = 0
),
with_signal AS (
    SELECT
        *,
        -- Η θέση του ma20 σε σχέση με το ma50, χθες και σήμερα
        CASE WHEN ma20 > ma50 THEN 1 ELSE 0 END AS above_today,
        LAG(CASE WHEN ma20 > ma50 THEN 1 ELSE 0 END)
            OVER (PARTITION BY ticker ORDER BY trade_date) AS above_yesterday
    FROM moving_averages
    WHERE day_num >= 50          -- μόνο όπου το παράθυρο 50 ημερών είναι γεμάτο
)
SELECT
    w.trade_date                            AS imerominia_simatos,
    w.ticker,
    s.name_gr                               AS onoma,
    s.sector                                AS klados,
    ROUND(w.adj_close, 2)                   AS timi,
    ROUND(w.ma20, 2)                        AS ma20,
    ROUND(w.ma50, 2)                        AS ma50,
    ROUND(100.0 * (w.ma20 / w.ma50 - 1), 2) AS diafora_pct,
    CASE WHEN w.above_today = 1 THEN 'ΑΝΟΔΙΚΟ (golden cross)'
         ELSE 'ΚΑΘΟΔΙΚΟ (death cross)' END  AS sima
FROM with_signal AS w
JOIN securities AS s ON s.ticker = w.ticker
-- Διασταύρωση = η κατάσταση σήμερα διαφέρει από χθες
WHERE w.above_today <> w.above_yesterday
  AND w.above_yesterday IS NOT NULL
ORDER BY w.trade_date DESC
LIMIT 20;


/* ===========================================================================
   @query 9 | ΔΥΣΚΟΛΟ | Running maximum και drawdown
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Πόσο έχασε κάθε μετοχή από το υψηλό της; (drawdown)

   ΜΑΘΑΙΝΕΙΣ: Το "running maximum" -- το υψηλότερο σημείο μέχρι τώρα:

                  MAX(adj_close) OVER (
                      PARTITION BY ticker ORDER BY trade_date
                      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                  )

              Το UNBOUNDED PRECEDING σημαίνει "από την αρχή της σειράς".
              Κρίσιμο: το παράθυρο σταματά στην CURRENT ROW, δηλαδή δεν
              κοιτάζει το μέλλον. Αν έγραφες απλά MAX(adj_close) χωρίς
              παράθυρο, θα έπαιρνες το υψηλό ΟΛΗΣ της περιόδου και κάθε
              γραμμή θα "ήξερε" τι θα γίνει αύριο. Αυτό λέγεται look-ahead
              bias και είναι ο πιο ύπουλος τρόπος να φτιάξεις ανάλυση που
              δείχνει υπέροχη και είναι άχρηστη.

              ΓΙΑΤΙ ΕΝΔΙΑΦΕΡΕΙ: το maximum drawdown είναι ο αριθμός που
              κρίνει αν μια επένδυση είναι ανεκτή στην πράξη. Μια μετοχή
              με 15% ετήσια απόδοση που έχασε 60% στη διαδρομή είναι
              μαθηματικά καλή και ψυχολογικά αβάσταχτη -- οι επενδυτές
              φεύγουν στο χειρότερο σημείο.
   =========================================================================== */
WITH drawdowns AS (
    SELECT
        p.ticker,
        p.trade_date,
        p.adj_close,
        -- Το υψηλότερο κλείσιμο από την αρχή μέχρι σήμερα
        MAX(p.adj_close) OVER (
            PARTITION BY p.ticker ORDER BY p.trade_date
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS peak_so_far
    FROM prices AS p
    JOIN securities AS s ON s.ticker = p.ticker
    WHERE s.is_index = 0
),
dd_pct AS (
    SELECT
        ticker,
        trade_date,
        adj_close,
        peak_so_far,
        100.0 * (adj_close / peak_so_far - 1) AS drawdown_pct
    FROM drawdowns
)
SELECT
    d.ticker,
    s.name_gr                                       AS onoma,
    s.sector                                        AS klados,
    -- Το χειρότερο drawdown της περιόδου
    ROUND(MIN(d.drawdown_pct), 1)                   AS megisto_drawdown_pct,
    -- Πότε συνέβη. Το MIN(CASE...) είναι ο τρόπος να πάρεις "την τιμή
    -- μιας άλλης στήλης στη γραμμή όπου το μέτρο είναι ακραίο".
    MIN(CASE WHEN d.drawdown_pct = (SELECT MIN(drawdown_pct) FROM dd_pct x WHERE x.ticker = d.ticker)
             THEN d.trade_date END)                 AS imerominia_pythmena,
    -- Η σημερινή κατάσταση
    ROUND(MAX(CASE WHEN d.trade_date = (SELECT MAX(trade_date) FROM prices)
                   THEN d.drawdown_pct END), 1)     AS simerino_drawdown_pct,
    ROUND(MAX(d.peak_so_far), 2)                    AS ypsilo_periodou,
    -- Πόσες μέρες η μετοχή ήταν πάνω από 20% κάτω από το υψηλό της
    SUM(CASE WHEN d.drawdown_pct < -20 THEN 1 ELSE 0 END) AS imeres_kato_20pct
FROM dd_pct AS d
JOIN securities AS s ON s.ticker = d.ticker
GROUP BY d.ticker, s.name_gr, s.sector
ORDER BY megisto_drawdown_pct ASC;        -- το χειρότερο πρώτο


/* ===========================================================================
   @query 10 | ΕΠΙΠΕΔΟ MID | CTE, τυπική απόκλιση, ετησιοποίηση
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Ποια μετοχή δίνει την καλύτερη απόδοση για το ρίσκο που
              παίρνεις;

   ΜΑΘΑΙΝΕΙΣ: Δύο πράγματα.

              (α) CTE (Common Table Expression) -- το WITH ... AS (...).
                  Είναι ένα προσωρινό αποτέλεσμα με όνομα. Αντί για ένα
                  τερατώδες ερώτημα με υποερωτήματα μέσα σε υποερωτήματα,
                  χτίζεις σε βήματα που διαβάζονται από πάνω προς κάτω.
                  Σε κάθε code review, CTE αντί για ένθετα subqueries
                  είναι η διαφορά μεταξύ "κατανοητό" και "μη συντηρήσιμο".

              (β) Η SQLite δεν έχει έτοιμη συνάρτηση STDEV, άρα την
                  υπολογίζουμε από τον ορισμό:

                      διασπορά = μέσος(x²) - (μέσος(x))²
                      τυπική απόκλιση = τετραγωνική ρίζα της διασποράς

                  Αυτό λέγεται μεταβλητότητα (volatility) και είναι το
                  βασικό μέτρο ρίσκου στη χρηματοοικονομική.

              Η ΕΤΗΣΙΟΠΟΙΗΣΗ (* sqrt(252)): οι ημερήσιες αποδόσεις έχουν
              μικρή διασπορά, οι ετήσιες μεγάλη. Για να τις συγκρίνεις με
              ετήσια νούμερα πολλαπλασιάζεις με την ρίζα του αριθμού
              ημερών συναλλαγών του έτους (252). Ρίζα, όχι 252, επειδή η
              διασπορά αθροίζεται στον χρόνο αλλά η τυπική απόκλιση είναι
              η ρίζα της.
   =========================================================================== */
WITH daily AS (
    -- Βήμα 1: οι ημερήσιες αποδόσεις, καθαρές
    SELECT
        r.ticker,
        r.daily_return_pct / 100.0 AS ret        -- σε δεκαδικό, όχι ποσοστό
    FROM v_daily_returns AS r
    JOIN securities AS s ON s.ticker = r.ticker
    WHERE r.daily_return_pct IS NOT NULL
      AND s.is_index = 0
),
stats AS (
    -- Βήμα 2: τα στατιστικά ανά μετοχή
    SELECT
        ticker,
        COUNT(*)                                        AS n,
        AVG(ret)                                        AS mean_ret,
        -- διασπορά = E[x²] - (E[x])²
        AVG(ret * ret) - AVG(ret) * AVG(ret)            AS variance,
        -- Μόνο οι αρνητικές αποδόσεις: μέτρο "κακού" ρίσκου. Η άνοδος
        -- δεν είναι ρίσκο, και η τυπική απόκλιση την τιμωρεί εξίσου.
        AVG(CASE WHEN ret < 0 THEN ret * ret ELSE 0 END) AS downside_var
    FROM daily
    GROUP BY ticker
),
annualised AS (
    -- Βήμα 3: ετησιοποίηση και δείκτες
    SELECT
        ticker,
        n,
        mean_ret * 252                      AS annual_return,
        SQRT(variance) * SQRT(252)          AS annual_vol,
        SQRT(downside_var) * SQRT(252)      AS downside_vol
    FROM stats
)
SELECT
    a.ticker,
    s.name_gr                                       AS onoma,
    s.sector                                        AS klados,
    a.n                                             AS imeres,
    ROUND(100 * a.annual_return, 1)                 AS etisia_apodosi_pct,
    ROUND(100 * a.annual_vol, 1)                    AS etisia_metavlitotita_pct,
    -- Sharpe ratio: (απόδοση - επιτόκιο χωρίς ρίσκο) / μεταβλητότητα.
    -- Πόση απόδοση παίρνεις για κάθε μονάδα ρίσκου. Πάνω από 1 είναι
    -- καλό, πάνω από 2 είναι σπάνιο.
    ROUND((a.annual_return - 0.0325) / a.annual_vol, 2)      AS sharpe,
    -- Sortino: το ίδιο, αλλά μετρά μόνο την καθοδική μεταβλητότητα.
    -- Πιο δίκαιο για μετοχές με ασύμμετρες αποδόσεις.
    ROUND((a.annual_return - 0.0325) / a.downside_vol, 2)    AS sortino,
    CASE
        WHEN (a.annual_return - 0.0325) / a.annual_vol > 1.0 THEN 'εξαιρετικό'
        WHEN (a.annual_return - 0.0325) / a.annual_vol > 0.5 THEN 'καλό'
        WHEN (a.annual_return - 0.0325) / a.annual_vol > 0   THEN 'μέτριο'
        ELSE 'κάτω από το επιτόκιο χωρίς ρίσκο'
    END                                             AS aksiologisi
FROM annualised AS a
JOIN securities AS s ON s.ticker = a.ticker
ORDER BY sharpe DESC;


/* ===========================================================================
   @query 11 | ΕΠΙΠΕΔΟ MID | RANK, DENSE_RANK, NTILE
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Κατάταξε τις μετοχές ανά απόδοση 12 μηνών, και χώρισέ τις σε
              τεταρτημόρια.

   ΜΑΘΑΙΝΕΙΣ: Τις συναρτήσεις κατάταξης, που είναι σταθερή ερώτηση
              συνέντευξης. Η διαφορά τους με ισοπαλίες στις θέσεις 2-3:

                  ROW_NUMBER() -> 1, 2, 3, 4   (αυθαίρετα σπάει ισοπαλίες)
                  RANK()       -> 1, 2, 2, 4   (αφήνει κενό μετά)
                  DENSE_RANK() -> 1, 2, 2, 3   (δεν αφήνει κενό)
                  NTILE(4)     -> χωρίζει σε 4 ομάδες ίσου πλήθους

              Το NTILE είναι αυτό που χρησιμοποιεί κάθε στρατηγική
              momentum: αγόρασε το κορυφαίο τεταρτημόριο, πούλα το
              κατώτατο.

              Προσέξτε και το PARTITION BY sector: η ίδια κατάταξη
              υπολογίζεται δύο φορές -- μία για όλη την αγορά και μία
              μέσα σε κάθε κλάδο. Μια μετοχή μπορεί να είναι 15η
              συνολικά και 1η στον κλάδο της.
   =========================================================================== */
WITH period AS (
    -- Η περίοδος: οι τελευταίοι ~12 μήνες (252 ημέρες συναλλαγών)
    SELECT MIN(trade_date) AS start_date, MAX(trade_date) AS end_date
    FROM (SELECT trade_date FROM calendar ORDER BY trade_date DESC LIMIT 252)
),
perf AS (
    SELECT
        p.ticker,
        -- Η τιμή στην αρχή και στο τέλος της περιόδου.
        -- MIN(CASE...) / MAX(CASE...) είναι το "pivot" της SQL: γυρνά
        -- γραμμές σε στήλες.
        MAX(CASE WHEN p.trade_date = (SELECT end_date   FROM period) THEN p.adj_close END) AS price_end,
        MAX(CASE WHEN p.trade_date = (SELECT start_date FROM period) THEN p.adj_close END) AS price_start,
        AVG(p.volume * p.close) AS avg_turnover
    FROM prices AS p
    JOIN securities AS s ON s.ticker = p.ticker
    WHERE s.is_index = 0
      AND p.trade_date >= (SELECT start_date FROM period)
    GROUP BY p.ticker
),
scored AS (
    SELECT
        ticker,
        100.0 * (price_end / price_start - 1) AS return_12m,
        avg_turnover
    FROM perf
    WHERE price_start IS NOT NULL AND price_end IS NOT NULL
)
SELECT
    RANK()       OVER (ORDER BY sc.return_12m DESC)                     AS thesi,
    sc.ticker,
    s.name_gr                                                           AS onoma,
    s.sector                                                            AS klados,
    ROUND(sc.return_12m, 1)                                             AS apodosi_12m_pct,
    -- Κατάταξη μέσα στον κλάδο
    RANK()       OVER (PARTITION BY s.sector ORDER BY sc.return_12m DESC) AS thesi_ston_klado,
    -- Τεταρτημόριο: 1 = κορυφαίο 25%, 4 = κατώτατο 25%
    NTILE(4)     OVER (ORDER BY sc.return_12m DESC)                     AS tetartimorio,
    -- Κατάταξη ρευστότητας: μια μετοχή με εξαιρετική απόδοση και μηδενικό
    -- τζίρο δεν είναι επενδύσιμη -- δεν μπορείς να μπεις ή να βγεις.
    RANK()       OVER (ORDER BY sc.avg_turnover DESC)                   AS thesi_revstotitas,
    ROUND(sc.avg_turnover / 1e6, 2)                                     AS mesos_tziros_ekat,
    CASE NTILE(4) OVER (ORDER BY sc.return_12m DESC)
        WHEN 1 THEN 'κορυφαίο 25% -- αγορά σε στρατηγική momentum'
        WHEN 2 THEN 'πάνω από τη μεσαία'
        WHEN 3 THEN 'κάτω από τη μεσαία'
        ELSE        'κατώτατο 25% -- πώληση σε στρατηγική momentum'
    END                                                                 AS zoni
FROM scored AS sc
JOIN securities AS s ON s.ticker = sc.ticker
ORDER BY sc.return_12m DESC;


/* ===========================================================================
   @query 12 | ΕΠΙΠΕΔΟ MID+ | Beta, συσχέτιση, σύγκριση με τον δείκτη
   ---------------------------------------------------------------------------
   ΕΡΩΤΗΣΗ:   Πόσο ακολουθεί κάθε μετοχή την αγορά, και ποια κερδίζει τον
              δείκτη με λιγότερο ρίσκο;

   ΜΑΘΑΙΝΕΙΣ: Το πιο σύνθετο ερώτημα του project. Συνδυάζει:
                  - self join των αποδόσεων με τις αποδόσεις του δείκτη
                  - συνδιασπορά και συσχέτιση υπολογισμένες στη SQL
                  - πολλαπλά CTE σε αλυσίδα

              ΤΑ ΜΑΘΗΜΑΤΙΚΑ, απλά:

                  beta = συνδιασπορά(μετοχή, δείκτης) / διασπορά(δείκτης)

              όπου  συνδιασπορά(x,y) = μέσος(x·y) - μέσος(x)·μέσος(y)

              Το beta λέει πόσο κινείται η μετοχή όταν η αγορά κινείται 1%:
                  beta = 1.0  -> κινείται μαζί με την αγορά
                  beta = 1.8  -> υπερβάλλει (τυπικό τραπεζών)
                  beta = 0.4  -> αμυντική (τυπικό ΕΥΔΑΠ, ΟΤΕ)
                  beta < 0    -> κινείται αντίθετα (σπάνιο)

              Το R² λέει πόσο αξιόπιστο είναι αυτό το beta. Αν είναι 0.15,
              η αγορά εξηγεί μόνο το 15% της κίνησης και το beta δεν λέει
              σχεδόν τίποτα.

              Το alpha είναι η απόδοση που ΔΕΝ εξηγείται από την αγορά --
              δηλαδή η πραγματική αξία της επιλογής αυτής της μετοχής.
   =========================================================================== */
WITH stock_returns AS (
    SELECT r.ticker, r.trade_date, r.daily_return_pct / 100.0 AS ret
    FROM v_daily_returns AS r
    JOIN securities AS s ON s.ticker = r.ticker
    WHERE r.daily_return_pct IS NOT NULL AND s.is_index = 0
),
index_returns AS (
    SELECT trade_date, daily_return_pct / 100.0 AS mkt_ret
    FROM v_daily_returns
    WHERE ticker = 'GD.AT' AND daily_return_pct IS NOT NULL
),
paired AS (
    -- Ζευγάρωμα: η απόδοση της μετοχής και της αγοράς την ίδια μέρα
    SELECT sr.ticker, sr.ret, ir.mkt_ret
    FROM stock_returns AS sr
    JOIN index_returns AS ir ON ir.trade_date = sr.trade_date
),
moments AS (
    -- Όλα τα στατιστικά σε ένα πέρασμα
    SELECT
        ticker,
        COUNT(*)                                              AS n,
        AVG(ret)                                              AS mean_stock,
        AVG(mkt_ret)                                          AS mean_mkt,
        AVG(ret * mkt_ret) - AVG(ret) * AVG(mkt_ret)          AS covariance,
        AVG(mkt_ret * mkt_ret) - AVG(mkt_ret) * AVG(mkt_ret)  AS var_mkt,
        AVG(ret * ret) - AVG(ret) * AVG(ret)                  AS var_stock
    FROM paired
    GROUP BY ticker
),
metrics AS (
    SELECT
        ticker,
        n,
        covariance / var_mkt                                   AS beta,
        -- Συσχέτιση = συνδιασπορά / (σ_x · σ_y).  R² = συσχέτιση²
        covariance / (SQRT(var_stock) * SQRT(var_mkt))          AS correlation,
        mean_stock * 252                                       AS annual_return,
        mean_mkt   * 252                                       AS annual_mkt_return,
        SQRT(var_stock) * SQRT(252)                            AS annual_vol
    FROM moments
)
SELECT
    m.ticker,
    s.name_gr                                       AS onoma,
    s.sector                                        AS klados,
    m.n                                             AS imeres,
    ROUND(m.beta, 2)                                AS beta,
    ROUND(m.correlation * m.correlation, 2)         AS r2,
    ROUND(100 * m.annual_return, 1)                 AS apodosi_metoxis_pct,
    ROUND(100 * m.annual_mkt_return, 1)             AS apodosi_deikti_pct,
    -- Alpha κατά CAPM: η απόδοση πέρα από αυτή που δικαιολογεί το beta
    ROUND(100 * (m.annual_return - 0.0325 - m.beta * (m.annual_mkt_return - 0.0325)), 1)
                                                    AS alpha_pct,
    ROUND(100 * m.annual_vol, 1)                    AS metavlitotita_pct,
    CASE
        WHEN m.beta > 1.3  THEN 'επιθετική -- μεγεθύνει την αγορά'
        WHEN m.beta > 0.8  THEN 'ακολουθεί την αγορά'
        WHEN m.beta > 0.3  THEN 'αμυντική'
        ELSE                    'αποσυνδεδεμένη από την αγορά'
    END                                             AS xaraktiras,
    CASE WHEN m.correlation * m.correlation < 0.25
         THEN 'ΠΡΟΣΟΧΗ: χαμηλό R2, το beta δεν είναι αξιόπιστο'
         ELSE '' END                                AS simeiosi
FROM metrics AS m
JOIN securities AS s ON s.ticker = m.ticker
ORDER BY alpha_pct DESC;
