from celery import shared_task


def fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


@shared_task(name="jobs.compute_fib")
def compute_fib(n: int) -> str:
    # str because big results overflow JSON numbers
    return str(fib(n))
