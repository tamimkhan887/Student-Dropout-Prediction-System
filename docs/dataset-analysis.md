# OULAD Dataset Acquisition & Exploratory Data Analysis

**Dataset:** Open University Learning Analytics Dataset (OULAD)  
**Official Source:** <https://analyse.kmi.open.ac.uk/open_dataset> (archive retrieved from UCI ML Repository mirror)  
**Citation:** Kuzilek J., Hlosta M., Zdrahal Z. *Open University Learning Analytics dataset*, Sci. Data 4:170171, doi: 10.1038/sdata.2017.171 (2017).  
**Raw Data Location:** `data/raw/` (7 original CSV files preserved unmodified)

---

## 1. Table Inventory & Schema Verification

All 7 CSV files were inspected and verified against the official OULAD data dictionary.

| Table | Rows | Columns | Exact Duplicates | Candidate Primary Key | Key Unique? |
| --- | ---: | ---: | ---: | --- | --- |
| `courses` | 22 | 3 | 0 | `(code_module, code_presentation)` | Yes |
| `assessments` | 206 | 6 | 0 | `(id_assessment)` | Yes |
| `vle` | 6,364 | 6 | 0 | `(id_site)` | Yes |
| `studentInfo` | 32,593 | 12 | 0 | `(code_module, code_presentation, id_student)` | Yes |
| `studentRegistration` | 32,593 | 5 | 0 | `(code_module, code_presentation, id_student)` | Yes |
| `studentAssessment` | 173,912 | 5 | 0 | `(id_assessment, id_student)` | Yes |
| `studentVle` | 10,655,280 | 6 | 787,170 | `(code_module, code_presentation, id_student, id_site, date)` | **No** |

### Schema Verification Note
- Official documentation describes the third column of `courses.csv` as `length`, whereas the actual CSV header is `module_presentation_length`. All other column names match the official OULAD data dictionary.

---

## 2. Table Relationships & Referential Integrity

- **Unit of Analysis:** `(code_module, code_presentation, id_student)` in `studentInfo` (32,593 student-course enrollments).
- **Multi-Course Students:** There are **28,785** unique `id_student` values across **32,593** enrollments; **3,538** students are enrolled in more than one module-presentation.
- **Referential Integrity Checks (all 0 orphan keys):**
  - `studentInfo` → `courses` on `(code_module, code_presentation)`: **0** unmatched courses.
  - `studentInfo` ↔ `studentRegistration` on `(code_module, code_presentation, id_student)`: **0** unmatched records in either direction (exact 1:1 correspondence).
  - `studentAssessment` → `assessments` on `id_assessment`: **0** orphan assessment IDs (188 of 206 assessments have student submissions).
  - `studentAssessment` → `studentInfo` on `id_student`: **0** orphan student IDs (26,746 enrollments belong to students with at least one assessment).
  - `studentVle` → `vle` on `id_site`: **0** orphan site IDs (6,268 of 6,364 VLE sites have recorded clicks).
  - `studentVle` → `studentInfo` on `id_student`: **0** orphan student IDs (29,741 enrollments belong to students with VLE activity).

---

## 3. Final Course Outcome & `Withdrawn` Analysis

### 4-Class `final_result` Distribution (`studentInfo`, N = 32,593)

| Final Result | Count | Percentage |
| --- | ---: | ---: |
| `Pass` | 12,361 | 37.93% |
| `Withdrawn` | 10,156 | 31.16% |
| `Fail` | 7,052 | 21.64% |
| `Distinction` | 3,024 | 9.28% |

### Binary Target Mapping for Withdrawal Risk Prediction

For student-course withdrawal risk prediction, the 4-class outcome is mapped to a binary target:

- **Class `1` (Withdrawn / At-Risk):** `final_result == "Withdrawn"` → **10,156** enrollments (**31.16%**)
- **Class `0` (Non-Withdrawn):** `final_result in {"Pass", "Fail", "Distinction"}` → **22,437** enrollments (**68.84%**)

