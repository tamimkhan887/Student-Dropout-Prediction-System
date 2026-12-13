# Limitations and Future Work

## 1. Current Limitations

1. **Historical Cohort Scope:** Models are trained on 2013–2014 Open University Learning Analytics Dataset (OULAD) cohorts; institutional curriculum changes or new student demographics may shift feature distributions.
2. **Temporal Cutoff Horizon (`cutoff_day = 60`):** Early-warning predictions only observe VLE and assessment behavior up to Day 60. Withdrawals occurring before Day 0 (`2,676` pre-course withdrawals in OULAD) have zero post-start activity.
3. **Probability Calibration:** `XGBoost` with class weighting (`scale_pos_weight`) achieved the best ROC-AUC (`0.8763`) and PR-AUC (`0.8065`), while `Random Forest` achieved a slightly lower Brier score (`0.1178` vs `0.1308`).
4. **Non-Causal SHAP Explanations:** SHAP values explain model feature associations, not causal effects, and must be used strictly for human-in-the-loop advisor triage.
5. **Single-Node Session & Rate-Limit Stores:** `TokenRevocationStore` and `SlidingWindowRateLimiter` are in-memory; multi-worker production deployments require Redis.
6. **Live Docker Verification:** `docker compose config` was validated, while live `docker compose up -d` execution requires starting Docker Desktop on the host.

---

## 2. Future Improvements

- **Multi-Horizon Early Warning:** Train cutoff-specific models (e.g., Day 15, Day 30, Day 60, Day 90) for progressive semester monitoring.
- **Post-Hoc Calibration:** Apply `CalibratedClassifierCV` (isotonic or Platt scaling) to XGBoost probabilities.
- **Redis-Backed Auth & Rate Limiting:** Externalize session revocation and rate-limit counters for horizontal backend scaling.
- **Cohort Drift Monitoring:** Track feature distribution drift (PSI/KS tests) and periodic recalibration alerts.
- **LMS Integration:** Direct LTI/Canvas/Moodle connectors to replace manual CSV batch uploads.
