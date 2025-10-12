"""
Dependency injection container using dependency-injector with configuration.

provides a robust dependency injection container for the GitLab MCP Server
using the dependency-injector library. Manages all application dependencies including
configuration, caching, rate limiting, content processing, and GitLab client integration.


Classes:
    Container: Main DI container with all application dependencies
    
Functions:
    setup_container: Factory function to create and configure the container
    get_container_info: Get container information
    validate_container: Validate container configuration

Example:
    >>> container = setup_container()
    >>> gitlab_client = container.gitlab_client()
    >>> settings = container.settings()
"""

import logging
import time
from typing import Dict, Any

from dependency_injector import containers, providers

from .cache import CacheManager
from .config import Settings
from .rate_limiter import RateLimiter
from ..gitlab_client import GitLabClient
from ..preprocessing.pipeline import create_default_pipeline

logger = logging.getLogger(__name__)


class Container(containers.DeclarativeContainer):
    """
    Main dependency injection container for GitLab MCP Server.
    
    This container manages all application dependencies using the dependency-injector
    library. It provides singleton instances of core components including configuration,
    caching, rate limiting, content processing, and GitLab client integration.

    Providers:
        config: Configuration provider for runtime configuration
        settings: Application settings with environment variable loading
        cache_manager: Caching system for API responses
        rate_limiter: Rate limiting for API calls
        content_pipeline: Content preprocessing pipeline
        gitlab_client: Enhanced GitLab API client
        
    Example:
        >>> container = Container()
        >>> gitlab_client = container.gitlab_client()
        >>> settings = container.settings()
    """

    # Configuration provider for runtime configuration
    config = providers.Configuration()

    # Settings provider - loads from environment automatically with validation
    settings = providers.Singleton(
        Settings,
    )

    # Cache manager with configurable TTL and error handling
    cache_manager = providers.Singleton(
        CacheManager,
        ttl=settings.provided.cache_ttl
    )

    # Rate limiter with configurable limits and window
    rate_limiter = providers.Singleton(
        RateLimiter,
        requests_per_window=settings.provided.rate_limit_requests,
        window_seconds=settings.provided.rate_limit_window
    )

    # Content processing pipeline with default processors
    content_pipeline = providers.Singleton(
        create_default_pipeline
    )

    gitlab_client = providers.Singleton(
        GitLabClient,
        url=settings.provided.gitlab_url,
        token=providers.Callable(lambda s: s.get_gitlab_token(), settings),
        timeout=settings.provided.gitlab_timeout,
        ssl_verify=settings.provided.gitlab_ssl_verify,
        rate_limiter=rate_limiter,
        cache_manager=cache_manager,
        content_pipeline=content_pipeline
    )


def setup_container() -> Container:
    """
    Setup and configure the DI container with validation.
    
    This function creates and configures the dependency injection container,
    validates all dependencies, and ensures proper initialization. It provides
    error handling and logging for troubleshooting.
    
    Returns:
        Container: Configured and validated DI container
        
    Raises:
        RuntimeError: If container setup fails
        ValueError: If configuration is invalid
        
    Example:
        >>> container = setup_container()
        >>> # Container is ready for use with all dependencies configured
    """
    try:
        start_time = time.time()
        logger.debug("Setting up dependency injection container")

        # Create container instance
        container = Container()

        # Validate container configuration
        validation_result = validate_container(container)
        if not validation_result['valid']:
            error_msg = f"Container validation failed: {validation_result['errors']}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

        setup_time = time.time() - start_time
        logger.info(f"DI container setup completed successfully in {setup_time:.3f}s")

        # Log container information for debugging
        container_info = get_container_info(container)
        logger.debug(f"Container configured with {container_info['provider_count']} providers")

        return container

    except Exception as e:
        logger.error(f"Failed to setup DI container: {e}")
        raise RuntimeError(f"Container setup failed: {str(e)}")


def validate_container(container: Container) -> Dict[str, Any]:
    """
    Validate container configuration and dependencies.
    
    This function performs validation of the container configuration
    including provider validation, dependency checking, and configuration verification.
    
    Args:
        container (Container): Container instance to validate
        
    Returns:
        Dict[str, Any]: Validation result with status and details
        
    Example:
        >>> container = Container()
        >>> result = validate_container(container)
        >>> if result['valid']:
        ...     print("Container is valid")
    """
    try:
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'provider_count': 0,
            'validated_at': time.time()
        }

        # Skip type checking and focus on provider validation
        logger.debug("Validating container providers...")

        # Validate core providers exist
        required_providers = [
            'settings', 'cache_manager', 'rate_limiter',
            'content_pipeline', 'gitlab_client'
        ]

        provider_count = 0
        for provider_name in required_providers:
            try:
                if hasattr(container, provider_name):
                    provider = getattr(container, provider_name)
                    if provider is not None:
                        provider_count += 1
                    else:
                        validation_result['warnings'].append(f"Provider {provider_name} is None")
                else:
                    validation_result['errors'].append(f"Missing required provider: {provider_name}")
                    validation_result['valid'] = False
            except Exception as e:
                validation_result['errors'].append(f"Error validating provider {provider_name}: {str(e)}")
                validation_result['valid'] = False

        validation_result['provider_count'] = provider_count

        # Validate environment variables are accessible
        try:
            # Test settings provider
            settings = container.settings()
            if not settings:
                validation_result['errors'].append("Settings provider returned None")
                validation_result['valid'] = False
        except Exception as e:
            validation_result['errors'].append(f"Settings validation failed: {str(e)}")
            validation_result['valid'] = False

        return validation_result

    except Exception as e:
        logger.error(f"Container validation failed: {e}")
        return {
            'valid': False,
            'errors': [f"Validation error: {str(e)}"],
            'warnings': [],
            'provider_count': 0,
            'validated_at': time.time()
        }


