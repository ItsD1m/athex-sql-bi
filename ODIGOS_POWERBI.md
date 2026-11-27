# Οδηγός Power BI — βήμα προς βήμα

Χρόνος: ~45 λεπτά την πρώτη φορά.

Προϋπόθεση: έχεις τρέξει `01_build_database.py` και `03_export_for_powerbi.py`,
και υπάρχουν 4 αρχεία CSV στον φάκελο `exports/`.

---

## ΜΕΡΟΣ Α — Φόρτωση δεδομένων (10 λεπτά)

### Α1. Άνοιξε το Power BI Desktop

Αν σου ζητήσει σύνδεση, πάτα **Skip** / **Παράλειψη** — δεν χρειάζεται λογαριασμός
για τοπική δουλειά.

### Α2. Φόρτωσε τα 4 αρχεία

**Home → Get data → Text/CSV**

Διάλεξε το πρώτο αρχείο: `exports/dim_securities.csv`

Θα ανοίξει ένα παράθυρο προεπισκόπησης. **Μην πατήσεις Load.** Πάτα **Transform Data**
(Μετασχηματισμός δεδομένων) — ανοίγει το Power Query Editor, όπου διορθώνουμε
τους τύπους.

> **Γιατί όχι Load:** το Power BI μαντεύει τους τύπους των στηλών και συχνά
> μαντεύει λάθος — ειδικά τις ημερομηνίες, που τις διαβάζει ως κείμενο. Μια
> ημερομηνία-κείμενο δεν μπορεί να ταξινομηθεί σωστά ούτε να χρησιμοποιηθεί σε
> χρονική ανάλυση. Είναι το #1 λάθος αρχαρίων στο Power BI.

### Α3. Μέσα στο Power Query, πρόσθεσε και τα άλλα τρία

**Home → New Source → Text/CSV** και επανάλαβε για:
- `dim_calendar.csv`
- `fact_prices.csv`
- `fact_risk_metrics.csv`

### Α4. Διόρθωσε τους τύπους

Για κάθε πίνακα, κλικ πάνω του στη λίστα αριστερά και έλεγξε το εικονίδιο στην
κορυφή κάθε στήλης:

| Εικονίδιο | Τύπος | Πού πρέπει να είναι |
|---|---|---|
| `123` | Whole number | `volume`, `year`, `month`, `quarter`, `observations`, `is_index`, `is_month_end`, `day_of_week` |
| `1.2` | Decimal number | όλες οι τιμές, αποδόσεις, δείκτες (`close_price`, `daily_return_pct`, `beta`, `sharpe_ratio`, ...) |
| `ημερολόγιο` | **Date** | **`trade_date`** — και στα `dim_calendar` και στο `fact_prices` |
| `ABC` | Text | `ticker`, `security_name`, `sector`, `month_name`, `day_name`, `year_month` |

**Για να αλλάξεις τύπο:** δεξί κλικ στην κεφαλίδα στήλης → **Change Type** →
διάλεξε τον σωστό.

Στο `trade_date` διάλεξε **Date** (όχι Date/Time — δεν έχουμε ώρες).

### Α5. Πάτα Close & Apply

**Home → Close & Apply** (πάνω αριστερά). Θα φορτώσει τα δεδομένα. Οι 23.382
γραμμές παίρνουν λίγα δευτερόλεπτα.

---

## ΜΕΡΟΣ Β — Το μοντέλο (10 λεπτά)

Αυτό είναι το σημαντικότερο μέρος και αυτό που ρωτούν σε συνέντευξη.

### Β1. Πήγαινε στο Model view

Αριστερή στήλη εικονιδίων → το τρίτο, **Model** (μοιάζει με διάγραμμα).

Θα δεις 4 κουτιά, τους πίνακές σου. Το Power BI μπορεί να έχει φτιάξει μόνο του
κάποιες σχέσεις — **σβήσε τις όλες** (κλικ στη γραμμή → Delete) και φτιάξε τις
σωστές με το χέρι, ώστε να ξέρεις τι έχεις.

### Β2. Φτιάξε τις τρεις σχέσεις

Σύρε με το ποντίκι από τη μια στήλη στην άλλη:

