"""
tool registration system with metadata, filtering, and  management.

provides a robust tool registration system for MCP (Model Context Protocol) tools with advanced metadata management, filtering capabilities, and performance monitoring.


Classes:
    ToolMetadata: Comprehensive metadata container for MCP tools
    ToolRegistry: Main registry for managing tools with features
    
Functions:
    gitlab_tool: Decorator for registering GitLab MCP tools
    configure_tools_from_env: Environment-based tool configuration

Example:
    >>> @gitlab_tool(
    ...     name="my_tool",
    ...     category="projects", 
    ...     description="My custom tool"
    ... )
    ... async def my_tool_function():
    ...     return {"result": "success"}
"""

import inspect
import logging
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from functools import wraps
from typing import Any, Callable, Dict, List, Optional, Set

logger = logging.getLogger(__name__)


@dataclass
class ToolMetadata:
    """
    Comprehensive metadata container for MCP tools.
    
    This class encapsulates all metadata associated with an MCP tool including
    identification, categorization, permissions, and usage information. It provides
    validation and normalization of metadata fields.
    
    Attributes:
        name (str): Unique tool identifier
        category (str): Tool category for organization
        description (str): Human-readable tool description
        examples (List[str]): Usage examples for documentation
        keywords (List[str]): Search keywords for tool discovery
        requires_auth (bool): Whether tool requires authentication
        read_only (bool): Whether tool only reads data (no modifications)
        gitlab_permissions (List[str]): Required GitLab permissions
        version (str): Tool version for compatibility tracking
        deprecated (bool): Whether tool is deprecated
        experimental (bool): Whether tool is experimental/beta
        
    Example:
        >>> metadata = ToolMetadata(
        ...     name="get_project",
        ...     category="projects",
        ...     description="Get project information",
        ...     examples=["Get project by ID: project_id='123'"],
        ...     keywords=["project", "info", "details"]
        ... )
    """
    name: str
    category: str
    description: str
    examples: List[str] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    requires_auth: bool = True
    read_only: bool = True
    gitlab_permissions: List[str] = field(default_factory=list)
    version: str = "0.1.0"
    deprecated: bool = False
    experimental: bool = False

    def __post_init__(self):
        """
        Post-initialization validation and normalization.
        
        Validates and normalizes metadata fields to ensure consistency
        and proper formatting. Handles legacy compatibility.
        """
        try:
            # Validate required fields
            if not self.name or not isinstance(self.name, str):
                raise ValueError("Tool name must be a non-empty string")
            if not self.category or not isinstance(self.category, str):
                raise ValueError("Tool category must be a non-empty string")
            if not self.description or not isinstance(self.description, str):
                raise ValueError("Tool description must be a non-empty string")

            # Normalize string fields
            self.name = self.name.strip()
            self.category = self.category.strip().lower()
            self.description = self.description.strip()

            # Ensure lists are properly initialized
            if self.examples is None:
                self.examples = []
            if self.keywords is None:
                self.keywords = []
            if self.gitlab_permissions is None:
                self.gitlab_permissions = []

            # Normalize list fields
            self.examples = [ex.strip() for ex in self.examples if ex and ex.strip()]
            self.keywords = [kw.strip().lower() for kw in self.keywords if kw and kw.strip()]
            self.gitlab_permissions = [perm.strip() for perm in self.gitlab_permissions if perm and perm.strip()]

            # Remove duplicates while preserving order
            self.keywords = list(dict.fromkeys(self.keywords))
            self.gitlab_permissions = list(dict.fromkeys(self.gitlab_permissions))

        except Exception as e:
            logger.error(f"Error in ToolMetadata post-init for {getattr(self, 'name', 'unknown')}: {e}")
            # Set safe defaults on error
            if not hasattr(self, 'examples') or self.examples is None:
                self.examples = []
            if not hasattr(self, 'keywords') or self.keywords is None:
                self.keywords = []
            if not hasattr(self, 'gitlab_permissions') or self.gitlab_permissions is None:
                self.gitlab_permissions = []

    def matches_query(self, query: str) -> bool:
        """
        Check if this tool matches a search query.
        
        Args:
            query (str): Search query to match against
            
        Returns:
            bool: True if tool matches the query, False otherwise
        """
        if not query or not isinstance(query, str):
            return False

        try:
            query_lower = query.lower().strip()
            if not query_lower:
                return False

            # Search in name, description, keywords, and category
            return (
                    query_lower in self.name.lower() or
                    query_lower in self.description.lower() or
                    query_lower in self.category.lower() or
                    any(query_lower in keyword for keyword in self.keywords) or
                    any(query_lower in example.lower() for example in self.examples)
            )
        except Exception as e:
            logger.debug(f"Error matching query '{query}' for tool {self.name}: {e}")
            return False

    def is_available(self) -> bool:
        """
        Check if tool is available for use.
        
        Returns:
            bool: True if tool is available (not deprecated), False otherwise
        """
        return not self.deprecated

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert metadata to dictionary representation.
        
        Returns:
            Dict[str, Any]: Dictionary representation of metadata
        """
        try:
            return {
                'name': self.name,
                'category': self.category,
                'description': self.description,
                'examples': self.examples.copy(),
                'keywords': self.keywords.copy(),
                'requires_auth': self.requires_auth,
                'read_only': self.read_only,
                'gitlab_permissions': self.gitlab_permissions.copy(),
                'version': self.version,
                'deprecated': self.deprecated,
                'experimental': self.experimental,
            }
        except Exception as e:
            logger.error(f"Error converting metadata to dict for {self.name}: {e}")
            return {'name': self.name, 'error': 'Failed to serialize metadata'}


class ToolRegistry:
    """
    Advanced registry for managing MCP tools with features.
    
    This class provides a thread-safe, high-performance registry for MCP tools
    with features including metadata management, filtering, performance
    monitoring, and security controls. It supports both synchronous and
    asynchronous tools with error handling.
    
    Features:
        - Thread-safe tool registration and access
        - Advanced filtering and search capabilities
        - Performance monitoring and statistics
        - Security and permission management
        - Category-based organization
        - Deprecation and versioning support
        - Comprehensive error handling and logging
        
    Example:
        >>> registry = ToolRegistry()
        >>> @registry.register_tool(metadata)
        ... async def my_tool():
        ...     return {"result": "success"}
    """

    def __init__(self):
        """
        Initialize the tool registry with thread-safe data structures.
        
        Sets up all internal data structures for tool management including
        metadata storage, function references, statistics tracking, and
        configuration management.
        """
        # Core data structures
        self.tools: Dict[str, ToolMetadata] = {}
        self.tool_functions: Dict[str, Callable] = {}
        self.categories: Set[str] = set()

        # Configuration
        self.enabled_tools: Optional[Set[str]] = None
        self.enabled_categories: Optional[Set[str]] = None

        # Statistics and monitoring
        self._tool_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            'calls': 0,
            'errors': 0,
            'total_time': 0.0,
            'last_called': None,
            'avg_time': 0.0
        })

        # Thread safety
        self._lock = threading.RLock()

        # Registry metadata
        self._registry_stats = {
            'total_registrations': 0,
            'total_calls': 0,
            'total_errors': 0,
            'created_at': time.time()
        }

        logger.debug("ToolRegistry initialized")

    def register_tool(self, metadata: ToolMetadata):
        """
        Decorator to register a tool with metadata and monitoring.
        
        This decorator registers a tool function with the registry, applying
        validation, error handling, and performance monitoring.
        It supports both synchronous and asynchronous functions.
        
        Args:
            metadata (ToolMetadata): Tool metadata including name, category,
                description, and other configuration options
                
        Returns:
            Callable: Decorator function that wraps the tool function
            
        Example:
            >>> @registry.register_tool(ToolMetadata(
            ...     name="my_tool",
            ...     category="projects",
            ...     description="My custom tool"
            ... ))
            ... async def my_tool():
            ...     return {"result": "success"}
        """

        def decorator(func: Callable) -> Callable:
            try:
                with self._lock:
                    # Validate metadata
                    if not isinstance(metadata, ToolMetadata):
                        logger.error(f"Invalid metadata type for function {func.__name__}")
                        return func

                    # Check for duplicate registration
                    if metadata.name in self.tools:
                        logger.warning(f"Tool {metadata.name} already registered, overwriting")

                    # Store metadata and function
                    self.tools[metadata.name] = metadata
                    self.tool_functions[metadata.name] = func
                    self.categories.add(metadata.category)

                    # Initialize statistics
                    self._tool_stats[metadata.name] = {
                        'calls': 0,
                        'errors': 0,
                        'total_time': 0.0,
                        'last_called': None,
                        'avg_time': 0.0,
                        'registered_at': time.time()
                    }

                    # Update registry stats
                    self._registry_stats['total_registrations'] += 1

                    logger.debug(f"Registered tool: {metadata.name} in category: {metadata.category}")

                # Create wrapper based on function type
                if inspect.iscoroutinefunction(func):
                    return self._create_async_wrapper(func, metadata)
                else:
                    return self._create_sync_wrapper(func, metadata)

            except Exception as e:
                logger.error(f"Error registering tool {metadata.name}: {e}")
                return func  # Return original function on error

        return decorator

    def _create_async_wrapper(self, func: Callable, metadata: ToolMetadata) -> Callable:
        """Create async wrapper with monitoring and error handling."""

        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()

            try:
                if not self.is_tool_enabled(metadata.name, metadata.category):
                    logger.debug(f"Tool {metadata.name} is disabled")
                    return {"error": f"Tool {metadata.name} is not enabled"}

                if metadata.deprecated:
                    logger.warning(f"Using deprecated tool: {metadata.name}")

                result = await func(*args, **kwargs)

                self._update_tool_stats(metadata.name, time.time() - start_time, success=True)

                return result

            except Exception as e:
                self._update_tool_stats(metadata.name, time.time() - start_time, success=False)

                logger.error(f"Error in tool {metadata.name}: {e}")
                return {"error": f"Tool execution failed: {str(e)}"}

        return async_wrapper

    def _create_sync_wrapper(self, func: Callable, metadata: ToolMetadata) -> Callable:
        """Create sync wrapper with monitoring and error handling."""

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()

            try:
                # Check if tool is enabled
                if not self.is_tool_enabled(metadata.name, metadata.category):
                    logger.debug(f"Tool {metadata.name} is disabled")
                    return {"error": f"Tool {metadata.name} is not enabled"}

                if metadata.deprecated:
                    logger.warning(f"Using deprecated tool: {metadata.name}")

                result = func(*args, **kwargs)

                self._update_tool_stats(metadata.name, time.time() - start_time, success=True)

                return result

            except Exception as e:
                # Update error statistics
                self._update_tool_stats(metadata.name, time.time() - start_time, success=False)

                logger.error(f"Error in tool {metadata.name}: {e}")
                return {"error": f"Tool execution failed: {str(e)}"}

        return sync_wrapper

    def _update_tool_stats(self, tool_name: str, execution_time: float, success: bool) -> None:
        """Update tool execution statistics thread-safely."""
        try:
            with self._lock:
                stats = self._tool_stats[tool_name]
                stats['calls'] += 1
                stats['total_time'] += execution_time
                stats['last_called'] = time.time()
                stats['avg_time'] = stats['total_time'] / stats['calls']

                if not success:
                    stats['errors'] += 1

                # Update registry stats
                self._registry_stats['total_calls'] += 1
                if not success:
                    self._registry_stats['total_errors'] += 1

        except Exception as e:
            logger.debug(f"Error updating stats for {tool_name}: {e}")

    def set_enabled_tools(self, tools: List[str]) -> None:
        """
        Set which specific tools are enabled for execution.
        
        Args:
            tools (List[str]): List of tool names to enable
        """
        try:
            with self._lock:
                if tools:
                    # Validate tool names
                    valid_tools = []
                    for tool in tools:
                        if isinstance(tool, str) and tool.strip():
                            clean_tool = tool.strip()
                            if clean_tool in self.tools:
                                valid_tools.append(clean_tool)
                            else:
                                logger.warning(f"Unknown tool in enabled list: {clean_tool}")

                    self.enabled_tools = set(valid_tools) if valid_tools else None
                    logger.info(f"Enabled tools: {valid_tools}")
                else:
                    self.enabled_tools = None
                    logger.info("All tools enabled (no restrictions)")

        except Exception as e:
            logger.error(f"Error setting enabled tools: {e}")

    def set_enabled_categories(self, categories: List[str]) -> None:
        """
        Set which tool categories are enabled for execution.
        
        Args:
            categories (List[str]): List of category names to enable
        """
        try:
            with self._lock:
                if categories:
                    # Validate category names
                    valid_categories = []
                    for category in categories:
                        if isinstance(category, str) and category.strip():
                            clean_category = category.strip().lower()
                            if clean_category in self.categories:
                                valid_categories.append(clean_category)
                            else:
                                logger.warning(f"Unknown category in enabled list: {clean_category}")

                    self.enabled_categories = set(valid_categories) if valid_categories else None
                    logger.info(f"Enabled categories: {valid_categories}")
                else:
                    self.enabled_categories = None
                    logger.info("All categories enabled (no restrictions)")

        except Exception as e:
            logger.error(f"Error setting enabled categories: {e}")

    def is_tool_enabled(self, tool_name: str, category: str) -> bool:
        """
        Check if a tool is enabled based on current configuration.
        
        Args:
            tool_name (str): Name of the tool to check
            category (str): Category of the tool
            
        Returns:
            bool: True if tool is enabled, False otherwise
            
        Note:
            Tool-specific enablement takes precedence over category enablement.
        """
        try:
            with self._lock:
                # If no restrictions, allow all
                if not self.enabled_tools and not self.enabled_categories:
                    return True

                # Check specific tool enablement
                if self.enabled_tools and tool_name in self.enabled_tools:
                    return True

                # Check category enablement
                if self.enabled_categories and category.lower() in self.enabled_categories:
                    return True

                return False

        except Exception as e:
            logger.error(f"Error checking if tool {tool_name} is enabled: {e}")
            return True  # Default to enabled on error

    def get_enabled_tools(self) -> List[ToolMetadata]:
        """
        Get list of currently enabled tools.
        
        Returns:
            List[ToolMetadata]: List of enabled tool metadata objects
        """
        try:
            with self._lock:
                enabled = []
                for name, metadata in self.tools.items():
                    if self.is_tool_enabled(name, metadata.category) and metadata.is_available():
                        enabled.append(metadata)
                return enabled

        except Exception as e:
            logger.error(f"Error getting enabled tools: {e}")
            return []

    def get_tools_by_category(self, category: str) -> List[ToolMetadata]:
        """
        Get tools in a specific category.
        
        Args:
            category (str): Category name to filter by
            
        Returns:
            List[ToolMetadata]: List of tools in the specified category
        """
        try:
            if not category or not isinstance(category, str):
                return []

            category_lower = category.strip().lower()
            with self._lock:
                return [metadata for metadata in self.tools.values()
                        if metadata.category == category_lower and metadata.is_available()]

        except Exception as e:
            logger.error(f"Error getting tools by category {category}: {e}")
            return []

    def search_tools(self, query: str) -> List[ToolMetadata]:
        """
        Search tools by keywords, name, description, or category.
        
        Args:
            query (str): Search query string
            
        Returns:
            List[ToolMetadata]: List of matching tools sorted by relevance
        """
        try:
            if not query or not isinstance(query, str):
                return []

            with self._lock:
                results = []
                for metadata in self.tools.values():
                    if metadata.is_available() and metadata.matches_query(query):
                        results.append(metadata)

                # Sort by relevance (exact name matches first, then others)
                query_lower = query.lower().strip()
                results.sort(key=lambda m: (
                    m.name.lower() != query_lower,  # Exact name matches first
                    m.category != query_lower,  # Then category matches
                    m.name.lower()  # Then alphabetical
                ))

                return results

        except Exception as e:
            logger.error(f"Error searching tools with query '{query}': {e}")
            return []

    def get_tool_stats(self, tool_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Get performance statistics for tools.
        
        Args:
            tool_name (Optional[str]): Specific tool name, or None for all tools
            
        Returns:
            Dict[str, Any]: Statistics data
        """
        try:
            with self._lock:
                if tool_name:
                    return self._tool_stats.get(tool_name, {}).copy()
                else:
                    return {
                        'registry_stats': self._registry_stats.copy(),
                        'tool_stats': {name: stats.copy() for name, stats in self._tool_stats.items()}
                    }

        except Exception as e:
            logger.error(f"Error getting tool stats: {e}")
            return {}

    def get_registry_info(self) -> Dict[str, Any]:
        """
        Get registry information.
        
        Returns:
            Dict[str, Any]: Registry information including tools, categories, and stats
        """
        try:
            with self._lock:
                return {
                    'total_tools': len(self.tools),
                    'total_categories': len(self.categories),
                    'enabled_tools': len(self.get_enabled_tools()),
                    'categories': sorted(list(self.categories)),
                    'registry_stats': self._registry_stats.copy(),
                    'configuration': {
                        'enabled_tools': list(self.enabled_tools) if self.enabled_tools else None,
                        'enabled_categories': list(self.enabled_categories) if self.enabled_categories else None,
                    }
                }

        except Exception as e:
            logger.error(f"Error getting registry info: {e}")
            return {'error': 'Failed to get registry information'}

    def reset_stats(self) -> None:
        """Reset all performance statistics."""
        try:
            with self._lock:
                for tool_name in self._tool_stats:
                    self._tool_stats[tool_name] = {
                        'calls': 0,
                        'errors': 0,
                        'total_time': 0.0,
                        'last_called': None,
                        'avg_time': 0.0,
                        'registered_at': self._tool_stats[tool_name].get('registered_at', time.time())
                    }

                self._registry_stats.update({
                    'total_calls': 0,
                    'total_errors': 0,
                })

                logger.info("Tool registry statistics reset")

        except Exception as e:
            logger.error(f"Error resetting stats: {e}")

    def __len__(self) -> int:
        """Return the number of registered tools."""
        return len(self.tools)

    def __contains__(self, tool_name: str) -> bool:
        """Check if a tool is registered."""
        return tool_name in self.tools

    def __repr__(self) -> str:
        """Return string representation of the registry."""
        enabled_count = len(self.get_enabled_tools())
        return f"ToolRegistry(tools={len(self.tools)}, categories={len(self.categories)}, enabled={enabled_count})"