def get_container_info(container: Container) -> Dict[str, Any]:
    """
    Get information about the container configuration.
    
    This function provides detailed information about the container including
    provider status, configuration details, and health information for
    monitoring and debugging purposes.
    
    Args:
        container (Container): Container instance to analyze
        
    Returns:
        Dict[str, Any]: Comprehensive container information
        
    Example:
        >>> container = setup_container()
        >>> info = get_container_info(container)
        >>> print(f"Providers: {info['provider_count']}")
    """
    try:
        info = {
            'container_type': type(container).__name__,
            'provider_count': 0,
            'providers': {},
            'configuration': {},
            'health': {
                'status': 'unknown',
                'errors': [],
                'warnings': []
            },
            'created_at': time.time()
        }

        # Analyze providers
        provider_names = [
            'config', 'settings', 'cache_manager', 'rate_limiter',
            'content_pipeline', 'gitlab_client'
        ]

        for provider_name in provider_names:
            try:
                if hasattr(container, provider_name):
                    provider = getattr(container, provider_name)
                    info['providers'][provider_name] = {
                        'exists': True,
                        'type': type(provider).__name__,
                        'is_singleton': 'Singleton' in type(provider).__name__
                    }
                    info['provider_count'] += 1
                else:
                    info['providers'][provider_name] = {
                        'exists': False,
                        'type': None,
                        'is_singleton': False
                    }
            except Exception as e:
                info['providers'][provider_name] = {
                    'exists': False,
                    'error': str(e),
                    'type': None,
                    'is_singleton': False
                }
                info['health']['errors'].append(f"Provider {provider_name}: {str(e)}")

        # Get configuration information (safe - no sensitive data)
        try:
            settings = container.settings()
            if settings:
                config_summary = settings.get_profile_config()
                info['configuration'] = {
                    'environment': config_summary.get('environment', 'unknown'),
                    'read_only_mode': config_summary.get('read_only_mode', True),
                    'cache_enabled': config_summary.get('cache_enabled', False),
                    'rate_limiting_enabled': config_summary.get('rate_limiting_enabled', False)
                }
        except Exception as e:
            info['health']['errors'].append(f"Configuration error: {str(e)}")

        # Determine overall health status
        if info['health']['errors']:
            info['health']['status'] = 'error'
        elif info['health']['warnings']:
            info['health']['status'] = 'warning'
        else:
            info['health']['status'] = 'healthy'

        return info

    except Exception as e:
        logger.error(f"Error getting container info: {e}")
        return {
            'container_type': 'unknown',
            'provider_count': 0,
            'providers': {},
            'configuration': {},
            'health': {
                'status': 'error',
                'errors': [str(e)],
                'warnings': []
            },
            'created_at': time.time(),
            'error': 'Failed to get container information'
        }


def reset_container_cache(container: Container) -> Dict[str, Any]:
    """
    Reset all caches in the container for testing purposes.
    
    Args:
        container (Container): Container instance to reset
        
    Returns:
        Dict[str, Any]: Reset operation result
    """
    try:
        result = {
            'success': True,
            'operations': [],
            'errors': []
        }

        # Reset cache manager if available
        try:
            cache_manager = container.cache_manager()
            if cache_manager and hasattr(cache_manager, 'clear'):
                cache_manager.clear()
                result['operations'].append('cache_manager_cleared')
        except Exception as e:
            result['errors'].append(f"Cache manager reset failed: {str(e)}")

        # Reset rate limiter if available
        try:
            rate_limiter = container.rate_limiter()
            if rate_limiter and hasattr(rate_limiter, 'reset'):
                rate_limiter.reset()
                result['operations'].append('rate_limiter_reset')
        except Exception as e:
            result['errors'].append(f"Rate limiter reset failed: {str(e)}")

        # Reset GitLab client stats if available
        try:
            gitlab_client = container.gitlab_client()
            if gitlab_client and hasattr(gitlab_client, 'reset_stats'):
                gitlab_client.reset_stats()
                result['operations'].append('gitlab_client_stats_reset')
        except Exception as e:
            result['errors'].append(f"GitLab client reset failed: {str(e)}")

        if result['errors']:
            result['success'] = False

        logger.info(f"Container cache reset completed: {len(result['operations'])} operations")
        return result

    except Exception as e:
        logger.error(f"Container cache reset failed: {e}")
        return {
            'success': False,
            'operations': [],
            'errors': [str(e)]
        }
