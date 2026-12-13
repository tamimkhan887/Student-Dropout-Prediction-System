# MongoDB Database Design

**Modules:**
- [connection.py](../backend/app/database/connection.py)
- [documents.py](../backend/app/models/documents.py)
- [repositories.py](../backend/app/database/repositories.py)

---

## 1. Collections & Schemas

1. **`users`:** `user_id`, `name`, `email`, `password_hash` (bcrypt), `role` (`Admin` | `Academic Staff`), `account_status` (`active` | `inactive` | `suspended`), `created_at`.
2. **`uploads`:** `uploader`, `original_filename`, `upload_timestamp`, `validation_status` (`pending` | `valid` | `invalid` | `failed`), `processing_summary`.
3. **`predictions`:** `student_reference`, `course_reference`, `model_version`, `predicted_probability`, `risk_category` (`Low Risk` | `Medium Risk` | `High Risk`), `prediction_timestamp`, optional `summary_metrics`.
4. **`explanations`:** `prediction_reference`, `feature_contributions`, `explanation_metadata`.
5. **`audit_logs`:** `user_action`, `timestamp`, `relevant_record_reference`, `actor_id`.

---

## 2. Indexes

- `users`: Unique index on `user_id`, unique index on `email`.
- `uploads`: Index on `uploader`, descending index on `upload_timestamp`.
- `predictions`: Compound index on `(student_reference, course_reference, prediction_timestamp DESC)`, index on `risk_category`, descending index on `prediction_timestamp`.
- `explanations`: Unique index on `prediction_reference`.
- `audit_logs`: Descending index on `timestamp`, index on `relevant_record_reference`.

---

## 3. Privacy & Validation Guarantees

- Every document is validated with Pydantic v2 before insertion.
- Raw OULAD CSVs and sensitive student attributes (`gender`, `disability`, `region`, `imd_band`) are **never stored** in MongoDB.
- Repositories use `PaginatedResult` for historical queries and wrap `PyMongoError` into structured `DatabaseError` (`503 Service Unavailable`) responses.
