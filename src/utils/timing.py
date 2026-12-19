import logging
from functools import wraps
from time import perf_counter

logger = logging.getLogger(__name__)


def timer(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            logger.info("%s run time: %.4f s", func.__name__, perf_counter() - start_time)

    return wrapper
