"""
[EGMA Server] Enhanced GitLab MCP API Server.

provides the main server implementation for the GitLab MCP (Model Context Protocol)
server with features including dependency injection, error handling,
content preprocessing, performance monitoring, and robust lifecycle management.

Author: 13shivam

Features:
    - Content preprocessing pipeline
    - lifecycle management
    - tool registry with 143+ GitLab tools
    - transport protocols (stdio, SSE, HTTP)
    - env-based configuration

Example:
    >>> # Run with stdio transport (default)
    >>> python server.py
    >>> 
    >>> # Run with HTTP transport
    >>> python server.py --transport sse --port 8080
"""

import logging
import os
import sys
import time
import signal
import asyncio
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any, List
import traceback

from dependency_injector.wiring import Provide, inject
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

# Load environment variables early
load_dotenv()

from .core.container import Container, setup_container, validate_container, get_container_info
from .core.decorators import gitlab_error_handler
from .tools.registry import configure_tools_from_env, get_registry_stats

# Import tool registration functions
from .tools.project_tools import register_project_tools
from .tools.issue_tools import register_issue_tools
from .tools.mr_tools import register_mr_tools
from .tools.pipeline_tools import register_pipeline_tools
from .tools.search_tools import register_search_tools
from .tools.repository_tools import register_repository_tools
from .tools.general_tools import register_general_tools

# Configure logging
log_level = os.getenv("LOG_LEVEL", "INFO").upper()
log_format = os.getenv("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s")

logging.basicConfig(
    level=getattr(logging, log_level, logging.INFO),
    format=log_format,
    handlers=[
        logging.StreamHandler(sys.stderr),
        # Add file handler if LOG_FILE is specified
        *([logging.FileHandler(os.getenv("LOG_FILE"))] if os.getenv("LOG_FILE") else [])
    ]
)

logger = logging.getLogger(__name__)

# Global container instance
container: Optional[Container] = None
server_stats = {
    'start_time': time.time(),
    'requests_handled': 0,
    'errors_encountered': 0,
    'last_health_check': None,
    'status': 'initializing'
}


def handle_shutdown_signal(signum, frame):
    """Handle shutdown signals gracefully."""
    logger.info(f"Received shutdown signal {signum}, initiating graceful shutdown...")
    server_stats['status'] = 'shutting_down'
    # The actual cleanup will happen in the lifespan context manager
    sys.exit(0)


# Register signal handlers for graceful shutdown
signal.signal(signal.SIGINT, handle_shutdown_signal)
signal.signal(signal.SIGTERM, handle_shutdown_signal)


