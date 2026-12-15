from unittest import mock

import pytest
import redis

from jobs.tasks import compute_fib, fib


@pytest.mark.parametrize("n,expected", [(0, 0), (1, 1), (2, 1), (10, 55), (30, 832040)])
def test_fib(n, expected):
    assert fib(n) == expected


def test_compute_fib_returns_string():
    assert compute_fib.run(10) == "55"


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_ok(client):
    with mock.patch("jobs.views.redis.Redis.from_url") as from_url:
        from_url.return_value.ping.return_value = True
        response = client.get("/readyz")
    assert response.status_code == 200


def test_readyz_when_redis_is_down(client):
    with mock.patch("jobs.views.redis.Redis.from_url") as from_url:
        from_url.return_value.ping.side_effect = redis.ConnectionError("connection refused")
        response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"


def test_create_job_queues_task(client):
    with mock.patch("jobs.views.compute_fib.delay") as delay:
        delay.return_value.id = "abc123"
        response = client.post("/api/jobs", data={"n": 25}, content_type="application/json")
    assert response.status_code == 202
    assert response.json() == {"id": "abc123", "status_url": "/api/jobs/abc123"}
    delay.assert_called_once_with(25)


@pytest.mark.parametrize(
    "body",
    ["", "not json", '{"x": 1}', '{"n": "abc"}', '{"n": -1}', '{"n": 10001}', "[1, 2]"],
)
def test_create_job_rejects_bad_input(client, body):
    with mock.patch("jobs.views.compute_fib.delay") as delay:
        response = client.post("/api/jobs", data=body, content_type="application/json")
    assert response.status_code == 400
    delay.assert_not_called()


def test_job_status_success(client):
    with mock.patch("jobs.views.AsyncResult") as async_result:
        async_result.return_value.state = "SUCCESS"
        async_result.return_value.successful.return_value = True
        async_result.return_value.result = "55"
        response = client.get("/api/jobs/abc123")
    assert response.json() == {"id": "abc123", "state": "SUCCESS", "result": "55"}


def test_metrics_endpoint_exposes_queue_length(client):
    with mock.patch("jobs.metrics.redis.Redis.from_url") as from_url:
        from_url.return_value.llen.return_value = 3
        response = client.get("/metrics")
    assert response.status_code == 200
    assert b'demo_celery_queue_length{queue="celery"} 3.0' in response.content
    assert b"django_http_requests_latency_seconds_by_view_method" in response.content
