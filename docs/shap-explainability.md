# SHAP Explainable AI Documentation

**Module:** [shap_explainer.py](../backend/ml/explainability/shap_explainer.py)  
**Runner:** [generate_shap.py](../scripts/generate_shap.py)  
**Global Importance Artifact:** [global_shap_importance.json](../models/global_shap_importance.json)

---

## 1. Methodology

- **Explainer:** `shap.TreeExplainer` bound directly to the selected `XGBClassifier` inside the trained `dropout_model.joblib` pipeline, operating on the exact `ColumnTransformer`-preprocessed feature vector used for prediction.
- **Consistency Guarantee:** Both `withdrawal_probability` and SHAP contributions are computed from the same `Pipeline` instance (`preprocessor` + `classifier`), ensuring explanations correspond directly to the model's actual prediction.
- **Directionality (Log-Odds Space):**
  - **Positive SHAP value (`> 0`):** Feature value pushes the model's prediction **toward higher withdrawal risk** (`increases_risk`).
  - **Negative SHAP value (`< 0`):** Feature value pushes the model's prediction **toward lower withdrawal risk** (`decreases_risk`).

---

## 2. Global Feature Importance (Top Drivers)

Evaluated across 500 validation student-course records (`mean(|SHAP|)`):

1. `last_active_day` (**0.8079**) — Last Active Day in VLE
2. `weighted_mean_score` (**0.2373**) — Weighted Mean Assessment Score
3. `assessment_completion_rate` (**0.2136**) — Assessment Completion Rate
4. `studied_credits` (**0.1819**) — Total Studied Credits
5. `eligible_assessments_count` (**0.1749**) — Eligible Assessments Count
6. `max_score` (**0.1183**) — Max Score
7. `days_since_last_activity` (**0.1183**) — Days Since Last VLE Activity
8. `mean_submission_delay` (**0.1008**) — Average Submission Delay (Days)

### Visualizations
- [SHAP Summary Beeswarm Plot](figures/shap_summary_beeswarm.png)
- [Global Feature Importance Bar Chart](figures/shap_global_importance.png)

---

## 3. Responsible Interpretation & Limitations

- **Correlation, Not Causation:** SHAP values quantify how much each feature contributed to the *model's prediction* relative to the baseline expectation. They **do not prove causal relationships**.
- **No Guaranteed Counterfactuals:** Changing a single feature (e.g., increasing VLE clicks) does not guarantee a student's real-world outcome will change.
- **Academic Staff Guidance:** Explanations are presented with plain-language labels (`"Last Active Day in VLE"`, `"Assessment Completion Rate"`) to support human advisor triage, not automated decision-making.
