from typing import Literal

from pydantic import BaseModel, Field


class Session(BaseModel):
    region: Literal["cairo", "giza", "alexandria", "delta", "upper_egypt"]
    operator: Literal["operator_a", "operator_b", "operator_c"]
    latency_ms: float = Field(gt=0)
    throughput: float = Field(gt=0, description="Mbps")


class Prediction(BaseModel):
    drop_probability: float
    dropped: bool
    model_version: str