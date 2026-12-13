# OULAD Preprocessing Pipeline Documentation

**Modules:**
- [validation.py](../backend/ml/preprocessing/validation.py)
- [pipeline.py](../backend/ml/preprocessing/pipeline.py)
- [run_preprocessing.py](../scripts/run_preprocessing.py)

---

## 1. Raw Data Loading & Schema Validation

- All 7 OULAD CSV files are loaded from `data/raw/` using `na_values=["?"]` so literal `"?"` placeholders are parsed as `NaN` without modifying raw files on disk.
- `validate_raw_tables()` verifies that every required table and column exists before any join or transformation runs.

---

## 2. Outcome Mapping & Target Leakage Prevention

- **Exact Outcome Mapping (`studentInfo.final_result` → `target`):**
  - `Withdrawn` → `1` (Positive class: course withdrawal)
  - `Pass` → `0`
  - `Fail` → `0`
  - `Distinction` → `0`
- **Leakage Prevention:**
  - `final_result` is dropped immediately after creating `target`.
  - `date_unregistration` from `studentRegistration` is **never loaded or joined** into the feature table.
  - `validate_student_course_records()` raises an error if `final_result` or `date_unregistration` is present in the processed dataset.

---

## 3. Temporal Cutoff Rules (`cutoff_day = 60`)

To simulate early-warning prediction at day `T = 60` of a module presentation:
- **VLE Activity (`studentVle`):** Only rows with `date <= cutoff_day` are aggregated into:
  - `total_clicks_cutoff`
  - `active_days_cutoff`
  - `unique_sites_cutoff`
  - `mean_clicks_per_active_day`
- **Assessments (`assessments` + `studentAssessment`):** Only assessments with `assessments.date <= cutoff_day` **and** `studentAssessment.date_submitted <= cutoff_day` are aggregated into:
  - `assessments_submitted_cutoff`
  - `mean_score_cutoff`
  - `late_submissions_cutoff`
  - `has_assessment_cutoff`
- All future VLE interactions (`date > cutoff_day`) and future assessments (`due_date > cutoff_day` or `date_submitted > cutoff_day`) are strictly excluded.

---

## 4. Duplicate & Missing Value Handling

- **Duplicates (`studentVle`):** Exact duplicate rows in `studentVle` (787,170 rows) are removed via `drop_duplicates()` prior to `groupby` aggregation.
- **Granularity Validation:** The constructed dataset has a strict 1:1 key on `(code_module, code_presentation, id_student)` (32,593 records).
- **Category Normalization:** `studentInfo.imd_band` value `"10-20"` is normalized to `"10-20%"`.
- **Missing Value Strategies:**
  - Missing `total_clicks_cutoff`, `active_days_cutoff`, `unique_sites_cutoff`, `assessments_submitted_cutoff`, `late_submissions_cutoff`, `has_assessment_cutoff`, `mean_score_cutoff` (students with no activity/submissions before cutoff) are filled with `0`.
  - Missing `date_registration` and any numeric nulls are imputed with the **training-set median** (`SimpleImputer(strategy="median")`).
  - Missing categorical values (e.g., `imd_band`) are imputed with `"Missing"` (`SimpleImputer(strategy="constant", fill_value="Missing")`).

---

## 5. Splitting & Train-Only Transformation Fitting

- **Student-Grouped Splitting (`split_student_grouped`):** Uses `GroupShuffleSplit` grouped by `id_student` (`test_size=0.2`, `val_size=0.1`) so students enrolled in multiple courses never appear in both training and evaluation splits.
- **Encoding & Scaling (`build_preprocessor`):**
  - Numeric features: `SimpleImputer(strategy="median")` + `StandardScaler()`.
  - Categorical features: `SimpleImputer(strategy="constant", fill_value="Missing")` + `OneHotEncoder(handle_unknown="ignore", sparse_output=False)`.
  - The `ColumnTransformer` is fit **only on `train`** and applied via `.transform()` to `val` and `test`. No resampling is applied to validation or test data.