```
   dim_calendar                    dim_securities
   [trade_date]                    [ticker]
        │                               │
        │ 1                           1 │
        │                               │
        │ *                           * │
        └──────► fact_prices ◄──────────┘
                 [trade_date]
                 [ticker]
                      
                           dim_securities
                           [ticker]
                                │ 1
                                │
                                │ *
                     fact_risk_metrics[ticker]
```

Δηλαδή τρεις σχέσεις:

1. `dim_calendar[trade_date]` → `fact_prices[trade_date]`
2. `dim_securities[ticker]` → `fact_prices[ticker]`
3. `dim_securities[ticker]` → `fact_risk_metrics[ticker]`

Κάνε διπλό κλικ σε κάθε γραμμή και βεβαιώσου ότι λέει:
- **Cardinality: One to many (1:*)**
- **Cross filter direction: Single**

> **Τι σημαίνει:** "ένας προς πολλά" — μία μετοχή στον πίνακα περιγραφών
> αντιστοιχεί σε πολλές γραμμές τιμών. Το φίλτρο ταξιδεύει από το "ένα" προς
> τα "πολλά": όταν διαλέγεις κλάδο «Banks», το φίλτρο κατεβαίνει στις τιμές.
>
> **Γιατί Single και όχι Both:** η αμφίδρομη φιλτραρίσματος δημιουργεί
> κυκλικές εξαρτήσεις και απρόβλεπτα αποτελέσματα. Ο κανόνας σε κάθε σοβαρό
> μοντέλο: Single, εκτός αν υπάρχει συγκεκριμένος λόγος.
>
> Αυτό το σχήμα λέγεται **star schema** — ένας πίνακας γεγονότων στο κέντρο,
> πίνακες περιγραφών γύρω. Αν σε ρωτήσουν σε συνέντευξη «τι μοντέλο έφτιαξες»,
> αυτή είναι η απάντηση.

### Β3. Δήλωσε το ημερολόγιο ως πίνακα ημερομηνιών

Κλικ στον πίνακα `dim_calendar` → δεξί κλικ → **Mark as date table** →
διάλεξε τη στήλη `trade_date` → OK.

> **Γιατί:** χωρίς αυτό, οι συναρτήσεις χρονικής ανάλυσης του DAX
> (`TOTALYTD`, `SAMEPERIODLASTYEAR`, κ.λπ.) δεν δουλεύουν σωστά.

### Β4. Σειρά ταξινόμησης για τους μήνες

Πρόβλημα: αν βάλεις τη στήλη `month_name` σε γράφημα, το Power BI θα την
ταξινομήσει αλφαβητικά — Απρίλιος, Αύγουστος, Δεκέμβριος...

Λύση: πήγαινε στο **Data view** (δεύτερο εικονίδιο), διάλεξε τη στήλη
`dim_calendar[month_name]`, μετά **Column tools → Sort by column → `month`**.

Τώρα ταξινομείται Ιανουάριος → Δεκέμβριος.

---

## ΜΕΡΟΣ Γ — Τα measures (10 λεπτά)

Άνοιξε το αρχείο `dax_measures.txt`. Έχει 18 measures, το καθένα με εξήγηση.

**Για κάθε measure:**

1. Στο **Report view**, δεξί κλικ στον πίνακα `fact_prices` στη λίστα δεξιά
2. **New measure**
3. Σβήσε ό,τι γράφει και κάνε paste τον κώδικα από το `dax_measures.txt`
4. Πάτα το ✓ (ή Enter)

> **Τι είναι measure:** ένας υπολογισμός που εκτελείται **τη στιγμή που
> κοιτάζεις το γράφημα**, πάνω σε ό,τι έχεις φιλτράρει. Αν διαλέξεις «Banks»
> και «2026», το ίδιο measure δίνει άλλο νούμερο.
>
> Αυτή είναι η διαφορά από μια υπολογισμένη στήλη, που υπολογίζεται μία φορά
> και αποθηκεύεται. **Κανόνας: αν ο αριθμός πρέπει να αντιδρά στα φίλτρα,
> είναι measure.**

