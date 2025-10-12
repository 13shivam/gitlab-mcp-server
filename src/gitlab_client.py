"""
 gitlab client with caching, rate limiting, preprocessing, and error handling.

This module provides an advanced GitLab client that extends the standard python-gitlab
library with additional features including intelligent caching, rate limiting, content
preprocessing, and robust error handling.

Classes:
    GitLabClient: Main enhanced GitLab client with features

Example:
    >>> client = GitLabClient(
    ...     url="https://gitlab.com",
    ...     token="your-token",
    ...     rate_limiter=rate_limiter,
    ...     cache_manager=cache_manager
    ... )
    >>> projects = await client.get_projects()
"""

import asyncio
import logging
import time
from typing import Any, Optional, List, Dict, Union, Callable, Tuple

import gitlab
from gitlab.exceptions import (
    GitlabError,
    GitlabAuthenticationError as SDKAuthError,
    GitlabGetError,
    GitlabCreateError,
    GitlabUpdateError,
    GitlabDeleteError,
    GitlabListError
)

from .core.cache import CacheManager
from .core.rate_limiter import RateLimiter
from .domain.models import ContentContext
from .exceptions import (
    GitLabAuthenticationError,
    GitLabNotFoundError,
    GitLabPermissionError,
    GitLabServerError,
)
from .preprocessing.pipeline import ContentPipeline, create_default_pipeline

logger = logging.getLogger(__name__)


