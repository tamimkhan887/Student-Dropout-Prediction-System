from pathlib import Path

import numpy as np
import pandas as pd

from ml.explainability.shap_explainer import ShapExplanationService
from ml.training.trainer import run_training_experiments


def _make_shap_test_df(n_students: int = 60) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    rows = []
    for sid in range(1, n_students + 1):
        clicks = int(rng.integers(0, 300))
        score = float(rng.uniform(25, 95))
        target = 1 if clicks < 120 else 0
        rows.append(
            {
                "code_module": "AAA",
                "code_presentation": "2014J",
                "id_student": sid,
                "presentation_semester": "J",
                "highest_education": "A Level or Equivalent",
                "age_band": "0-35",
                "num_of_prev_attempts": 0,
                "studied_credits": 60,
                "date_registration": -15.0,
                "module_presentation_length": 268,
                "total_clicks": clicks,
                "mean_score": score,
                "target": target,
            }
        )
    return pd.DataFrame(rows)


def test_shap_service_global_and_local_explanations(tmp_path: Path) -> None:
    df = _make_shap_test_df(60)
    run_training_experiments(df=df, models_dir=tmp_path, cutoff_day=60, random_state=42)

    service = ShapExplanationService.from_artifact(
        model_path=tmp_path / "dropout_model.joblib",
        background_df=df.iloc[:20],
    )

    single_exp = service.explain_prediction(df.iloc[[0]], top_k=5)
    assert 0.0 <= single_exp["withdrawal_probability"] <= 1.0
    assert single_exp["risk_level"] in {"Low", "Moderate", "High"}
    assert len(single_exp["top_contributing_factors"]) <= 5
    for factor in single_exp["positive_risk_factors"]:
        assert factor["shap_value"] > 0
        assert factor["direction"] == "increases_risk"
    for factor in single_exp["negative_risk_factors"]:
        assert factor["shap_value"] < 0
        assert factor["direction"] == "decreases_risk"

    importance, figs = service.generate_shap_visualizations(
        sample_df=df,
        figures_dir=tmp_path / "figures",
        max_samples=30,
    )
    assert len(importance) > 0
    assert (tmp_path / "figures" / "shap_summary_beeswarm.png").exists()
    assert (tmp_path / "figures" / "shap_global_importance.png").exists()
    assert len(figs) == 2