Ξεκίνα με τα πρώτα 6 — φτάνουν για την πρώτη σελίδα. Τα υπόλοιπα πρόσθεσέ τα
όταν τα χρειαστείς.

---

## ΜΕΡΟΣ Δ — Σελίδα 1: Επισκόπηση Αγοράς (15 λεπτά)

Στο **Report view**. Κάτω αριστερά, μετονόμασε τη σελίδα σε «Επισκόπηση Αγοράς»
(διπλό κλικ στο tab).

### Δ1. Τέσσερα KPI cards στην κορυφή

Για κάθε ένα: **Visualizations → Card** (το εικονίδιο με το «123»), μετά σύρε
το measure στο πεδίο.

| Card | Measure |
|---|---|
| Γενικός Δείκτης | `Index Level` |
| Απόδοση Περιόδου | `Index Return %` |
| Μετοχές | `Securities Count` |
| Μέσος Ημερήσιος Τζίρος | `Avg Daily Turnover` |

Βάλ' τα στη σειρά στην κορυφή, πλάτος ~1/4 της οθόνης το καθένα.

**Μορφοποίηση:** επιλέγεις το card → πινέλο (Format) → **Callout value** →
κάνε το μέγεθος 28-32pt. Στα ποσοστά βάλε **Display units: None** και
**Decimal places: 1**.

### Δ2. Γράφημα: πορεία του δείκτη

**Visualizations → Line chart**

- **X-axis:** `dim_calendar[trade_date]`
- **Y-axis:** `Index Level`

Αν ο άξονας X δείχνει ιεραρχία (Year/Quarter/Month), κλικ στο βελάκι πάνω δεξιά
στο γράφημα και διάλεξε **Expand to next level** ή άλλαξε το X-axis type σε
**Continuous** (Format → X axis → Type → Continuous).

### Δ3. Γράφημα: απόδοση ανά κλάδο

**Visualizations → Clustered bar chart**

- **Y-axis:** `dim_securities[sector]`
- **X-axis:** `Avg Daily Return %`

Ταξινόμηση: κλικ στις τρεις τελείες του γραφήματος → **Sort axis** →
`Avg Daily Return %` → Descending.

**Χρώματα με νόημα:** Format → Columns → fx (δυναμικό χρώμα) → Format style:
**Rules** → αν η τιμή είναι < 0 τότε κόκκινο, αλλιώς πράσινο.

### Δ4. Πίνακας: οι μετοχές

**Visualizations → Table**

Στήλες με αυτή τη σειρά:
- `dim_securities[security_name_gr]`
- `dim_securities[sector]`
- `Last Close`
- `Period Return %`
- `Up Days %`
- `Current Drawdown %`

Ταξινόμηση: κλικ στην κεφαλίδα `Period Return %` για φθίνουσα.

**Conditional formatting** (αυτό κάνει τη διαφορά οπτικά):
Κλικ στο βελάκι δίπλα στο `Period Return %` στο πεδίο Columns →
**Conditional formatting → Background color** → Format by: **Color scale**,
Minimum: κόκκινο, Maximum: πράσινο.

Επανάλαβε για το `Current Drawdown %` με αντίστροφη κλίμακα.

### Δ5. Φίλτρα (slicers)

**Visualizations → Slicer**, τρία από αυτά:

1. Πεδίο `dim_calendar[trade_date]` → στο Format άλλαξέ το σε **Between**
   (χρονική περίοδος με συρόμενες άκρες)
2. Πεδίο `dim_securities[sector]` → Format → **Dropdown**, και ενεργοποίησε
   **Multi-select**
3. Πεδίο `dim_securities[security_name_gr]` → Dropdown

Βάλ' τα σε μια στήλη αριστερά ή σε μια σειρά κάτω από τα cards.

> **Σημαντικό:** βεβαιώσου ότι στο slicer των μετοχών χρησιμοποιείς στήλη από
> το `dim_securities` και **όχι** από το `fact_prices`. Το φίλτρο πρέπει να
> μπαίνει στη διάσταση ώστε να ταξιδέψει σωστά σε όλα τα visuals.

---

## ΜΕΡΟΣ Ε — Σελίδα 2: Ρίσκο & Απόδοση (10 λεπτά)