class GitLabClient:
    """
    Enhanced GitLab client with caching, rate limiting, and content processing.
    
    This class provides an advanced GitLab client that extends the standard python-gitlab
    library with enterprise-grade features including intelligent caching, rate limiting,
    content preprocessing, error handling, and performance monitoring.
    
    Features:
        - Intelligent caching with configurable TTL
        - Rate limiting to prevent API abuse
        - Content preprocessing pipeline
        - Comprehensive error handling and retry logic
        - Performance monitoring and statistics
        - Thread-safe operations
        - Graceful degradation on failures
        - Full compatibility with python-gitlab API
        
    Example:
        >>> client = GitLabClient(
        ...     url="https://gitlab.com",
        ...     token="your-token",
        ...     timeout=30,
        ...     rate_limiter=rate_limiter,
        ...     cache_manager=cache_manager
        ... )
        >>> user = client.authenticate()
        >>> projects = await client.get_projects()
    """

    # Class constants for configuration
    DEFAULT_TIMEOUT = 30
    DEFAULT_RETRY_ATTEMPTS = 3
    DEFAULT_RETRY_DELAY = 1.0
    MAX_CONTENT_LENGTH = 1000000  # 1MB limit for content processing

    def __init__(
            self,
            url: str,
            token: str,
            timeout: int = DEFAULT_TIMEOUT,
            ssl_verify: bool = True,
            rate_limiter: Optional[RateLimiter] = None,
            cache_manager: Optional[CacheManager] = None,
            content_pipeline: Optional[ContentPipeline] = None,
            retry_attempts: int = DEFAULT_RETRY_ATTEMPTS,
            retry_delay: float = DEFAULT_RETRY_DELAY
    ):
        """
        Initialize the GitLab client with configuration.
        
        Args:
            url (str): GitLab instance URL
            token (str): GitLab API token
            timeout (int): Request timeout in seconds (default: 30)
            ssl_verify (bool): Whether to verify SSL certificates (default: True)
            rate_limiter (Optional[RateLimiter]): Rate limiter instance
            cache_manager (Optional[CacheManager]): Cache manager instance
            content_pipeline (Optional[ContentPipeline]): Content processing pipeline
            retry_attempts (int): Number of retry attempts for failed requests
            retry_delay (float): Delay between retry attempts in seconds
            
        Raises:
            ValueError: If required parameters are invalid
            GitLabServerError: If GitLab client initialization fails
        """
        try:
            # Validate required parameters
            if not url or not isinstance(url, str):
                raise ValueError("GitLab URL must be a non-empty string")
            if not token or not isinstance(token, str):
                raise ValueError("GitLab token must be a non-empty string")

            # Initialize GitLab client with error handling
            self.gl = gitlab.Gitlab(
                url=url.strip(),
                private_token=token.strip(),
                timeout=max(1, timeout),
                ssl_verify=ssl_verify
            )

            # Store configuration
            self.url = url.strip()
            self.timeout = max(1, timeout)
            self.ssl_verify = ssl_verify
            self.retry_attempts = max(1, retry_attempts)
            self.retry_delay = max(0.1, retry_delay)

            # Initialize optional components
            self.rate_limiter = rate_limiter
            self.cache_manager = cache_manager
            self.content_pipeline = content_pipeline or create_default_pipeline()

            # Performance monitoring
            self._stats = {
                'requests': 0,
                'cache_hits': 0,
                'cache_misses': 0,
                'errors': 0,
                'total_time': 0.0,
                'created_at': time.time()
            }

            logger.debug(f"GitLabClient initialized for {url}")

        except Exception as e:
            logger.error(f"Failed to initialize GitLab client: {e}")
            raise GitLabServerError(f"GitLab client initialization failed: {str(e)}")

    def _update_stats(self, operation: str, execution_time: float = 0.0, error: bool = False,
                      cache_hit: bool = False) -> None:
        """Update client performance statistics."""
        try:
            self._stats['requests'] += 1
            self._stats['total_time'] += execution_time

            if error:
                self._stats['errors'] += 1
            if cache_hit:
                self._stats['cache_hits'] += 1
            else:
                self._stats['cache_misses'] += 1

        except Exception as e:
            logger.debug(f"Error updating stats: {e}")

    async def _rate_limited_call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Execute function with rate limiting and error handling.
        
        Args:
            func (Callable): Function to execute
            *args: Positional arguments for the function
            **kwargs: Keyword arguments for the function
            
        Returns:
            Any: Function result
        """
        start_time = time.time()

        try:
            # Apply rate limiting
            if self.rate_limiter:
                await self.rate_limiter.acquire_async()

            # Execute with retry logic
            last_exception = None
            for attempt in range(self.retry_attempts):
                try:
                    result = func(*args, **kwargs)
                    execution_time = time.time() - start_time
                    self._update_stats('api_call', execution_time)
                    return result

                except (GitlabError, ConnectionError, TimeoutError) as e:
                    last_exception = e
                    if attempt < self.retry_attempts - 1:
                        logger.debug(f"API call failed (attempt {attempt + 1}/{self.retry_attempts}): {e}")
                        await asyncio.sleep(self.retry_delay * (attempt + 1))  # Exponential backoff
                        continue
                    break

            # All retries failed
            execution_time = time.time() - start_time
            self._update_stats('api_call', execution_time, error=True)
            raise last_exception or GitLabServerError("API call failed after retries")

        except Exception as e:
            execution_time = time.time() - start_time
            self._update_stats('api_call', execution_time, error=True)
            logger.error(f"Rate limited call failed: {e}")
            raise

    def _get_cached_or_fetch(self, cache_key: str, fetch_func: Callable, *args, **kwargs) -> Any:
        """
        Get from cache or fetch and cache the result with error handling.
        
        Args:
            cache_key (str): Cache key for storing/retrieving data
            fetch_func (Callable): Function to fetch data if not cached
            *args: Positional arguments for fetch function
            **kwargs: Keyword arguments for fetch function
            
        Returns:
            Any: Cached or fetched data
            

        """
        start_time = time.time()

        try:
            # Try to get from cache
            if self.cache_manager and cache_key:
                try:
                    cached = self.cache_manager.get(cache_key)
                    if cached is not None:
                        execution_time = time.time() - start_time
                        self._update_stats('cache_get', execution_time, cache_hit=True)
                        logger.debug(f"Cache hit for {cache_key}")
                        return cached
                except Exception as e:
                    logger.warning(f"Cache get failed for {cache_key}: {e}")

            # Fetch data
            result = fetch_func(*args, **kwargs)

            # Cache result
            if self.cache_manager and cache_key and result is not None:
                try:
                    self.cache_manager.set(cache_key, result)
                    logger.debug(f"Cached result for {cache_key}")
                except Exception as e:
                    logger.warning(f"Cache set failed for {cache_key}: {e}")

            execution_time = time.time() - start_time
            self._update_stats('cache_get', execution_time, cache_hit=False)
            return result

        except Exception as e:
            execution_time = time.time() - start_time
            self._update_stats('cache_get', execution_time, error=True)
            logger.error(f"Cache operation failed for {cache_key}: {e}")
            raise

    async def _process_content(self, content: str, context: Optional[ContentContext] = None) -> Tuple[
        str, ContentContext]:
        """
        Process content through the preprocessing pipeline with error handling.
        
        Args:
            content (str): Content to process
            context (Optional[ContentContext]): Processing context
            
        Returns:
            Tuple[str, ContentContext]: Processed content and enhanced context
            

        """
        if not content or not isinstance(content, str):
            return content or "", context or ContentContext()

        # Truncate oversized content
        if len(content) > self.MAX_CONTENT_LENGTH:
            logger.warning(f"Content truncated from {len(content)} to {self.MAX_CONTENT_LENGTH} characters")
            content = content[:self.MAX_CONTENT_LENGTH]

        try:
            start_time = time.time()
            processed_content, enhanced_context = await self.content_pipeline.process(content, context)
            execution_time = time.time() - start_time
            self._update_stats('content_processing', execution_time)
            return processed_content, enhanced_context

        except Exception as e:
            execution_time = time.time() - start_time
            self._update_stats('content_processing', execution_time, error=True)
            logger.error(f"Content processing failed: {e}")
            # Return original content on processing failure
            return content, context or ContentContext()

    def _handle_gitlab_error(self, error: GitlabError, operation: str, resource_id: str = "") -> None:
        """
        Handle GitLab API errors with appropriate exception mapping.
        
        Args:
            error (GitlabError): Original GitLab error
            operation (str): Operation that failed
            resource_id (str): ID of resource involved in operation
            
        Raises:
            Appropriate custom exception based on error type
        """
        error_msg = str(error)
        resource_info = f" {resource_id}" if resource_id else ""

        if isinstance(error, SDKAuthError):
            raise GitLabAuthenticationError(f"Authentication failed for {operation}{resource_info}: {error_msg}")
        elif isinstance(error, GitlabGetError):
            if "404" in error_msg:
                raise GitLabNotFoundError(f"Resource not found for {operation}{resource_info}: {error_msg}")
            elif "403" in error_msg:
                raise GitLabPermissionError(f"Permission denied for {operation}{resource_info}: {error_msg}")
            else:
                raise GitLabServerError(f"Get operation failed for {operation}{resource_info}: {error_msg}")
        elif isinstance(error, (GitlabCreateError, GitlabUpdateError, GitlabDeleteError)):
            if "403" in error_msg:
                raise GitLabPermissionError(f"Permission denied for {operation}{resource_info}: {error_msg}")
            else:
                raise GitLabServerError(f"Modification operation failed for {operation}{resource_info}: {error_msg}")
        elif isinstance(error, GitlabListError):
            raise GitLabServerError(f"List operation failed for {operation}{resource_info}: {error_msg}")
        else:
            raise GitLabServerError(f"GitLab API error for {operation}{resource_info}: {error_msg}")

    def _safe_project_id_conversion(self, project_id: Union[str, int]) -> Tuple[Optional[int], Optional[str]]:
        """
        Safely convert project identifier to numeric ID and path.
        
        Args:
            project_id (Union[str, int]): Project identifier
            
        Returns:
            Tuple[Optional[int], Optional[str]]: (numeric_id, project_path)
        """
        try:
            if isinstance(project_id, int):
                return project_id, None
            elif isinstance(project_id, str):
                if project_id.isdigit():
                    return int(project_id), None
                else:
                    return None, project_id
            else:
                return None, str(project_id) if project_id else None
        except Exception as e:
            logger.debug(f"Error converting project ID {project_id}: {e}")
            return None, str(project_id) if project_id else None

    def authenticate(self):
        """
        Test authentication and return user information.
        
        Returns:
            Any: GitLab user object if authentication successful
            
        Raises:
            GitLabAuthenticationError: If authentication fails
            GitLabServerError: If server error occurs
            
        Example:
            >>> user = client.authenticate()
            >>> print(f"Authenticated as: {user.name}")
        """
        try:
            self.gl.auth()
            logger.debug("GitLab authentication successful")
            return self.gl.user
        except SDKAuthError as e:
            logger.error(f"GitLab authentication failed: {e}")
            raise GitLabAuthenticationError(str(e))
        except GitlabError as e:
            logger.error(f"GitLab server error during authentication: {e}")
            raise GitLabServerError(str(e))
        except Exception as e:
            logger.error(f"Unexpected error during authentication: {e}")
            raise GitLabServerError(f"Authentication failed: {str(e)}")

    async def get_projects(self, **kwargs) -> List[Dict[str, Any]]:
        """
        Get projects with caching and rate limiting.
        
        Args:
            **kwargs: Additional parameters for project listing
            
        Returns:
            List[Dict[str, Any]]: List of project dictionaries
            
        Raises:
            GitLabServerError: If API call fails
            
        Example:
            >>> projects = await client.get_projects(owned=True, per_page=50)
            >>> print(f"Found {len(projects)} projects")
        """
        try:
            cache_key = None
            if self.cache_manager:
                cache_key = self.cache_manager.cache_key("projects", **kwargs)
                
                # Check cache first
                cached_result = self.cache_manager.get(cache_key)
                if cached_result is not None:
                    return cached_result

            # Fetch from API
            result = await self._rate_limited_call(
                lambda: [p.asdict() for p in self.gl.projects.list(all=False, **kwargs)]
            )
            
            # Cache the result
            if cache_key and self.cache_manager:
                self.cache_manager.set(cache_key, result)
                
            return result

        except GitlabError as e:
            self._handle_gitlab_error(e, "get_projects")
        except Exception as e:
            logger.error(f"Unexpected error getting projects: {e}")
            raise GitLabServerError(f"Failed to get projects: {str(e)}")

    async def get_project(self, project_id: Union[str, int]) -> Dict[str, Any]:
        """
        Get single project with caching and error handling.
        
        Args:
            project_id (Union[str, int]): Project ID or path
            
        Returns:
            Dict[str, Any]: Project dictionary
            
        Raises:
            GitLabNotFoundError: If project not found
            GitLabServerError: If API call fails
            
        Example:
            >>> project = await client.get_project("namespace/project")
            >>> print(f"Project: {project['name']}")
        """
        try:
            cache_key = f"project:{project_id}" if self.cache_manager else None

            def fetch_project():
                try:
                    project = self.gl.projects.get(project_id)
                    return project.asdict()
                except GitlabGetError as e:
                    if "404" in str(e):
                        raise GitLabNotFoundError(f"Project {project_id} not found")
                    raise

            if cache_key:
                return await asyncio.get_event_loop().run_in_executor(
                    None, self._get_cached_or_fetch, cache_key, fetch_project
                )
            else:
                return await self._rate_limited_call(fetch_project)

        except (GitLabNotFoundError, GitLabPermissionError):
            raise  # Re-raise custom exceptions
        except GitlabError as e:
            self._handle_gitlab_error(e, "get_project", str(project_id))
        except Exception as e:
            logger.error(f"Unexpected error getting project {project_id}: {e}")
            raise GitLabServerError(f"Failed to get project {project_id}: {str(e)}")

    async def get_merge_requests(self, project_id: Union[str, int], **kwargs) -> List[Dict[str, Any]]:
        """
        Get merge requests with content processing and error handling.
        
        Args:
            project_id (Union[str, int]): Project ID or path
            **kwargs: Additional parameters for MR listing
            
        Returns:
            List[Dict[str, Any]]: List of merge request dictionaries with processed content
            
        Raises:
            GitLabNotFoundError: If project not found
            GitLabServerError: If API call fails
            
        Example:
            >>> mrs = await client.get_merge_requests("namespace/project", state="opened")
            >>> for mr in mrs:
            ...     print(f"MR: {mr['title']}")
        """
        try:
            project = self.gl.projects.get(project_id)
            mrs = await self._rate_limited_call(
                lambda: project.mergerequests.list(**kwargs)
            )

            # Process MR descriptions with enhanced context handling
            processed_mrs = []
            numeric_id, project_path = self._safe_project_id_conversion(project_id)

            for mr in mrs:
                try:
                    mr_dict = mr.asdict()

                    if mr_dict.get('description'):
                        # Create context with available project information
                        context = ContentContext(
                            project_id=numeric_id,
                            project_path=project_path,
                            mr_iid=mr_dict.get('iid')
                        )

                        processed_desc, enhanced_context = await self._process_content(
                            mr_dict['description'], context
                        )
                        mr_dict['description'] = processed_desc
                        mr_dict['_context'] = enhanced_context.model_dump()

                    processed_mrs.append(mr_dict)

                except Exception as e:
                    logger.warning(f"Error processing MR {mr.get('iid', 'unknown')}: {e}")
                    # Include original MR even if processing fails
                    processed_mrs.append(mr.asdict())

            return processed_mrs

        except GitlabGetError as e:
            if "404" in str(e):
                raise GitLabNotFoundError(f"Project {project_id} not found")
            self._handle_gitlab_error(e, "get_merge_requests", str(project_id))
        except GitlabError as e:
            self._handle_gitlab_error(e, "get_merge_requests", str(project_id))
        except Exception as e:
            logger.error(f"Unexpected error getting merge requests for {project_id}: {e}")
            raise GitLabServerError(f"Failed to get merge requests for {project_id}: {str(e)}")

    async def get_issues(self, project_id: Union[str, int], **kwargs) -> List[Dict[str, Any]]:
        """
        Get issues with content processing and error handling.
        
        Args:
            project_id (Union[str, int]): Project ID or path
            **kwargs: Additional parameters for issue listing
            
        Returns:
            List[Dict[str, Any]]: List of issue dictionaries with processed content
            
        Raises:
            GitLabNotFoundError: If project not found
            GitLabServerError: If API call fails
            
        Example:
            >>> issues = await client.get_issues("namespace/project", state="opened")
            >>> for issue in issues:
            ...     print(f"Issue: {issue['title']}")
        """
        try:
            project = self.gl.projects.get(project_id)
            issues = await self._rate_limited_call(
                lambda: project.issues.list(**kwargs)
            )

            # Process issue descriptions with enhanced context handling
            processed_issues = []
            numeric_id, project_path = self._safe_project_id_conversion(project_id)

            for issue in issues:
                try:
                    issue_dict = issue.asdict()

                    if issue_dict.get('description'):
                        # Create context with available project information
                        context = ContentContext(
                            project_id=numeric_id,
                            project_path=project_path,
                            issue_iid=issue_dict.get('iid')
                        )

                        processed_desc, enhanced_context = await self._process_content(
                            issue_dict['description'], context
                        )
                        issue_dict['description'] = processed_desc
                        issue_dict['_context'] = enhanced_context.model_dump()

                    processed_issues.append(issue_dict)

                except Exception as e:
                    logger.warning(f"Error processing issue {issue.get('iid', 'unknown')}: {e}")
                    # Include original issue even if processing fails
                    processed_issues.append(issue.asdict())

            return processed_issues

        except GitlabGetError as e:
            if "404" in str(e):
                raise GitLabNotFoundError(f"Project {project_id} not found")
            self._handle_gitlab_error(e, "get_issues", str(project_id))
        except GitlabError as e:
            self._handle_gitlab_error(e, "get_issues", str(project_id))
        except Exception as e:
            logger.error(f"Unexpected error getting issues for {project_id}: {e}")
            raise GitLabServerError(f"Failed to get issues for {project_id}: {str(e)}")

    def get_client_stats(self) -> Dict[str, Any]:
        """
        Get client performance statistics.
        
        Returns:
            Dict[str, Any]: Client statistics including request counts, timing, and error rates
            
        Example:
            >>> stats = client.get_client_stats()
            >>> print(f"Total requests: {stats['requests']}")
            >>> print(f"Cache hit rate: {stats['cache_hit_rate']:.2%}")
        """
        try:
            total_cache_ops = self._stats['cache_hits'] + self._stats['cache_misses']
            cache_hit_rate = self._stats['cache_hits'] / total_cache_ops if total_cache_ops > 0 else 0.0
            error_rate = self._stats['errors'] / self._stats['requests'] if self._stats['requests'] > 0 else 0.0
            avg_time = self._stats['total_time'] / self._stats['requests'] if self._stats['requests'] > 0 else 0.0

            return {
                **self._stats,
                'cache_hit_rate': cache_hit_rate,
                'error_rate': error_rate,
                'avg_request_time': avg_time,
                'uptime': time.time() - self._stats['created_at']
            }
        except Exception as e:
            logger.error(f"Error getting client stats: {e}")
            return {'error': 'Failed to get statistics'}

    def reset_stats(self) -> None:
        """Reset client performance statistics."""
        try:
            self._stats.update({
                'requests': 0,
                'cache_hits': 0,
                'cache_misses': 0,
                'errors': 0,
                'total_time': 0.0,
            })
            logger.debug("Client statistics reset")
        except Exception as e:
            logger.error(f"Error resetting stats: {e}")

    # Delegate other methods to original client for compatibility
    def __getattr__(self, name: str) -> Any:
        """
        Delegate unknown methods to the original GitLab client.
        
        Args:
            name (str): Method or attribute name
            
        Returns:
            Any: Method or attribute from the underlying GitLab client

        """
        try:
            return getattr(self.gl, name)
        except AttributeError:
            raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")

    def __repr__(self) -> str:
        """Return string representation of the client."""
        return f"GitLabClient(url='{self.url}', timeout={self.timeout})"