# Global registry instance - maintains backward compatibility
tool_registry = ToolRegistry()


def gitlab_tool(
        name: str,
        category: str,
        description: str,
        examples: Optional[List[str]] = None,
        keywords: Optional[List[str]] = None,
        requires_auth: bool = True,
        read_only: bool = True,
        gitlab_permissions: Optional[List[str]] = None,
        version: str = "1.0.0",
        deprecated: bool = False,
        experimental: bool = False
):
    """
    Decorator for registering GitLab MCP tools with metadata.
    
    This decorator provides a convenient way to register GitLab tools with
    the global tool registry. It creates a ToolMetadata object with the
    provided parameters and applies the registration decorator.
    
    Args:
        name (str): Unique tool identifier
        category (str): Tool category for organization
        description (str): Human-readable tool description
        examples (Optional[List[str]]): Usage examples for documentation
        keywords (Optional[List[str]]): Search keywords for tool discovery
        requires_auth (bool): Whether tool requires authentication (default: True)
        read_only (bool): Whether tool only reads data (default: True)
        gitlab_permissions (Optional[List[str]]): Required GitLab permissions
        version (str): Tool version for compatibility tracking (default: "1.0.0")
        deprecated (bool): Whether tool is deprecated (default: False)
        experimental (bool): Whether tool is experimental/beta (default: False)
        
    Returns:
        Callable: Decorator function that registers the tool
        
    Example:
        >>> @gitlab_tool(
        ...     name="get_project",
        ...     category="projects",
        ...     description="Get project information",
        ...     examples=["Get project by ID: project_id='123'"],
        ...     keywords=["project", "info", "details"]
        ... )
        ... async def get_project(project_id: str):
        ...     return {"project": project_id}
    """
    try:
        metadata = ToolMetadata(
            name=name,
            category=category,
            description=description,
            examples=examples or [],
            keywords=keywords or [],
            requires_auth=requires_auth,
            read_only=read_only,
            gitlab_permissions=gitlab_permissions or [],
            version=version,
            deprecated=deprecated,
            experimental=experimental
        )

        return tool_registry.register_tool(metadata)

    except Exception as e:
        logger.error(f"Error creating gitlab_tool decorator for {name}: {e}")

        # Return a no-op decorator on error to prevent registration failures
        def error_decorator(func):
            logger.error(f"Tool {name} not registered due to metadata error")
            return func

        return error_decorator


