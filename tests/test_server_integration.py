"""Integration tests for server.py lifecycle."""

import pytest
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from contextlib import asynccontextmanager
from src import server


@pytest.fixture
def mock_env():
    """Mock environment variables for testing."""
    env_vars = {
        'GITLAB_URL': 'https://test-gitlab.com',
        'GITLAB_TOKEN': 'test-token-123',
        'READ_ONLY_MODE': 'true',
        'CACHE_TTL': '300',
        'RATE_LIMIT_REQUESTS': '100',
        'RATE_LIMIT_WINDOW': '60',
        'LOG_LEVEL': 'INFO',
        'MCP_TRANSPORT': 'stdio'
    }
    with patch.dict('os.environ', env_vars, clear=True):
        yield


@pytest.fixture
def mock_container():
    """Mock container for testing."""
    container = Mock()
    
    # Mock settings
    mock_settings = Mock()
    mock_settings.get_profile_config.return_value = {
        'environment': 'test',
        'read_only_mode': True,
        'cache_ttl': 300,
        'gitlab_url': 'https://test-gitlab.com'
    }
    container.settings.return_value = mock_settings
    
    # Mock GitLab client
    mock_client = Mock()
    mock_user = Mock()
    mock_user.name = "Test User"
    mock_user.username = "testuser"
    mock_user.email = "test@example.com"
    mock_client.authenticate.return_value = mock_user
    mock_client.gl.user = mock_user
    container.gitlab_client.return_value = mock_client
    
    # Mock wire method
    container.wire = Mock()
    container.shutdown = Mock()
    
    return container


class TestServerLifecycle:
    """Test complete server lifecycle."""

    @pytest.mark.asyncio
    @patch('src.server.setup_container')
    @patch('src.server.validate_container')
    @patch('src.server.configure_tools_from_env')
    @patch('src.server.register_all_tools')
    @patch('src.server.get_container_info')
    @patch('src.server.get_registry_stats')
    async def test_successful_startup_and_shutdown(
        self,
        mock_registry_stats,
        mock_container_info,
        mock_register_tools,
        mock_configure_tools,
        mock_validate,
        mock_setup,
        mock_env,
        mock_container
    ):
        """Test successful server startup and shutdown."""
        # Setup mocks
        mock_setup.return_value = mock_container
        mock_validate.return_value = {'valid': True, 'provider_count': 5, 'errors': []}
        mock_container_info.return_value = {
            'health': {'status': 'healthy', 'errors': []},
            'provider_count': 5
        }
        mock_registry_stats.return_value = {
            'registry_stats': {'total_registrations': 100}
        }
        
        # Create mock app
        mock_app = Mock()
        
        # Test lifespan
        async with server.lifespan(mock_app):
            # Verify startup completed
            assert server.server_stats['status'] == 'running'
            assert 'startup_time' in server.server_stats
            
            # Verify container was set up
            mock_setup.assert_called_once()
            mock_validate.assert_called_once()
            
            # Verify tools were registered
            mock_register_tools.assert_called_once()
        
        # Verify cleanup happened
        assert server.server_stats['status'] == 'stopped'

    @pytest.mark.asyncio
    @patch('src.server.setup_container')
    @patch('src.server.validate_container')
    async def test_startup_validation_failure(
        self,
        mock_validate,
        mock_setup,
        mock_env,
        mock_container
    ):
        """Test startup with validation failure."""
        mock_setup.return_value = mock_container
        mock_validate.return_value = {
            'valid': False,
            'provider_count': 0,
            'errors': ['Validation error']
        }
        
        mock_app = Mock()
        
        with pytest.raises(RuntimeError, match="Container validation failed"):
            async with server.lifespan(mock_app):
                pass
        
        # Status is stopped after cleanup, not failed
        assert server.server_stats['status'] == 'stopped'

    @pytest.mark.asyncio
    @patch('src.server.setup_container')
    @patch('src.server.validate_container')
    @patch('src.server.configure_server_from_environment')
    async def test_startup_configuration_failure(
        self,
        mock_configure,
        mock_validate,
        mock_setup,
        mock_env,
        mock_container
    ):
        """Test startup with configuration failure."""
        mock_setup.return_value = mock_container
        mock_validate.return_value = {'valid': True, 'provider_count': 5, 'errors': []}
        mock_configure.side_effect = Exception("Config error")
        
        mock_app = Mock()
        
        with pytest.raises(Exception, match="Config error"):
            async with server.lifespan(mock_app):
                pass

    @pytest.mark.asyncio
    @patch('src.server.setup_container')
    @patch('src.server.validate_container')
    @patch('src.server.configure_server_from_environment')
    @patch('src.server.register_all_tools')
    @patch('src.server.get_container_info')
    @patch('src.server.get_registry_stats')
    async def test_startup_gitlab_connection_failure(
        self,
        mock_registry_stats,
        mock_container_info,
        mock_register_tools,
        mock_configure,
        mock_validate,
        mock_setup,
        mock_env
    ):
        """Test startup with GitLab connection failure - logged as warning."""
        mock_container = Mock()
        mock_client = Mock()
        mock_client.authenticate.side_effect = Exception("Connection failed")
        mock_client.get_client_stats.return_value = {'requests': 0, 'error_rate': 0}
        
        mock_settings = Mock()
        mock_settings.get_profile_config.return_value = {
            'environment': 'test',
            'read_only_mode': True
        }
        mock_container.settings.return_value = mock_settings
        mock_container.gitlab_client.return_value = mock_client
        mock_container.wire = Mock()
        
        mock_setup.return_value = mock_container
        mock_validate.return_value = {'valid': True, 'provider_count': 5, 'errors': []}
        mock_container_info.return_value = {
            'health': {'status': 'healthy', 'errors': []},
            'provider_count': 5
        }
        mock_registry_stats.return_value = {
            'registry_stats': {'total_registrations': 100}
        }
        
        mock_app = Mock()
        
        # Auth failures are logged as warnings, server still starts
        async with server.lifespan(mock_app):
            assert server.server_stats['status'] == 'running'

    @pytest.mark.asyncio
    @patch('src.server.setup_container')
    @patch('src.server.validate_container')
    @patch('src.server.configure_tools_from_env')
    @patch('src.server.register_all_tools')
    @patch('src.server.get_container_info')
    @patch('src.server.get_registry_stats')
    async def test_startup_with_health_warnings(
        self,
        mock_registry_stats,
        mock_container_info,
        mock_register_tools,
        mock_configure,
        mock_validate,
        mock_setup,
        mock_env,
        mock_container
    ):
        """Test startup with health check warnings."""
        mock_setup.return_value = mock_container
        mock_validate.return_value = {'valid': True, 'provider_count': 5, 'errors': []}
        mock_container_info.return_value = {
            'health': {'status': 'degraded', 'errors': ['Warning 1']},
            'provider_count': 5
        }
        mock_registry_stats.return_value = {
            'registry_stats': {'total_registrations': 100}
        }
        
        mock_app = Mock()
        
        # Should still start despite warnings
        async with server.lifespan(mock_app):
            assert server.server_stats['status'] == 'running'


