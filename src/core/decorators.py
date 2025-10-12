"""Error handling and security decorators."""

import functools
import inspect
import logging
import os
from typing import Callable, Optional, List

from ..exceptions import GitLabError, GitLabAuthenticationError, GitLabNotFoundError

logger = logging.getLogger(__name__)


def _handle_error(e: Exception, func_name: str, error_category: str, log_errors: bool, return_error_dict: bool):
    """Centralized error handling logic."""
    if isinstance(e, GitLabAuthenticationError):
        if log_errors:
            logger.error(f"[{error_category}] Authentication error in {func_name}: {e}")
        return {"error": f"Authentication failed: {e}"} if return_error_dict else None
    elif isinstance(e, GitLabNotFoundError):
        if log_errors:
            logger.warning(f"[{error_category}] Not found in {func_name}: {e}")
        return {"error": f"Resource not found: {e}"} if return_error_dict else None
    elif isinstance(e, GitLabError):
        if log_errors:
            logger.error(f"[{error_category}] GitLab error in {func_name}: {e}")
        return {"error": f"GitLab API error: {e}"} if return_error_dict else None
    else:
        if log_errors:
            logger.exception(f"[{error_category}] Unexpected error in {func_name}: {e}")
        return {"error": f"Unexpected error: {e}"} if return_error_dict else None


def gitlab_error_handler(
        error_category: str = "general",
        return_error_dict: bool = True,
        log_errors: bool = True
):
    """
    Decorator for handling GitLab API errors with categorization.
    
    Args:
        error_category: Category for logging (auth, network, validation, etc.)
        return_error_dict: Whether to return {"error": "message"} on error
        log_errors: Whether to log errors
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                return _handle_error(e, func.__name__, error_category, log_errors, return_error_dict)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                return _handle_error(e, func.__name__, error_category, log_errors, return_error_dict)

        return async_wrapper if inspect.iscoroutinefunction(func) else sync_wrapper

    return decorator


def read_only_protection(operation_type: str = "write"):
    """
    Decorator to enforce read-only mode for write operations.
    
    Args:
        operation_type: Type of operation (write, admin, etc.)
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            #  environment variable to avoid circular imports
            read_only = os.getenv('READ_ONLY_MODE', 'true').lower() == 'true'

            if read_only and operation_type in ["write", "admin", "modify"]:
                logger.warning(f"Blocked {operation_type} operation {func.__name__} due to read-only mode")
                return {"error": f"Operation blocked: Server is in read-only mode"}

            return func(*args, **kwargs)

        return wrapper

    return decorator


def tool_access_control(required_tools: Optional[List[str]] = None):
    """
    Decorator to control tool access based on ENABLED_TOOLS configuration.
    
    Args:
        required_tools: List of tool names that must be enabled
    """

    def decorator(func: Callable) -> Callable:
        def _check_access():
            # Use environment variable to avoid circular imports
            enabled_tools_str = os.getenv('ENABLED_TOOLS', '')
            if not enabled_tools_str.strip():
                return None  # All tools enabled

            enabled_tools = [t.strip() for t in enabled_tools_str.split(',') if t.strip()]
            if required_tools:
                for tool in required_tools:
                    if tool not in enabled_tools:
                        logger.warning(f"Tool {func.__name__} blocked: {tool} not in enabled tools")
                        return {"error": f"Tool access denied: {tool} not enabled"}
            return None

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            error = _check_access()
            if error:
                return error
            return await func(*args, **kwargs)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            error = _check_access()
            if error:
                return error
            return func(*args, **kwargs)

        return async_wrapper if inspect.iscoroutinefunction(func) else sync_wrapper

    return decorator


# decorators for specific error categories
auth_error_handler = functools.partial(gitlab_error_handler, error_category="authentication")
network_error_handler = functools.partial(gitlab_error_handler, error_category="network")
validation_error_handler = functools.partial(gitlab_error_handler, error_category="validation")
api_error_handler = functools.partial(gitlab_error_handler, error_category="api")
