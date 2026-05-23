"""
Error handling utilities for the pipeline
"""

import logging
import traceback
from typing import Dict, Any, Optional, List, Callable
from functools import wraps
from datetime import datetime
import asyncio
from enum import Enum

logger = logging.getLogger(__name__)


class ErrorSeverity(Enum):
    """Error severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class PipelineError(Exception):
    """Base exception for pipeline errors"""

    def __init__(
        self,
        message: str,
        phase: Optional[str] = None,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM
    ):
        super().__init__(message)
        self.message = message
        self.phase = phase
        self.error_code = error_code
        self.details = details or {}
        self.severity = severity
        self.timestamp = datetime.now()


class APIError(PipelineError):
    """API-related errors"""

    def __init__(
        self,
        message: str,
        api_name: str,
        status_code: Optional[int] = None,
        response: Optional[Dict[str, Any]] = None,
        **kwargs
    ):
        super().__init__(message, **kwargs)
        self.api_name = api_name
        self.status_code = status_code
        self.response = response


class ValidationError(PipelineError):
    """Data validation errors"""

    def __init__(
        self,
        message: str,
        field: Optional[str] = None,
        value: Optional[Any] = None,
        **kwargs
    ):
        super().__init__(message, **kwargs)
        self.field = field
        self.value = value


class RetryableError(PipelineError):
    """Errors that can be retried"""

    def __init__(
        self,
        message: str,
        max_retries: int = 3,
        retry_count: int = 0,
        **kwargs
    ):
        super().__init__(message, **kwargs)
        self.max_retries = max_retries
        self.retry_count = retry_count


def handle_error(
    error: Exception,
    phase: Optional[str] = None,
    context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Handle and format errors for logging and reporting

    Args:
        error: The exception that occurred
        phase: The pipeline phase where error occurred
        context: Additional context information

    Returns:
        Formatted error dictionary
    """
    error_dict = {
        "error_type": type(error).__name__,
        "message": str(error),
        "phase": phase,
        "timestamp": datetime.now().isoformat(),
        "context": context or {}
    }

    # Add specific error details
    if isinstance(error, PipelineError):
        error_dict.update({
            "error_code": error.error_code,
            "details": error.details,
            "severity": error.severity.value
        })

    if isinstance(error, APIError):
        error_dict.update({
            "api_name": error.api_name,
            "status_code": error.status_code,
            "response": error.response
        })

    if isinstance(error, ValidationError):
        error_dict.update({
            "field": error.field,
            "value": error.value
        })

    # Log the error
    logger.error(f"Pipeline error in {phase or 'unknown phase'}", extra=error_dict)

    return error_dict


def retry_on_failure(
    max_retries: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,)
):
    """
    Decorator for retrying functions on failure

    Args:
        max_retries: Maximum number of retry attempts
        delay: Initial delay between retries in seconds
        backoff: Multiplier for delay after each retry
        exceptions: Tuple of exceptions to catch and retry on
    """
    def decorator(func: Callable):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay

            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt == max_retries:
                        logger.error(
                            f"Function {func.__name__} failed after {max_retries} retries",
                            extra={"attempt": attempt + 1, "error": str(e)}
                        )
                        raise RetryableError(
                            f"Failed after {max_retries} retries: {str(e)}",
                            max_retries=max_retries,
                            retry_count=attempt,
                            phase=getattr(func, '__self__', None).__class__.__name__
                        ) from e

                    logger.warning(
                        f"Function {func.__name__} failed, retrying...",
                        extra={"attempt": attempt + 1, "delay": current_delay, "error": str(e)}
                    )

                    await asyncio.sleep(current_delay)
                    current_delay *= backoff

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt == max_retries:
                        logger.error(
                            f"Function {func.__name__} failed after {max_retries} retries",
                            extra={"attempt": attempt + 1, "error": str(e)}
                        )
                        raise RetryableError(
                            f"Failed after {max_retries} retries: {str(e)}",
                            max_retries=max_retries,
                            retry_count=attempt
                        ) from e

                    logger.warning(
                        f"Function {func.__name__} failed, retrying...",
                        extra={"attempt": attempt + 1, "delay": current_delay, "error": str(e)}
                    )

                    import time
                    time.sleep(current_delay)
                    current_delay *= backoff

        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper

    return decorator


