import os

import mlflow
import pandas as pd

MODEL_NAME = os.getenv("MODEL_NAME", "drop-predictor")


class DropModel:
    def __init__(self, version: str):
        self.version = version
        # The server address comes from MLFLOW_TRACKING_URI
        self._model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}/{version}")

    def predict(self, features: dict) -> tuple[float, bool]:
        row = pd.DataFrame([features])
        probability = float(self._model.predict_proba(row)[0, 1])
        dropped = bool(self._model.predict(row)[0])
        return probability, dropped


def load_model() -> DropModel:
    return DropModel(os.environ["MODEL_VERSION"])