import socket
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from .model import load_model
from .schemas import Prediction, Session


class Stats:
    """Counters for this process only. They reset on restart."""

    def __init__(self):
        self._lock = threading.Lock()
        self.predictions = 0
        self.predicted_drops = 0
        self.probability_sum = 0.0

    def record(self, probability: float, dropped: bool):
        with self._lock:
            self.predictions += 1
            self.predicted_drops += int(dropped)
            self.probability_sum += probability

    def snapshot(self) -> dict:
        with self._lock:
            average = self.probability_sum / self.predictions if self.predictions else 0.0
            return {
                "predictions": self.predictions,
                "predicted_drops": self.predicted_drops,
                "average_drop_probability": round(average, 4),
            }

@asynccontextmanager
async def lifespan(app: FastAPI):
    # The app accepts no requests until the model is loaded
    app.state.model = load_model()
    app.state.stats = Stats()
    yield


app = FastAPI(title="Network Quality Insights", lifespan=lifespan)


@app.get("/health")
def health(request: Request):
    return {"status": "ok", "model_version": request.app.state.model.version}


@app.post("/predict", response_model=Prediction)
def predict(session: Session, request: Request):
    model = request.app.state.model
    probability, dropped = model.predict(session.model_dump())
    request.app.state.stats.record(probability, dropped)
    return Prediction(
        drop_probability=round(probability, 4),
        dropped=dropped,
        model_version=model.version,
    )


@app.get("/stats")
def stats(request: Request):
    return {
        "pod": socket.gethostname(),
        "model_version": request.app.state.model.version,
        **request.app.state.stats.snapshot(),
    }
# hafozaa