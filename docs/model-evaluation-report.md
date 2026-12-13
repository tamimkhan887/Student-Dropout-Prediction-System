# Model Evaluation Report

**Evaluation Script:** [evaluate_models.py](../scripts/evaluate_models.py)  
**Evaluator Module:** [evaluator.py](../backend/ml/evaluation/evaluator.py)  
**Structured Results:** [evaluation_report.json](../models/evaluation_report.json)  
**Held-Out Test Set:** 6,471 student-course enrollments (1,955 `Withdrawn` [30.21%], 4,516 `Non-Withdrawn` [69.79%])

---

## 1. Threshold Selection Strategy (Validation Data Only)

We do **not** assume `0.50` is optimal for early-warning withdrawal prediction. In an academic decision-support setting, **false negatives** (failing to flag a student who later withdraws) carry higher cost than **false positives** (low-cost proactive advisor outreach).  

Using the **validation set only** (`3,294` enrollments), we searched thresholds in `[0.20, 0.75]` optimizing $F_{1.5}$ (which weights withdrawal recall $2.25\times$ more than precision):
- **Logistic Regression:** `threshold = 0.36`
- **Random Forest:** `threshold = 0.24`
- **XGBoost:** `threshold = 0.36`

---

## 2. Held-Out Test Set Comparison

### At Validation-Tuned Operating Thresholds

| Model | Threshold | ROC-AUC | PR-AUC | Recall (Withdrawn) | Precision | F1-Score | Accuracy | Brier Score | TP | FP | FN | TN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Logistic Regression** | 0.36 | 0.8713 | 0.7927 | 0.8189 | 0.5981 | 0.6913 | 0.7790 | 0.1364 | 1,601 | 1,076 | 354 | 3,440 |
| **Random Forest** | 0.24 | 0.8761 | 0.8023 | 0.8123 | 0.6193 | 0.7028 | 0.7925 | **0.1178** | 1,588 | 976 | 367 | 3,540 |
| **XGBoost** | 0.36 | **0.8763** | **0.8065** | **0.8220** | 0.5985 | 0.6927 | 0.7796 | 0.1308 | **1,607** | 1,078 | **348** | 3,438 |

### Why Accuracy and Default `0.50` Threshold Are Misleading

At the default `0.50` threshold, Random Forest achieves the highest accuracy (`0.8424`), yet misses **683** withdrawing students (Recall = `0.6506`). Tuning the threshold on validation data increases XGBoost's withdrawal recall from `0.7483` (`FN = 492`) to **`0.8220` (`FN = 348`)**, catching 144 additional at-risk students at the cost of manageable outreach false positives (`FP = 1,078`).

---

## 3. Visualizations

- [ROC Curves Comparison](figures/roc_curves_comparison.png)
- [Precision-Recall Curves Comparison](figures/pr_curves_comparison.png)
- [Probability Calibration Comparison](figures/calibration_curves_comparison.png)
- [Confusion Matrices Comparison](figures/confusion_matrices_comparison.png)

---

## 4. Final Model Selection Rationale

**Selected Model:** **XGBoost Classifier** (`operating_threshold = 0.36`)

1. **Highest Ranking & Imbalance Performance:** Achieved the top validation ROC-AUC (`0.8562`) and PR-AUC (`0.7888`), and confirmed on the held-out test set with the highest ROC-AUC (`0.8763`) and PR-AUC (`0.8065`).
2. **Highest Withdrawal Recall:** At `0.36`, achieved **`82.20%` recall** with the fewest missed withdrawals (`FN = 348`).
3. **Explainability Compatibility:** Supports exact, low-latency `shap.TreeExplainer` for real-time FastAPI predictions.

---

## 5. Limitations & Recommendations

- **Probability Calibration:** Random Forest achieved a slightly lower Brier score (`0.1178`) than XGBoost (`0.1308`) because XGBoost used `scale_pos_weight` > 1, which shifts raw predicted probabilities upward. **Recommendation:** Apply Platt/isotonic calibration (`CalibratedClassifierCV`) if exact probability estimates are displayed as calibrated percentages rather than risk scores.
- **Pre-Course Withdrawals:** Some OULAD withdrawals occur before day 0 (`date_unregistration < 0`), where VLE activity is naturally 0. **Recommendation:** In deployment, display a clear "no engagement recorded" flag alongside the risk tier.
- **Cohort Drift:** Models trained on 2013–2014 OULAD cohorts should be periodically re-evaluated on newer presentations before production reliance.
