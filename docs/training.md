# Machine Learning Training Pipeline Documentation

**Modules:**
- [trainer.py](../backend/ml/training/trainer.py)
- [train_models.py](../scripts/train_models.py)

---

## 1. Data Partitioning & Leakage Prevention

- **Input Dataset:** `data/processed/features_cutoff_60.csv` (32,593 student-course records, `cutoff_day = 60`).
- **Group-Aware Splitting (`create_group_splits`):**
  - Uses `GroupShuffleSplit` grouped by `id_student` (`test_size = 0.20`, `val_size = 0.10`, `train_size = 0.70`, `random_state = 42`).
  - Guarantees **zero `id_student` overlap** across training, validation, and test sets so multi-course students cannot leak across partitions.
- **Train-Only Preprocessing:**
  - `ColumnTransformer` (median imputation + `StandardScaler` for numeric features; `"Missing"` imputation + `OneHotEncoder(handle_unknown="ignore")` for categoricals) is fit **exclusively on `train`** and applied via `.transform()` to `val` and `test`.
- **Held-Out Test Isolation:**
  - Hyperparameter tuning and imbalance strategy selection use **validation ROC-AUC only**. The held-out test set is evaluated once at the end for final reporting.

---

## 2. Class Imbalance Investigation & Handling

- In OULAD, `Withdrawn` (`1`) represents ~31.16% of enrollments and `Non-Withdrawn` (`0`) represents ~68.84% (imbalance ratio ≈ 2.21:1).
- For each algorithm family, three strategies are compared on validation data:
  1. **Unweighted** (`class_weight=None` / `scale_pos_weight=1.0`)
  2. **Class-weighted** (`class_weight="balanced"` / `"balanced_subsample"` for LR/RF; `scale_pos_weight = neg/pos` for XGBoost)
  3. **Training-only minority oversampling** (`oversample_minority_in_training` applied strictly to training data, never to validation or test data)

---

## 3. Algorithms & Saved Artifacts

1. **Logistic Regression (Baseline):** `C` in `{0.1, 1.0, 10.0}`, `max_iter=1000`.
2. **Random Forest:** `n_estimators` in `{200, 300}`, `max_depth` in `{10, 15, 20}`, `min_samples_leaf` in `{3, 5}`.
3. **XGBoost Classifier:** `n_estimators` in `{200, 300}`, `max_depth` in `{4, 5, 6}`, `learning_rate` in `{0.03, 0.05}`, `subsample` & `colsample_bytree` in `{0.8, 0.85}`.

### Output Artifacts (`models/`)
- `dropout_model.joblib` — Best full `Pipeline(preprocessor, classifier)` selected by validation ROC-AUC.
- `logistic_regression.joblib`, `random_forest.joblib`, `xgboost.joblib` — Best tuned pipeline per algorithm family.
- `experiment_results.json` — Full tuning trials, class imbalance summary, validation metrics, and final held-out test metrics.
- `model_config.json` — Selected model metadata, hyperparameters, and exact feature lists.
