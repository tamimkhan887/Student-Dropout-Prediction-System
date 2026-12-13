# Feature Engineering Documentation

**Module:** [engineering.py](../backend/ml/features/engineering.py)  
**Runner:** [run_feature_engineering.py](../scripts/run_feature_engineering.py)  
**Prediction Cutoff:** `cutoff_day = 60` (days relative to module presentation start)  
**Granularity:** One row per `(code_module, code_presentation, id_student)`

---

## 1. Registration & Course Context Features

| Feature | Definition |
| --- | --- |
| `date_registration` | Days between student registration and presentation start (negative = before start). |
| `has_registration_date` | Binary indicator (`1` if `date_registration` is present). |
| `is_late_registration` | Binary indicator (`1` if `date_registration > 0`). |
| `days_registered_before_start` | `max(0, -date_registration)` when `date_registration` is present; `NaN` otherwise (imputed on train). |
| `code_module` | Module identifier (`AAA`–`GGG`). |
| `code_presentation` | Presentation identifier (e.g., `2014J`). |
| `presentation_semester` | Cohort intake (`B` = February, `J` = October) extracted from `code_presentation`. |
| `module_presentation_length` | Course length in days from `courses.csv`. |
| `highest_education` | Highest qualification on entry. |
| `age_band` | Age group (`0-35`, `35-55`, `55<=`). |
| `num_of_prev_attempts` | Number of prior attempts at this module. |
| `is_repeat_attempt` | Binary indicator (`1` if `num_of_prev_attempts > 0`). |
| `studied_credits` | Total credits currently studied. |

---

## 2. Assessment Features (`due_date <= 60` and `date_submitted <= 60`)

| Feature | Definition |
| --- | --- |
| `eligible_assessments_count` | Number of module-presentation assessments due on or before `cutoff_day`. |
| `assessments_submitted_count` | Distinct eligible assessments submitted on or before `cutoff_day`. |
| `assessment_completion_rate` | `assessments_submitted_count / eligible_assessments_count` (`0.0` if none eligible). |
| `has_any_assessment` | Binary indicator (`1` if `assessments_submitted_count > 0`). |
| `banked_assessments_count` | Count of submitted assessments transferred from a prior presentation (`is_banked == 1`). |
| `mean_score`, `min_score`, `max_score`, `score_std` | Summary statistics of submitted assessment scores (`0.0` when no submissions). |
| `weighted_mean_score` | Weight-adjusted mean score across submitted assessments. |
| `mean_submission_delay` | Mean of `(date_submitted - due_date)` in days (negative = early, positive = late). |
| `late_submissions_count` | Number of assessments submitted after `due_date`. |
| `late_submission_ratio` | `late_submissions_count / assessments_submitted_count`. |
| `earliest_submission_day`, `latest_submission_day` | First and last submission day (`0.0` if no submissions). |

---

## 3. VLE Engagement Features (`date <= 60`)

| Feature | Definition |
| --- | --- |
| `total_clicks` | Total `sum_click` across all VLE interactions up to `cutoff_day`. |
| `log1p_total_clicks` | `log(1 + total_clicks)` to reduce right-skewness. |
| `has_vle_activity` | Binary indicator (`1` if `total_clicks > 0`). |
| `active_days` | Distinct days with at least one VLE interaction up to `cutoff_day`. |
| `activity_rate` | `active_days / (cutoff_day + 1)`. |
| `unique_sites_accessed` | Distinct `id_site` materials accessed up to `cutoff_day`. |
| `mean_clicks_per_active_day` | `total_clicks / active_days` (`0.0` if `active_days == 0`). |
| `max_daily_clicks` | Maximum total clicks in a single day up to `cutoff_day`. |
| `pre_start_clicks` | Total clicks before course start (`date < 0`). |
| `early_window_clicks` | Total clicks in `[0, cutoff_day // 2]` (days `0–30`). |
| `recent_window_clicks` | Total clicks in `(cutoff_day // 2, cutoff_day]` (days `31–60`). |
| `engagement_trend_ratio` | `(recent_window_clicks + 1) / (early_window_clicks + 1)` capturing engagement momentum. |
| `first_active_day`, `last_active_day` | Earliest and latest active day (`cutoff_day + 1` and `-999.0` if inactive). |
| `days_since_last_activity` | `cutoff_day - last_active_day` (`cutoff_day + 1` if no activity). |
| `clicks_resource`, `clicks_oucontent`, `clicks_forumng`, `clicks_quiz`, `clicks_subpage`, `clicks_url`, `clicks_homepage`, `clicks_oucollaborate`, `clicks_other` | Total clicks by VLE `activity_type` category up to `cutoff_day`. |
| `unique_activity_types` | Count of distinct VLE material categories accessed. |

---

## 4. Sensitive & Proxy Variables Review

The following OULAD attributes were reviewed for fairness and proxy risk:
- **Protected / Sensitive Attributes:** `gender`, `disability`
- **Geographic & Socioeconomic Proxies:** `region`, `imd_band` (Index of Multiple Deprivation)

**Decision:** By default (`include_sensitive_features=False`), all four columns (`gender`, `disability`, `region`, `imd_band`) are **excluded from the model feature matrix** so predictions are driven by student engagement, assessment behavior, and course context rather than demographic or socioeconomic status. They remain available in `studentInfo` for post-hoc fairness auditing if needed.

---

## 5. Leakage & Bias Safeguards

- `final_result` and `date_unregistration` are strictly excluded from all feature tables.
- No features are selected or pruned using test-set performance.
- Missing VLE activity and missing assessments are explicitly represented with `0` counts and binary activity indicators (`has_vle_activity`, `has_any_assessment`).
