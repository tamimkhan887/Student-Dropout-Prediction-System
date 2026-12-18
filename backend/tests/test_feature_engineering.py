from ml.features.engineering import (
    SENSITIVE_OR_PROXY_COLUMNS,
    add_engineered_features,
    build_feature_dataset,
)
from tests.test_preprocessing import make_synthetic_kaggle_df


def test_add_engineered_features_and_sensitive_filtering() -> None:
    raw_df = make_synthetic_kaggle_df(8)
    feats = build_feature_dataset(raw_df, include_sensitive_features=False)

    for col in SENSITIVE_OR_PROXY_COLUMNS:
        assert col not in feats.columns

    assert "Final_Grade" not in feats.columns
    assert "Dropped_Out" not in feats.columns
    assert "grade_mean_early" in feats.columns
    assert "grade_trend" in feats.columns
    assert "is_failing_early" in feats.columns
    assert "support_count" in feats.columns
    assert "engagement_balance" in feats.columns

    # Verify computation on failing row (idx 0: Grade_1=8, Grade_2=7, School_Support=yes, Family_Support=yes, Extra_Paid_Class=no)
    row0 = feats.iloc[0]
    assert row0["grade_mean_early"] == 7.5
    assert row0["grade_trend"] == -1
    assert row0["is_failing_early"] == 1
    assert row0["support_count"] == 2
    assert row0["target"] == 1


def test_add_engineered_features_works_for_inference_without_target() -> None:
    raw_df = make_synthetic_kaggle_df(2).drop(columns=["Final_Grade", "Dropped_Out"])
    inf_df = add_engineered_features(raw_df, include_sensitive_features=False)
    assert "grade_mean_early" in inf_df.columns
    assert "Gender" not in inf_df.columns