def safe_execute(
    func: Callable,
    default_return: Any = None,
    log_errors: bool = True
) -> Callable:
    """
    Decorator to safely execute functions with error handling

    Args:
        func: Function to wrap
        default_return: Default return value on error
        log_errors: Whether to log errors
    """
    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            if log_errors:
                logger.error(
                    f"Error in {func.__name__}",
                    extra={"error": str(e), "traceback": traceback.format_exc()}
                )
            return default_return

    @wraps(func)
    def sync_wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            if log_errors:
                logger.error(
                    f"Error in {func.__name__}",
                    extra={"error": str(e), "traceback": traceback.format_exc()}
                )
            return default_return

    return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper


class ErrorCollector:
    """Collects and manages errors during pipeline execution"""

    def __init__(self):
        self.errors: List[Dict[str, Any]] = []
        self.warnings: List[Dict[str, Any]] = []

    def add_error(
        self,
        error: Exception,
        phase: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """Add an error to the collection"""
        error_dict = handle_error(error, phase, context)
        self.errors.append(error_dict)

    def add_warning(
        self,
        message: str,
        phase: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """Add a warning to the collection"""
        warning_dict = {
            "message": message,
            "phase": phase,
            "timestamp": datetime.now().isoformat(),
            "context": context or {}
        }
        self.warnings.append(warning_dict)
        logger.warning(f"Pipeline warning in {phase or 'unknown phase'}", extra=warning_dict)

    def has_errors(self) -> bool:
        """Check if any errors have been collected"""
        return len(self.errors) > 0

    def has_warnings(self) -> bool:
        """Check if any warnings have been collected"""
        return len(self.warnings) > 0

    def get_errors_by_phase(self, phase: str) -> List[Dict[str, Any]]:
        """Get all errors from a specific phase"""
        return [e for e in self.errors if e.get("phase") == phase]

    def get_critical_errors(self) -> List[Dict[str, Any]]:
        """Get all critical errors"""
        return [e for e in self.errors if e.get("severity") == ErrorSeverity.CRITICAL.value]

    def clear(self):
        """Clear all collected errors and warnings"""
        self.errors.clear()
        self.warnings.clear()

    def to_dict(self) -> Dict[str, Any]:
        """Convert collector to dictionary"""
        return {
            "errors": self.errors,
            "warnings": self.warnings,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings)
        }


def create_fallback_response(
    original_error: Exception,
    fallback_data: Any,
    message: str = "Using fallback data due to error"
) -> Dict[str, Any]:
    """
    Create a response with fallback data

    Args:
        original_error: The original error that occurred
        fallback_data: The fallback data to use
        message: Message explaining the fallback

    Returns:
        Response dictionary with fallback data
    """
    return {
        "success": False,
        "error": str(original_error),
        "error_type": type(original_error).__name__,
        "fallback_used": True,
        "fallback_message": message,
        "data": fallback_data,
        "timestamp": datetime.now().isoformat()
    }


def log_pipeline_metrics(
    phase: str,
    duration: float,
    success: bool,
    items_processed: Optional[int] = None,
    additional_metrics: Optional[Dict[str, Any]] = None
):
    """
    Log pipeline execution metrics

    Args:
        phase: Pipeline phase
        duration: Execution duration in seconds
        success: Whether the phase was successful
        items_processed: Number of items processed
        additional_metrics: Additional metrics to log
    """
    metrics = {
        "phase": phase,
        "duration_seconds": duration,
        "success": success,
        "timestamp": datetime.now().isoformat()
    }

    if items_processed is not None:
        metrics["items_processed"] = items_processed
        metrics["items_per_second"] = items_processed / duration if duration > 0 else 0

    if additional_metrics:
        metrics.update(additional_metrics)

    logger.info(f"Pipeline metrics for {phase}", extra=metrics)