@asynccontextmanager
async def lifespan(app):
    """
    Manage application lifecycle with DI container and error handling.
    
    This function manages the complete lifecycle of the GitLab MCP server including
    initialization, configuration, health checks, and graceful shutdown.

    Args:
        app: FastMCP application instance
        
    Yields:
        None: Application is ready for requests

    """
    global container, server_stats
    
    startup_start = time.time()
    
    try:
        logger.info("Starting GitLab MCP API Server initialization...")
        server_stats['status'] = 'initializing'
        
        container = setup_container()
        
        # Validate container configuration
        validation_result = validate_container(container)
        if not validation_result['valid']:
            error_msg = f"Container validation failed: {validation_result['errors']}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        
        logger.info(f"Container validated successfully with {validation_result['provider_count']} providers")
        
        # Configure tool registry from environment
        await configure_server_from_environment()
        
        # comment out this for fast server start
        await test_gitlab_connection()
        
        # Log server configuration
        await log_server_configuration()
        
        # Register all tools with error handling
        await register_tools_with_error_handling(app)
        
        # Final health check
        health_status = await perform_health_check()
        if health_status['status'] != 'healthy':
            logger.warning(f"Server health check shows warnings: {health_status}")
        
        startup_time = time.time() - startup_start
        server_stats.update({
            'status': 'running',
            'startup_time': startup_time,
            'last_health_check': time.time()
        })
        
        logger.info(f"started successfully in {startup_time:.3f}s")

        yield
        
    except Exception as e:
        startup_time = time.time() - startup_start
        server_stats.update({
            'status': 'failed',
            'startup_time': startup_time,
            'startup_error': str(e)
        })
        
        logger.error(f"Failed to initialize server after {startup_time:.3f}s: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise
        
    finally:
        # cleanup
        await cleanup_server_resources()


async def configure_server_from_environment():
    """Configure server from environment variables."""
    try:
        logger.debug("Configuring server from environment variables...")
        
        # Configure tool registry
        enabled_tools = os.getenv("ENABLED_TOOLS", "").strip()
        enabled_categories = os.getenv("ENABLED_CATEGORIES", "").strip()
        enabled_processors = os.getenv("ENABLED_PROCESSORS", "").strip()
        
        # Apply tool filtering if specified
        if enabled_tools or enabled_categories:
            configure_tools_from_env(enabled_tools, enabled_categories)
            logger.info("Tool filtering applied from environment variables")
            if enabled_tools:
                logger.info(f"Enabled tools: {enabled_tools}")
            if enabled_categories:
                logger.info(f"Enabled categories: {enabled_categories}")
        else:
            logger.info("All tools and categories enabled by default")
        
        # Log processor configuration
        if enabled_processors:
            logger.info(f"Content processor filtering applied: {enabled_processors}")
        else:
            logger.info("All content processors enabled by default")
        
        # Log additional configuration
        transport = os.getenv("MCP_TRANSPORT", "stdio")
        logger.info(f"Transport protocol: {transport}")
        
        if os.getenv("LOG_FILE"):
            logger.info(f"Logging to file: {os.getenv('LOG_FILE')}")
        
    except Exception as e:
        logger.error(f"Error configuring server from environment: {e}")
        raise


async def test_gitlab_connection():
    """Test GitLab connection."""
    try:
        logger.debug("Testing GitLab connection...")
        
        if not container:
            raise RuntimeError("Container not initialized")
        
        gitlab_client = container.gitlab_client()

        try:
            user = gitlab_client.authenticate()
            logger.info(f"Successfully connected to GitLab as: {user.name} ({user.username})")
        except Exception as e:
            logger.warning(f"GitLab API test warning (may be permissions): {e}")
        
    except Exception as e:
        logger.error(f"GitLab connection test failed: {e}")
        raise RuntimeError(f"Cannot connect to GitLab: {str(e)}")


async def log_server_configuration():
    """Log server configuration for monitoring and debugging."""
    try:
        if not container:
            return
        
        logger.info("=== Server Configuration ===")
        
        # Get settings configuration
        settings = container.settings()
        config_summary = settings.get_profile_config()
        
        # Log core configuration
        logger.info(f"Environment: {config_summary.get('environment', 'unknown')}")
        logger.info(f"Read-only mode: {config_summary.get('read_only_mode', True)}")
        logger.info(f"Cache TTL: {config_summary.get('cache_ttl', 'unknown')}s")
        logger.info(f"GitLab URL: {config_summary.get('gitlab_url', 'unknown')}")
        
        # Log GitLab user information
        try:
            gitlab_client = container.gitlab_client()
            current_user = gitlab_client.gl.user
            logger.info(f"GitLab User: {current_user.name} ({current_user.username})")
            logger.info(f"GitLab Email: {current_user.email}")
        except Exception as e:
            logger.warning(f"Could not retrieve GitLab user info: {e}")
        
        # Log tool configuration
        tools_enabled = config_summary.get('tools_enabled', 'all')
        categories_enabled = config_summary.get('categories_enabled', 'all')
        logger.info(f"Tools enabled: {tools_enabled}")
        logger.info(f"Categories enabled: {categories_enabled}")
        
        # Log container information
        container_info = get_container_info(container)
        logger.info(f"Container health: {container_info['health']['status']}")
        logger.info(f"Active providers: {container_info['provider_count']}")
        
        # Log tool registry statistics
        registry_stats = get_registry_stats()
        if 'registry_stats' in registry_stats:
            total_tools = registry_stats['registry_stats'].get('total_registrations', 0)
            logger.info(f"Total registered tools: {total_tools}")
        
        logger.info("=== Configuration Complete ===")
        
    except Exception as e:
        logger.error(f"Error logging server configuration: {e}")


async def register_tools_with_error_handling(app):
    """Register all tools."""
    try:
        logger.debug("Registering tools...")
        
        if not container:
            raise RuntimeError("Container not initialized")
        
        # Wire the container for dependency injection
        container.wire(modules=[__name__])
        
        # Register all tool modules
        register_all_tools(app)
        
        # Get final tool count
        registry_stats = get_registry_stats()
        if 'registry_stats' in registry_stats:
            total_tools = registry_stats['registry_stats'].get('total_registrations', 0)
            logger.info(f"Successfully registered {total_tools} GitLab tools")
        else:
            logger.info("All tools registered successfully")
        
    except Exception as e:
        logger.error(f"Error registering tools: {e}")
        raise RuntimeError(f"Tool registration failed: {str(e)}")


async def perform_health_check() -> Dict[str, Any]:
    """Check health status of server components."""
    try:
        health_status = {
            'status': 'healthy',
            'timestamp': time.time(),
            'components': {},
            'warnings': [],
            'errors': []
        }
        
        if not container:
            health_status['status'] = 'unhealthy'
            health_status['errors'].append('Container not initialized')
            return health_status
        
        # Check container health
        container_info = get_container_info(container)
        health_status['components']['container'] = {
            'status': container_info['health']['status'],
            'provider_count': container_info['provider_count']
        }
        
        if container_info['health']['errors']:
            health_status['errors'].extend(container_info['health']['errors'])
            health_status['status'] = 'unhealthy'
        
        # Check GitLab client
        try:
            gitlab_client = container.gitlab_client()
            client_stats = gitlab_client.get_client_stats()
            health_status['components']['gitlab_client'] = {
                'status': 'healthy',
                'requests': client_stats.get('requests', 0),
                'error_rate': client_stats.get('error_rate', 0.0)
            }
        except Exception as e:
            health_status['components']['gitlab_client'] = {'status': 'error', 'error': str(e)}
            health_status['errors'].append(f'GitLab client error: {str(e)}')
            health_status['status'] = 'unhealthy'
        
        # Check tool registry
        try:
            registry_stats = get_registry_stats()
            health_status['components']['tool_registry'] = {
                'status': 'healthy',
                'total_tools': registry_stats.get('registry_stats', {}).get('total_registrations', 0)
            }
        except Exception as e:
            health_status['components']['tool_registry'] = {'status': 'error', 'error': str(e)}
            health_status['warnings'].append(f'Tool registry warning: {str(e)}')
        
        # Update server stats
        server_stats['last_health_check'] = time.time()
        
        return health_status
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            'status': 'error',
            'timestamp': time.time(),
            'error': str(e),
            'components': {},
            'warnings': [],
            'errors': [str(e)]
        }


