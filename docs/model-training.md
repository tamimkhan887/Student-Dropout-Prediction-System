# Machine Learning Training Pipeline Documentation

**Modules:**
- [trainer.py](../backend/ml/training/trainer.py)
- [train_models.py](../scripts/train_models.py)

---

## 1. Data Partitioning & Leakage Prevention

- **Input Dataset:** `data/processed/features_cutoff_60.csv` (`32,593` student-course records, `55` columns, `cutoff_day = 60`).
- **Group-Aware Splitting (`create_group_splits`):**
  - `GroupShuffleSplit` grouped by `id_student`: **22,828** train / **3,294** validation / **6,471** held-out test rows (`random_state = 42`).
  - Zero `id_student` overlap across partitions.
- **Train-Only Preprocessing:** `ColumnTransformer` is fit exclusively on `train` and applied via `.transform()` to `val` and `test`.
- **Held-Out Test Isolation:** Hyperparameter tuning and imbalance strategy selection use **validation ROC-AUC only**.

---

## 2. Class Imbalance Investigation & Handling

- In OULAD, `Withdrawn` (`1`) accounts for `31.16%` of enrollments (`imbalance_ratio ≈ 2.21:1`).
- Three strategies were compared on validation data for each algorithm:
  1. Unweighted (`class_weight=None` / `scale_pos_weight=1.0`)
  2. Class-weighted (`class_weight="balanced"` / `"balanced_subsample"`, `scale_pos_weight = neg/pos`)
  3. Training-only minority oversampling (`oversample_minority_in_training`, never applied to validation or test data)

---

## 3. Algorithms & Reproducing Training

1. **Logistic Regression (Baseline)**
2. **Random Forest**
3. **XGBoost Classifier**

To reproduce training and evaluation from the repository root:
```powershell
python scripts/run_preprocessing.py
python scripts/run_feature_engineering.py
python scripts/train_models.py
python scripts/evaluate_models.py
python scripts/generate_shap.py
```

Output artifacts saved in `models/`: `dropout_model.joblib`, `logistic_regression.joblib`, `random_forest.joblib`, `xgboost.joblib`, `experiment_results.json`, `model_config.json`, `evaluation_report.json`, and `global_shap_importance.json`.