def configure_tools_from_env(enabled_tools_str: str, enabled_categories_str: str = "") -> None:
    """
    Configure enabled tools from environment variables with enhanced validation.
    
    This function configures the global tool registry based on environment
    variable values. It only applies restrictions if values are provided
    and non-empty, maintaining backward compatibility.
    
    Args:
        enabled_tools_str (str): Comma-separated list of tool names to enable
        enabled_categories_str (str): Comma-separated list of categories to enable
        
    Example:
        >>> configure_tools_from_env("tool1,tool2", "projects,issues")
        >>> # Only specified tools and categories will be enabled
        >>> 
        >>> configure_tools_from_env("", "")
        >>> # All tools and categories remain enabled (no restrictions)
    """
    try:
        logger.debug(
            f"Configuring tools from environment: tools='{enabled_tools_str}', categories='{enabled_categories_str}'")

        # Only set tool restrictions if explicitly provided and non-empty
        if enabled_tools_str and enabled_tools_str.strip():
            tools = [tool.strip() for tool in enabled_tools_str.split(',') if tool.strip()]
            if tools:  # Only apply if we have actual tools after parsing
                tool_registry.set_enabled_tools(tools)
                logger.info(f"Tool restrictions applied: {len(tools)} tools enabled")
            else:
                logger.info("No valid tools found in enabled_tools_str, no restrictions applied")
        else:
            logger.info("No tool restrictions specified (enabled_tools_str empty)")

        # Only set category restrictions if explicitly provided and non-empty
        if enabled_categories_str and enabled_categories_str.strip():
            categories = [cat.strip() for cat in enabled_categories_str.split(',') if cat.strip()]
            if categories:  # Only apply if we have actual categories after parsing
                tool_registry.set_enabled_categories(categories)
                logger.info(f"Category restrictions applied: {len(categories)} categories enabled")
            else:
                logger.info("No valid categories found in enabled_categories_str, no restrictions applied")
        else:
            logger.info("No category restrictions specified (enabled_categories_str empty)")

        # Log final configuration
        registry_info = tool_registry.get_registry_info()
        logger.info(
            f"Tool registry configured: {registry_info['enabled_tools']}/{registry_info['total_tools']} tools enabled")

    except Exception as e:
        logger.error(f"Error configuring tools from environment: {e}")
        # Don't raise exception to prevent startup failures


def get_tool_registry() -> ToolRegistry:
    """
    Get the global tool registry instance.
    
    Returns:
        ToolRegistry: The global tool registry instance
    """
    return tool_registry


def reset_tool_registry() -> None:
    """
    Reset the global tool registry to initial state.
    
    Warning:
        This function is primarily for testing purposes.
    """
    global tool_registry
    try:
        logger.warning("Resetting global tool registry")
        tool_registry = ToolRegistry()
    except Exception as e:
        logger.error(f"Error resetting tool registry: {e}")


def get_registry_stats() -> Dict[str, Any]:
    """
    Get statistics from the global tool registry.
    
    Returns:
        Dict[str, Any]: Registry statistics including tool counts,
        performance metrics, and configuration information
        
    Example:
        >>> stats = get_registry_stats()
        >>> print(f"Total tools: {stats['registry_stats']['total_registrations']}")
        >>> print(f"Total calls: {stats['registry_stats']['total_calls']}")
    """
    try:
        return tool_registry.get_tool_stats()
    except Exception as e:
        logger.error(f"Error getting registry stats: {e}")
        return {'error': 'Failed to get registry statistics'}