Νέα σελίδα: **+** κάτω αριστερά. Ονόμασέ τη «Ρίσκο & Απόδοση».

### Ε1. Το κεντρικό γράφημα: scatter ρίσκου/απόδοσης

**Visualizations → Scatter chart**

- **X-axis:** `fact_risk_metrics[annual_volatility_pct]` → **άλλαξε το σε Average**
  (κλικ στο βελάκι → Average) — αλλιώς αθροίζει
- **Y-axis:** `fact_risk_metrics[annual_return_pct]` → Average
- **Values:** `dim_securities[security_name_gr]` ← αυτό δημιουργεί μία τελεία
  ανά μετοχή
- **Legend:** `dim_securities[sector]`
- **Size:** `fact_risk_metrics[sharpe_ratio]` → Average

Αυτό είναι το πιο «επαγγελματικό» γράφημα του project. Κάθε τελεία μια μετοχή:
δεξιά = πιο επικίνδυνη, ψηλά = πιο κερδοφόρα. Οι ιδανικές είναι πάνω αριστερά.

**Πρόσθεσε γραμμές αναφοράς:** επιλέγεις το γράφημα → **Analytics** (δίπλα στο
πινέλο) → **Median line** → Add, για X και για Y. Χωρίζει το γράφημα σε 4
τεταρτημόρια και δείχνει αμέσως ποιες μετοχές είναι πάνω από τον μέσο όρο.

### Ε2. Maximum drawdown ανά μετοχή

**Visualizations → Clustered bar chart**

- **Y-axis:** `dim_securities[security_name_gr]`
- **X-axis:** `fact_risk_metrics[max_drawdown_pct]` → Average

Όλες οι τιμές είναι αρνητικές, οπότε οι μπάρες πάνε αριστερά. Ταξινόμησε
αύξουσα για να φαίνεται πρώτη η χειρότερη.

### Ε3. Πίνακας δεικτών

**Visualizations → Table**

- `dim_securities[security_name_gr]`
- `fact_risk_metrics[beta]` (Average)
- `fact_risk_metrics[r_squared]` (Average)
- `fact_risk_metrics[sharpe_ratio]` (Average)
- `fact_risk_metrics[sortino_ratio]` (Average)
- `fact_risk_metrics[alpha_pct]` (Average)
- `fact_risk_metrics[calmar_ratio]` (Average)

Conditional formatting με **Data bars** στο `sharpe_ratio` — δίνει αμέσως
οπτική σύγκριση μέσα στα κελιά.

### Ε4. Cards με τα βασικά

Τρία cards: `Volatility Ann %`, `Max Drawdown %`, `Sharpe (selected)`.

Αυτά αλλάζουν όταν διαλέγεις μετοχή στον πίνακα ή στο scatter — γι' αυτό είναι
measures και όχι σταθερά νούμερα.

---

## ΜΕΡΟΣ ΣΤ — Σελίδα 3: Ανάλυση Μετοχής (προαιρετικό)

Νέα σελίδα, «Ανάλυση Μετοχής».

### ΣΤ1. Slicer μιας μετοχής

**Slicer** με `dim_securities[security_name_gr]`, Format → **Dropdown** και
**Single select** ενεργό.

### ΣΤ2. Τιμή με κινητούς μέσους

**Line chart:**
- X-axis: `dim_calendar[trade_date]` (Continuous)
- Y-axis: τρεις γραμμές — `Last Close`, και τα πεδία `fact_prices[ma20]`,
  `fact_prices[ma50]` ως **Average**

Οι τρεις γραμμές μαζί δείχνουν την τάση: όταν η τιμή και ο MA20 είναι πάνω από
τον MA50, η τάση είναι ανοδική.

### ΣΤ3. Το drawdown σαν «κοιλάδες»

**Area chart:**
- X-axis: `dim_calendar[trade_date]`
- Y-axis: `fact_prices[drawdown_pct]` → **Minimum** (όχι Sum — θέλουμε το
  χειρότερο σημείο κάθε περιόδου)

Χρώμα: κόκκινο με διαφάνεια ~70%. Το γράφημα κρέμεται από το μηδέν προς τα
κάτω και δείχνει οπτικά κάθε περίοδο πτώσης.