async def cleanup_server_resources():
    """Perform cleanup of server resources."""
    try:
        logger.info("Starting server cleanup...")
        server_stats['status'] = 'shutting_down'
        
        if container:
            # Reset container caches and statistics
            try:
                from .core.container import reset_container_cache
                reset_result = reset_container_cache(container)
                if reset_result['success']:
                    logger.debug(f"Container cleanup completed: {len(reset_result['operations'])} operations")
                else:
                    logger.warning(f"Container cleanup had errors: {reset_result['errors']}")
            except Exception as e:
                logger.warning(f"Container cleanup error: {e}")
        
        # Log final statistics
        uptime = time.time() - server_stats['start_time']
        logger.info(f"Server uptime: {uptime:.2f}s")
        logger.info(f"Requests handled: {server_stats.get('requests_handled', 0)}")
        logger.info(f"Errors encountered: {server_stats.get('errors_encountered', 0)}")
        
        server_stats['status'] = 'stopped'
        logger.info("GitLab Enhanced MCP Server shutdown complete")
        
    except Exception as e:
        logger.error(f"Error during server cleanup: {e}")


# Create FastMCP app with lifecycle management
app = FastMCP("GitLab Enhanced MCP Server", lifespan=lifespan)


@inject
def register_all_tools(
    mcp_app,
    gitlab_client=Provide[Container.gitlab_client],
    settings=Provide[Container.settings]
):
    """
    Register all available tools with the MCP server using dependency injection.
    
    registers all GitLab tools with the MCP server using
    dependency injection to provide GitLab client and settings to each tool module.
    
    Args:
        mcp_app: FastMCP application instance
        gitlab_client: Injected GitLab client instance
        settings: Injected settings instance

    """
    try:
        # Register all tool modules with error handling
        tool_modules = [
            ("project tools", lambda: register_project_tools(mcp_app, gitlab_client, settings)),
            ("issue tools", lambda: register_issue_tools(mcp_app, gitlab_client, settings)),
            ("merge request tools", lambda: register_mr_tools(mcp_app, gitlab_client, settings)),
            ("pipeline tools", lambda: register_pipeline_tools(mcp_app, gitlab_client, settings)),
            ("search tools", lambda: register_search_tools(mcp_app, gitlab_client, settings)),
            ("repository tools", lambda: register_repository_tools(mcp_app, gitlab_client, settings)),
            ("general tools", lambda: register_general_tools(mcp_app, gitlab_client, settings)),
        ]
        
        registered_count = 0
        for module_name, register_func in tool_modules:
            try:
                register_func()
                registered_count += 1
                logger.debug(f"Successfully registered {module_name}")
            except Exception as e:
                logger.error(f"Failed to register {module_name}: {e}")
                # Continue with other modules
        
        logger.info(f"Tool registration completed: {registered_count}/{len(tool_modules)} modules registered")
        
    except Exception as e:
        logger.error(f"Critical error in tool registration: {e}")
        raise