class TestServerConfiguration:
    """Test server configuration integration."""

    @pytest.mark.asyncio
    @patch.dict('os.environ', {
        'ENABLED_TOOLS': 'gitlab_get_project,gitlab_list_issues',
        'ENABLED_CATEGORIES': 'projects,issues',
        'ENABLED_PROCESSORS': 'gitlab_url,gitlab_mentions',
        'MCP_TRANSPORT': 'sse',
        'LOG_FILE': '/tmp/test.log'
    })
    @patch('src.server.configure_tools_from_env')
    async def test_full_configuration_from_env(self, mock_configure):
        """Test complete configuration from environment."""
        await server.configure_server_from_environment()
        
        # Verify tools were configured
        mock_configure.assert_called_once()
        args = mock_configure.call_args[0]
        assert 'gitlab_get_project' in args[0]
        assert 'projects' in args[1]

    @pytest.mark.asyncio
    @patch.dict('os.environ', {}, clear=True)
    @patch('src.server.configure_tools_from_env')
    async def test_default_configuration(self, mock_configure):
        """Test default configuration without env vars."""
        await server.configure_server_from_environment()
        
        # Should not apply filtering
        mock_configure.assert_not_called()


class TestHealthCheckIntegration:
    """Test health check integration."""

    @pytest.mark.asyncio
    @patch('src.server.get_container_info')
    @patch('src.server.get_registry_stats')
    async def test_health_check_healthy_system(self, mock_registry_stats, mock_container_info):
        """Test health check on healthy system."""
        mock_container = Mock()
        mock_client = Mock()
        mock_client.get_client_stats.return_value = {'requests': 100, 'error_rate': 0.01}
        mock_container.gitlab_client.return_value = mock_client
        
        mock_container_info.return_value = {
            'health': {'status': 'healthy', 'errors': []},
            'provider_count': 5
        }
        mock_registry_stats.return_value = {
            'registry_stats': {'total_registrations': 100}
        }
        
        server.container = mock_container
        
        result = await server.perform_health_check()
        
        assert result['status'] == 'healthy'
        assert result['components']['container']['status'] == 'healthy'
        assert result['components']['container']['provider_count'] == 5

    @pytest.mark.asyncio
    @patch('src.server.get_container_info')
    @patch('src.server.get_registry_stats')
    async def test_health_check_degraded_system(self, mock_registry_stats, mock_container_info):
        """Test health check on degraded system."""
        mock_container = Mock()
        mock_client = Mock()
        mock_client.get_client_stats.return_value = {'requests': 100, 'error_rate': 0.5}
        mock_container.gitlab_client.return_value = mock_client
        
        mock_container_info.return_value = {
            'health': {'status': 'degraded', 'errors': ['Cache unavailable']},
            'provider_count': 4
        }
        mock_registry_stats.return_value = {
            'registry_stats': {'total_registrations': 100}
        }
        
        server.container = mock_container
        
        result = await server.perform_health_check()
        
        assert result['status'] == 'unhealthy'
        assert len(result['errors']) > 0

    @pytest.mark.asyncio
    async def test_health_check_no_container(self):
        """Test health check without container."""
        server.container = None
        
        result = await server.perform_health_check()
        
        assert result['status'] == 'unhealthy'
        assert 'Container not initialized' in result['errors']


class TestCleanupIntegration:
    """Test cleanup integration."""

    @pytest.mark.asyncio
    @patch('src.core.container.reset_container_cache')
    async def test_cleanup_with_active_container(self, mock_reset):
        """Test cleanup with active container."""
        mock_container = Mock()
        mock_reset.return_value = {'success': True, 'operations': []}
        
        server.container = mock_container
        
        await server.cleanup_server_resources()
        
        assert server.server_stats['status'] == 'stopped'

    @pytest.mark.asyncio
    @patch('src.core.container.reset_container_cache')
    async def test_cleanup_with_error(self, mock_reset):
        """Test cleanup handles errors gracefully."""
        mock_container = Mock()
        mock_reset.side_effect = Exception("Shutdown error")
        
        server.container = mock_container
        
        # Should not raise exception
        await server.cleanup_server_resources()
        
        assert server.server_stats['status'] == 'stopped'