---

## Τελικά βήματα

### Αποθήκευση

**File → Save as** → `athex_dashboard.pbix` μέσα στον φάκελο του project.

### Αν αλλάξουν τα δεδομένα

Τρέχεις ξανά:
```
python 01_build_database.py      (κατεβάζει νέες τιμές)
python 03_export_for_powerbi.py  (ξαναγράφει τα CSV)
```
Μετά στο Power BI: **Home → Refresh**. Τα visuals ενημερώνονται μόνα τους.

### Μικρές λεπτομέρειες που φαίνονται

- **Τίτλοι:** κάθε visual → Format → General → Title. Γράψε κάτι που εξηγεί,
  όχι «Sum of close_price».
- **Θέμα:** View → Themes → διάλεξε ένα διακριτικό. Αποφεύγεις τα default μπλε.
- **Στοίχιση:** επιλέγεις πολλά visuals με Ctrl → Format → Align. Η άτακτη
  στοίχιση είναι το πρώτο που προσέχει κάποιος.
- **Tooltips:** σύρε επιπλέον measures στο πεδίο Tooltips κάθε visual. Εμφανίζονται
  όταν περνάς το ποντίκι.

---

## Συνηθισμένα προβλήματα

| Σύμπτωμα | Αιτία | Λύση |
|---|---|---|
| Οι ημερομηνίες ταξινομούνται λάθος | Το `trade_date` φορτώθηκε ως Text | Power Query → Change Type → Date |
| Οι μήνες αλφαβητικά | Λείπει το Sort by column | `month_name` → Sort by `month` |
| Όλα τα visuals δείχνουν το ίδιο νούμερο | Λείπουν οι σχέσεις | Model view → φτιάξε τις 3 σχέσεις |
| Το scatter δείχνει μία τελεία | Λείπει πεδίο στο Values | Βάλε `security_name_gr` στο Values |
| Τα ελληνικά βγαίνουν σαν σύμβολα | Λάθος encoding στο CSV | Power Query → Source → File Origin → **65001: UTF-8** |
| Τα ποσοστά δείχνουν 0,00 | Λάθος τύπος στήλης | Change Type → Decimal Number |
| Το beta αθροίζεται και βγαίνει 25 | Το Power BI κάνει Sum | Κλικ στο πεδίο → **Average** |

---

## Τι να λες για αυτό σε συνέντευξη

Αν σου πουν «δείξε μου κάτι που έχεις φτιάξει», η σειρά που δουλεύει:

1. **Το πρόβλημα:** «Ήθελα να δω ποιες ελληνικές μετοχές δίνουν την καλύτερη
   απόδοση σε σχέση με το ρίσκο που έχουν.»
2. **Τα δεδομένα:** «Κατεβάζω 23.000 γραμμές ιστορικών τιμών για 25 μετοχές
   του ΧΑ, τις βάζω σε βάση με star schema — πίνακας τιμών, πίνακας μετοχών,
   πίνακας ημερολογίου.»
3. **Η SQL:** «Οι υπολογισμοί γίνονται με window functions — κυλιόμενη
   μεταβλητότητα, running maximum για το drawdown, beta με συνδιασπορά.
   Έβαλα τα βαριά στη βάση και κράτησα στο DAX ό,τι πρέπει να αντιδρά στα
   φίλτρα.»
4. **Το dashboard:** δείξε τη σελίδα ρίσκου. «Κάθε τελεία μια μετοχή. Οι
   τράπεζες είναι δεξιά — beta 1.5 με 1.7, μεγεθύνουν την αγορά. Η ΕΥΔΑΠ και
   ο ΟΤΕ αριστερά, αμυντικές.»
5. **Τι θα άλλαζες:** «Ο δείκτης R² στις αμυντικές μετοχές είναι κάτω από 0.25,
   που σημαίνει ότι το beta τους δεν είναι στατιστικά αξιόπιστο — το σημειώνω
   στο dashboard αντί να το κρύψω.»

Το βήμα 5 είναι αυτό που ξεχωρίζει. Όποιος λέει ότι το project του είναι τέλειο
δεν το έχει καταλάβει.
