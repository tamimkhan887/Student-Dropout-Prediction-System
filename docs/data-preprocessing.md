# OULAD Data Preprocessing Documentation

**Modules:**
- [validation.py](../backend/ml/preprocessing/validation.py)
- [pipeline.py](../backend/ml/preprocessing/pipeline.py)
- [run_preprocessing.py](../scripts/run_preprocessing.py)

---

## 1. Raw Data Loading & Schema Validation

- All 7 OULAD CSV files are loaded from `data/raw/` using `na_values=["?"]` so literal `"?"` sentinels are parsed as `NaN` without modifying raw files on disk.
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
- **VLE Activity (`studentVle`):** Only rows with `date <= cutoff_day` are aggregated.
- **Assessments (`assessments` + `studentAssessment`):** Only assessments with `assessments.date <= cutoff_day` **and** `studentAssessment.date_submitted <= cutoff_day` are aggregated.
- All future VLE interactions and future assessments are strictly excluded.

---

## 4. Duplicate & Missing Value Handling

- **Duplicates (`studentVle`):** 787,170 exact duplicate rows are removed via `drop_duplicates()` prior to aggregation (`9,868,110` rows remaining).
- **Granularity Validation:** Strict 1:1 key on `(code_module, code_presentation, id_student)` (`32,593` records).
- **Category Normalization:** `studentInfo.imd_band` value `"10-20"` is normalized to `"10-20%"`.
- **Missing Value Strategies:**
  - Missing activity/submission aggregates are filled with `0` alongside binary activity flags.
  - Missing `date_registration` and numeric nulls are imputed with the **training-set median** (`SimpleImputer(strategy="median")`).
  - Missing categorical values are imputed with `"Missing"` (`SimpleImputer(strategy="constant", fill_value="Missing")`).

---

## 5. Splitting & Train-Only Transformation Fitting

- **Student-Grouped Splitting (`split_student_grouped`):** Uses `GroupShuffleSplit` grouped by `id_student` (`22,828` train / `3,294` val / `6,471` test) so multi-course students never leak across partitions.
- **Encoding & Scaling (`build_preprocessor`):** `ColumnTransformer` (median imputation + `StandardScaler` for numerics; `"Missing"` imputation + `OneHotEncoder(handle_unknown="ignore")` for categoricals) is fit **on training data only**. No resampling is applied to validation or test data.
