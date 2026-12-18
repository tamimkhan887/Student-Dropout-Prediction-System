from pathlib import Path

from ml.explainability.shap_explainer import ShapExplanationService
from ml.features.engineering import build_feature_dataset
from ml.training.trainer import run_training_experiments
from tests.test_preprocessing import make_synthetic_kaggle_df


def test_shap_service_global_and_local_explanations(tmp_path: Path) -> None:
    df = build_feature_dataset(make_synthetic_kaggle_df(60))
    run_training_experiments(df=df, models_dir=tmp_path, random_state=42)

    service = ShapExplanationService.from_artifact(
        model_path=tmp_path / "dropout_model.joblib",
        background_df=df.iloc[:20],
    )

    single_exp = service.explain_prediction(df.iloc[[0]], top_k=5)
    assert 0.0 <= single_exp["withdrawal_probability"] <= 1.0
    assert single_exp["risk_level"] in {"Low", "Moderate", "High"}
    assert len(single_exp["top_contributing_factors"]) <= 5

    importance, figs = service.generate_shap_visualizations(
        sample_df=df,
        figures_dir=tmp_path / "figures",
        max_samples=30,
    )
    assert len(importance) > 0
    assert (tmp_path / "figures" / "shap_summary_beeswarm.png").exists()
    assert (tmp_path / "figures" / "shap_global_importance.png").exists()
    assert len(figs) == 2