> **Rationale:** `Pass`, `Fail`, and `Distinction` represent students who remained enrolled through the end of the module presentation, whereas `Withdrawn` represents course withdrawal. Grouping `Pass`, `Fail`, and `Distinction` into `0` isolates withdrawal behavior from academic pass/fail performance.

### Withdrawal Timing (`date_unregistration`)
- Of the **10,156** `Withdrawn` enrollments:
  - **10,063** have a recorded `date_unregistration` (min: `-365` days, median: `27.0` days, max: `444` days relative to module start).
  - **2,676** withdrawals occurred **before day 0** (pre-course unregistrations).
  - **93** `Withdrawn` enrollments are missing `date_unregistration`.
- **Leakage Guard:** `date_unregistration` directly encodes the withdrawal event and **must never be used as a model feature**.

![Final Result Distribution](figures/final_result_distribution.png)

![Unregistration Timing](figures/unregistration_timing.png)

---

## 4. Behavioral & Assessment Patterns by Outcome

- **Assessments:** Students who `Pass` or achieve `Distinction` show higher mean assessment scores than `Fail` and `Withdrawn` students, and `Withdrawn` students have substantially fewer submitted assessments.
- **VLE Engagement:** `Withdrawn` enrollments exhibit markedly lower total VLE clicks (`log1p(sum_click)`) than `Pass` and `Distinction` enrollments, with many zero-click or early-drop-off trajectories.

![Assessment Scores by Outcome](figures/assessment_scores_by_outcome.png)

![VLE Clicks by Outcome](figures/vle_clicks_by_outcome.png)

---

## 5. Data Quality Issues Discovered

1. **Literal `"?"` Sentinel Values Instead of Nulls:**
   - Raw CSVs encode missing values as `"?"`, causing numeric columns to parse as strings if `na_values=["?"]` is not set:
     - `vle.week_from` & `vle.week_to`: **5,243** `"?"` each (82.39% of 6,364 rows).
     - `studentRegistration.date_unregistration`: **22,521** `"?"` (69.10% — expected for non-withdrawn students).
     - `studentInfo.imd_band`: **1,111** `"?"` (3.41% of 32,593 rows).
     - `studentAssessment.score`: **173** `"?"` (0.10% of 173,912 rows).
     - `studentRegistration.date_registration`: **45** `"?"` (0.14% of 32,593 rows).
     - `assessments.date`: **11** `"?"` (5.34% of 206 rows — mostly final exams without scheduled dates).
2. **Inconsistent Category Formatting (`imd_band`):**
   - `"10-20"` lacks the `%` suffix present on all other bands (`"0-10%"`, `"20-30%"`, ..., `"90-100%"`).
3. **Duplicate Rows & Non-Unique Keys in `studentVle`:**
   - **787,170** exact duplicate rows (~7.39% of 10,655,280 rows).
   - **3,810,465** rows share `(code_module, code_presentation, id_student, id_site, date)` with at least one other row. Preprocessing must aggregate `sum_click` carefully (and decide whether exact duplicates represent distinct logged sessions or duplicated exports).
4. **`Withdrawn` vs. `date_unregistration` Discrepancies:**
   - **93** `Withdrawn` enrollments have missing `date_unregistration`.
   - **9** non-withdrawn enrollments have a non-null `date_unregistration`.
5. **Pre-Course Withdrawals (`date_unregistration < 0`):**
   - **2,676** withdrawals occurred before course start (day 0). Early-warning models using post-start behavioral windows (e.g., first 30/60/90 days) must explicitly document how pre-course withdrawals are handled.
6. **Student-Level Grouping Across Presentations:**
   - **3,538** students appear in multiple module-presentations; random row-level splits would leak student-specific demographics across train/test sets. Group-aware splitting by `id_student` (or temporal presentation split) is recommended.

![Missing Values Summary](figures/missing_values_summary.png)