@app.tool()
@gitlab_error_handler(error_category="system")
def gitlab_server_health() -> dict:
    """
    Get server health and tool inventory with detailed diagnostics.
    
    provides a complete health check of the GitLab MCP server including
    GitLab connectivity, tool inventory, performance statistics, and configuration
    information.
    
    Returns:
        dict: Comprehensive health and status information
        
    Example:
        >>> health = gitlab_server_health_complete()
        >>> print(f"Status: {health['status']}")
        >>> print(f"Total tools: {health['total_tools']}")
    """
    if not container:
        return {
            "status": "unhealthy",
            "error": "Server not initialized",
            "timestamp": time.time()
        }
    
    try:
        # Get current server statistics
        current_time = time.time()
        uptime = current_time - server_stats['start_time']
        
        # Get GitLab connection status
        gitlab_client = container.gitlab_client()
        user = gitlab_client.authenticate()
        
        # Get client statistics
        client_stats = gitlab_client.get_client_stats()
        
        # Get settings and configuration
        settings = container.settings()
        config_summary = settings.get_profile_config()
        
        # Get tool registry statistics
        registry_stats = get_registry_stats()
        
        # Get container health
        container_info = get_container_info(container)
        
        # Enhanced tool inventory with detailed breakdown
        tool_inventory = {
            "projects": "24+ tools for project management and analysis",
            "issues": "19+ tools for issue tracking and management", 
            "merge_requests": "20+ tools for code review and MR management",
            "pipelines": "19+ tools for CI/CD pipeline analysis",
            "search": "15+ tools for search and discovery",
            "repository": "16+ tools for repository analysis and management",
            "general": "6+ tools for server management and utilities"
        }
        
        performance_metrics = {
            'uptime_seconds': round(uptime, 2),
            'requests_handled': server_stats.get('requests_handled', 0),
            'errors_encountered': server_stats.get('errors_encountered', 0),
            'gitlab_api_requests': client_stats.get('requests', 0),
            'gitlab_error_rate': round(client_stats.get('error_rate', 0.0), 4),
            'cache_hit_rate': round(client_stats.get('cache_hit_rate', 0.0), 4),
            'avg_request_time': round(client_stats.get('avg_request_time', 0.0), 4)
        }
        
        return {
            "status": "healthy",
            "timestamp": current_time,
            "uptime": f"{uptime:.2f} seconds",
            "gitlab_connection": "connected",
            "user": {
                "name": user.name,
                "username": user.username,
                "id": getattr(user, 'id', None)
            },
            "configuration": config_summary,
            "tool_inventory": tool_inventory,
            "total_tools": "143+ GitLab tools",
            "server_version": "0.1.0",
            "features": [
                "Context awareness and parameter deduction",
                "URL parsing and entity extraction", 
                "Smart parameter filling and validation",
                "Intelligent content analysis and processing",
                "Performance insights and optimization recommendations",
                "Comprehensive error categorization and handling",
                "Advanced content preprocessing pipeline",
                "Caching and rate limiting for optimal performance",
                "Multi-transport support (stdio, SSE, HTTP)",
                "Comprehensive monitoring and health checks"
            ],
            "performance_metrics": performance_metrics,
            "container_health": container_info['health']['status'],
            "registry_stats": registry_stats.get('registry_stats', {}),
            "component_status": {
                "container": container_info['health']['status'],
                "gitlab_client": "healthy" if client_stats else "unknown",
                "cache_manager": "enabled" if config_summary.get('cache_enabled') else "disabled",
                "rate_limiter": "enabled" if config_summary.get('rate_limiting_enabled') else "disabled",
                "content_pipeline": "enabled"
            }
        }
        
    except Exception as e:
        server_stats['errors_encountered'] += 1
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": time.time(),
            "error": str(e),
            "server_version": "0.1.0",
            "uptime": f"{time.time() - server_stats['start_time']:.2f} seconds"
        }


def create_argument_parser():
    """
    Create command line argument parser with options.
    
    Returns:
        argparse.ArgumentParser: Configured argument parser
    """
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Enhanced GitLab MCP API Server with features",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                                    # Run with stdio transport (default)
  %(prog)s --transport sse --port 8080       # Run with SSE transport on port 8080
  %(prog)s --transport streamable-http       # Run with HTTP transport
  %(prog)s --host 127.0.0.1 --port 9000     # Custom host and port

