"""Train the drop model, log it to MLflow and register a new version."""
import argparse
import os

import mlflow
import pandas as pd
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException
from mlflow.models import infer_signature
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import TunedThresholdClassifierCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

MODEL_NAME = "drop-predictor"
CATEGORICAL = ["region", "operator"]
NUMERIC = ["latency_ms", "throughput"]
# MLflow saves with skops, which only loads types we explicitly trust
TRUSTED_TYPES = [
    "sklearn.metrics._classification.f1_score",
    "sklearn.metrics._scorer._CurveScorer",
    "sklearn.metrics._scorer._Scorer",
    "sklearn.utils._metadata_requests.MetadataRequest",
    "sklearn.utils._metadata_requests.MethodMetadataRequest",
]


def build_model(c: float):
    preprocess = ColumnTransformer(
        [
            ("categories", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
            ("numbers", StandardScaler(), NUMERIC),
        ]
    )
    pipeline = Pipeline(
        [("preprocess", preprocess), ("classifier", LogisticRegression(C=c, max_iter=1000))]
    )
    # Drops are rare, so a 0.5 cut-off would miss most of them.
    # This picks a better cut-off and keeps the probabilities unchanged.
    return TunedThresholdClassifierCV(pipeline, scoring="f1")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="data/sessions.csv")
    parser.add_argument("--c", type=float, default=1.0)
    args = parser.parse_args()

    df = pd.read_csv(args.data)
    X, y = df[CATEGORICAL + NUMERIC], df["dropped"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    mlflow.set_experiment("network-quality")

    with mlflow.start_run():
        model = build_model(args.c).fit(X_train, y_train)
        probability = model.predict_proba(X_test)[:, 1]
        predicted = model.predict(X_test)

        mlflow.log_params(
            {
                "model": "logistic_regression",
                "C": args.c,
                "rows": len(df),
                "drop_rate": round(y.mean(), 4),
                "threshold": round(float(model.best_threshold_), 4),
            }
        )
        metrics = {
            "pr_auc": average_precision_score(y_test, probability),
            "roc_auc": roc_auc_score(y_test, probability),
            "precision": precision_score(y_test, predicted),
            "recall": recall_score(y_test, predicted),
            "f1": f1_score(y_test, predicted),
        }
        mlflow.log_metrics(metrics)
        info = mlflow.sklearn.log_model(
            model,
            name="model",
            signature=infer_signature(X_test, predicted),
            input_example=X_test.head(3),
            registered_model_name=MODEL_NAME,
            skops_trusted_types=TRUSTED_TYPES,
        )

    version = info.registered_model_version
    client = MlflowClient()
    try:
        client.get_model_version_by_alias(MODEL_NAME, "champion")
    except MlflowException:
        # First model ever: there is nothing to compare with
        client.set_registered_model_alias(MODEL_NAME, "champion", version)

    print({k: round(v, 3) for k, v in metrics.items()})
    print(f"Registered {MODEL_NAME} version {version}")


if __name__ == "__main__":
    main()
