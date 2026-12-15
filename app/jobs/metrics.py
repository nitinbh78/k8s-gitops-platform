import logging

import redis
from django.conf import settings
from prometheus_client import REGISTRY, Counter
from prometheus_client.core import GaugeMetricFamily

logger = logging.getLogger(__name__)

JOBS_SUBMITTED = Counter("demo_jobs_submitted", "Jobs accepted by the API and queued for Celery")

_registered = False


class CeleryQueueCollector:
    # Reads the queue length from Redis each time Prometheus scrapes.

    queue = "celery"

    def describe(self):
        # Without this, registering the collector hits Redis at startup.
        yield GaugeMetricFamily("demo_celery_queue_length", "Tasks waiting in the Celery queue")

    def collect(self):
        gauge = GaugeMetricFamily(
            "demo_celery_queue_length", "Tasks waiting in the Celery queue", labels=["queue"]
        )
        try:
            client = redis.Redis.from_url(settings.CELERY_BROKER_URL, socket_timeout=1)
            gauge.add_metric([self.queue], client.llen(self.queue))
        except redis.RedisError as exc:
            logger.warning("could not read queue length: %s", exc)
        yield gauge


def register_collectors():
    global _registered
    if not _registered:
        REGISTRY.register(CeleryQueueCollector())
        _registered = True
