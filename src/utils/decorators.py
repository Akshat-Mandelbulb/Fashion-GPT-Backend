import functools
import inspect
import time

from utils.logger_config import setup_logger

logger = setup_logger()


def time_execution(func):
    """
    Decorator to log the execution time of a function.
    Supports both synchronous and asynchronous functions.
    """
    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                end_time = time.time()
                execution_time = end_time - start_time
                logger.info(
                    f"Function '{func.__name__}' execution time: {execution_time:.4f} seconds"
                )

        return wrapper
    else:

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                end_time = time.time()
                execution_time = end_time - start_time
                logger.info(
                    f"Function '{func.__name__}' execution time: {execution_time:.4f} seconds"
                )

        return wrapper
