import json

import redis
from celery.result import AsyncResult
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .metrics import JOBS_SUBMITTED
from .tasks import compute_fib

MAX_N = 10_000


@require_GET
def healthz(request):
    return JsonResponse({"status": "ok"})


@require_GET
def readyz(request):
    # Not ready if Redis is down, otherwise we'd accept jobs we can't queue.
    try:
        redis.Redis.from_url(settings.CELERY_BROKER_URL, socket_timeout=1).ping()
    except redis.RedisError as exc:
        return JsonResponse({"status": "unavailable", "error": str(exc)}, status=503)
    return JsonResponse({"status": "ready"})


@require_POST
def create_job(request):
    try:
        n = int(json.loads(request.body or b"{}")["n"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return JsonResponse({"error": 'send JSON like {"n": 30}'}, status=400)
    if not 0 <= n <= MAX_N:
        return JsonResponse({"error": f"n must be between 0 and {MAX_N}"}, status=400)

    result = compute_fib.delay(n)
    JOBS_SUBMITTED.inc()
    return JsonResponse({"id": result.id, "status_url": f"/api/jobs/{result.id}"}, status=202)


@require_GET
def job_status(request, job_id):
    result = AsyncResult(job_id)
    body = {"id": job_id, "state": result.state}
    if result.successful():
        body["result"] = result.result
    elif result.failed():
        body["error"] = str(result.result)
    return JsonResponse(body)