Environment Variables:
  GITLAB_URL                GitLab instance URL
  GITLAB_TOKEN              GitLab API token
  LOG_LEVEL                 Logging level (DEBUG, INFO, WARNING, ERROR)
  LOG_FILE                  Optional log file path
  ENABLED_TOOLS             Comma-separated list of enabled tools
  ENABLED_CATEGORIES        Comma-separated list of enabled categories
  ENABLED_PROCESSORS        Comma-separated list of enabled processors
  MCP_TRANSPORT             Default transport protocol
        """
    )
    
    parser.add_argument(
        "--transport", 
        choices=["stdio", "sse", "streamable-http"], 
        default=os.getenv("MCP_TRANSPORT", "stdio"),
        help="Transport protocol (default: stdio, can be set via MCP_TRANSPORT env var)"
    )
    
    parser.add_argument(
        "--host", 
        default=os.getenv("MCP_HOST", "0.0.0.0"), 
        help="Host to bind to for HTTP transports (default: 0.0.0.0, can be set via MCP_HOST env var)"
    )
    
    parser.add_argument(
        "--port", 
        type=int, 
        default=int(os.getenv("MCP_PORT", "8000")),
        help="Port to bind to for HTTP transports (default: 8000, can be set via MCP_PORT env var)"
    )
    
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default=os.getenv("LOG_LEVEL", "INFO"),
        help="Logging level (default: INFO, can be set via LOG_LEVEL env var)"
    )
    
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Only validate configuration and exit (useful for testing)"
    )
    
    parser.add_argument(
        "--health-check",
        action="store_true", 
        help="Perform health check and exit"
    )
    
    return parser


async def run_health_check():
    """Run standalone health check and exit."""
    try:
        logger.info("Running standalone health check...")
        
        global container
        container = setup_container()
        
        health_status = await perform_health_check()
        
        logger.info(f"Health Status: {health_status['status']}")
        if health_status['status'] == 'healthy':
            logger.info("✅ All systems operational")
            sys.exit(0)
        else:
            logger.error("❌ Health check failed")
            if health_status.get('errors'):
                logger.error("Errors:")
                for error in health_status['errors']:
                    logger.error(f"  - {error}")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"❌ Health check failed: {e}")
        sys.exit(1)


async def validate_configuration_only():
    """Validate configuration and exit."""
    try:
        logger.info("Validating server configuration...")
        
        # Setup container
        global container
        container = setup_container()
        
        # Validate container
        validation_result = validate_container(container)
        
        if validation_result['valid']:
            logger.info("✅ Configuration validation successful")
            logger.info(f"Providers: {validation_result['provider_count']}")
            if validation_result['warnings']:
                logger.warning("Warnings:")
                for warning in validation_result['warnings']:
                    logger.warning(f"  - {warning}")
            sys.exit(0)
        else:
            logger.error("❌ Configuration validation failed")
            logger.error("Errors:")
            for error in validation_result['errors']:
                logger.error(f"  - {error}")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"❌ Configuration validation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    """
    Main entry point with command line interface.
    
    multiple execution modes including normal server operation,
    configuration validation, and health checks. Supports multiple transport
    protocols and configuration options.
    """
    try:
        parser = create_argument_parser()
        args = parser.parse_args()
        
        if args.log_level:
            logging.getLogger().setLevel(getattr(logging, args.log_level))
        
        # Handle special modes
        if args.validate_only:
            asyncio.run(validate_configuration_only())
        elif args.health_check:
            asyncio.run(run_health_check())
        
        logger.info(f"Starting GitLab Enhanced MCP Server with {args.transport} transport")
        
        if args.transport in ["sse", "streamable-http"]:
            try:
                import uvicorn
                logger.info(f"Starting HTTP server on {args.host}:{args.port}")
                uvicorn.run(
                    app, 
                    host=args.host, 
                    port=args.port,
                    log_level=args.log_level.lower(),
                    access_log=True
                )
            except ImportError:
                logger.error("uvicorn is required for HTTP transports. Install with: pip install uvicorn")
                sys.exit(1)
            except Exception as e:
                logger.error(f"Failed to start HTTP server: {e}")
                sys.exit(1)
        else:
            logger.info("Starting server with stdio transport")
            app.run()
            
    except KeyboardInterrupt:
        logger.info("Server interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Server startup failed: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        sys.exit(1)
