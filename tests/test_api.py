GOOD = {"region": "cairo", "operator": "operator_a", "latency_ms": 40, "throughput": 30}
BAD = {**GOOD, "latency_ms": 280, "throughput": 1.2}


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "model_version": "test"}


def test_predict(client):
    response = client.post("/predict", json=BAD)
    assert response.status_code == 200
    assert response.json() == {"drop_probability": 0.9, "dropped": True, "model_version": "test"}


def test_predict_rejects_bad_input(client):
    assert client.post("/predict", json={**GOOD, "region": "mars"}).status_code == 422
    assert client.post("/predict", json={**GOOD, "latency_ms": -1}).status_code == 422


def test_stats_counts_predictions(client):
    client.post("/predict", json=GOOD)
    client.post("/predict", json=BAD)
    body = client.get("/stats").json()
    assert body["predictions"] == 2
    assert body["predicted_drops"] == 1
    assert body["average_drop_probability"] == 0.5