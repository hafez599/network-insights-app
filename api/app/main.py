import socket
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from .model import load_model
from .schemas import Prediction, Session
from .tracing import setup_tracing, tracer

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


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
setup_tracing(app)


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    start = time.perf_counter()
    status = 500  # stays 500 if the endpoint crashes
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        # "/predict", not the raw URL, so random URLs don't create new series
        path = getattr(request.scope.get("route"), "path", "unmatched")
        if path != "/metrics":
            REQUESTS.labels(request.method, path, str(status)).inc()
            LATENCY.labels(request.method, path).observe(time.perf_counter() - start)


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/health")
def health(request: Request):
    return {"status": "ok", "model_version": request.app.state.model.version}


@app.post("/predict", response_model=Prediction)
def predict(session: Session, request: Request):
    model = request.app.state.model
    with tracer.start_as_current_span("model.predict") as span:
        probability, dropped = model.predict(session.model_dump())
        span.set_attribute("model.version", model.version)
        span.set_attribute("prediction.probability", probability)
        span.set_attribute("prediction.dropped", dropped)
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