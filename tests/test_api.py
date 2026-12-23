from simulator.generate import generate_now


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["service"] == "breathe-kit"


def test_ingest_and_latest(client):
    indoor, outdoor = generate_now(seed=3)
    outdoor_res = client.post("/api/telemetry", json=outdoor)
    indoor_res = client.post("/api/telemetry", json=indoor)
    assert outdoor_res.status_code == 200
    assert indoor_res.status_code == 200
    payload = indoor_res.json()
    assert payload["stored"] is True
    assert payload["synthetic"] is True
    assert "aqi" in payload["aqi"]

    latest = client.get("/api/latest").json()
    assert latest["indoor"]["device_id"] == indoor["device_id"]
    assert latest["outdoor"]["device_id"] == outdoor["device_id"]
    assert latest["evaluation"]["ventilation"]["title"]


def test_summary_alerts_and_advisor(client):
    for sample in generate_now(seed=4):
        assert client.post("/api/telemetry", json=sample).status_code == 200

    summary = client.get("/api/summary")
    assert summary.status_code == 200
    body = summary.json()
    assert body["synthetic"] is True
    assert body["reading_count"] >= 2
    assert "notice" in body

    advisor = client.get("/api/advisor", params={"force_offline": True})
    assert advisor.status_code == 200
    advice = advisor.json()
    assert advice["source"] == "offline"
    assert advice["headline"]

    readings = client.get("/api/readings", params={"limit": 10})
    assert readings.status_code == 200
    assert len(readings.json()["readings"]) >= 2


def test_rejects_invalid_telemetry(client):
    bad = generate_now(seed=5)[0]
    bad["humidity"] = 140
    response = client.post("/api/telemetry", json=bad)
    assert response.status_code == 422


def test_dashboard_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Breathe Kit" in response.text
    css = client.get("/css/styles.css")
    js = client.get("/js/app.js")
    assert css.status_code == 200
    assert js.status_code == 200
