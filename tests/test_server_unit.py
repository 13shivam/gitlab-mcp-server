"""Unit tests for server.py functions."""

import pytest
import signal
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from src import server


class TestSignalHandlers:
    """Test signal handling functions."""

    def test_handle_shutdown_signal(self):
        """Test shutdown signal handler."""
        with patch('sys.exit') as mock_exit:
            server.handle_shutdown_signal(signal.SIGINT, None)
            mock_exit.assert_called_once_with(0)
            assert server.server_stats['status'] == 'shutting_down'


class TestServerStats:
    """Test server statistics."""

    def test_server_stats_initialization(self):
        """Test server stats are initialized."""
        assert 'start_time' in server.server_stats
        assert 'requests_handled' in server.server_stats
        assert 'errors_encountered' in server.server_stats
        assert 'status' in server.server_stats

    def test_server_stats_update(self):
        """Test updating server stats."""
        server.server_stats['requests_handled'] = 10
        assert server.server_stats['requests_handled'] == 10


class TestConfigureServerFromEnvironment:
    """Test server configuration from environment."""

    @pytest.mark.asyncio
    @patch.dict('os.environ', {
        'ENABLED_TOOLS': 'tool1,tool2',
        'ENABLED_CATEGORIES': 'projects,issues',
        'ENABLED_PROCESSORS': 'processor1',
        'MCP_TRANSPORT': 'sse',
        'LOG_FILE': '/tmp/test.log'
    })
    @patch('src.server.configure_tools_from_env')
    async def test_configure_with_all_options(self, mock_configure):
        """Test configuration with all environment variables."""
        await server.configure_server_from_environment()
        mock_configure.assert_called_once_with('tool1,tool2', 'projects,issues')

    @pytest.mark.asyncio
    @patch.dict('os.environ', {}, clear=True)
    @patch('src.server.configure_tools_from_env')
    async def test_configure_with_defaults(self, mock_configure):
        """Test configuration with default values."""
        await server.configure_server_from_environment()
        mock_configure.assert_not_called()

    @pytest.mark.asyncio
    @patch.dict('os.environ', {'ENABLED_TOOLS': 'tool1'})
    @patch('src.server.configure_tools_from_env', side_effect=Exception("Config error"))
    async def test_configure_error_handling(self, mock_configure):
        """Test error handling during configuration."""
        with pytest.raises(Exception, match="Config error"):
            await server.configure_server_from_environment()


class TestGitLabConnection:
    """Test GitLab connection testing."""

    @pytest.mark.asyncio
    async def test_gitlab_connection_no_container(self):
        """Test connection test without container."""
        server.container = None
        with pytest.raises(RuntimeError, match="Container not initialized"):
            await server.test_gitlab_connection()

    @pytest.mark.asyncio
    async def test_gitlab_connection_success(self):
        """Test successful GitLab connection."""
        mock_container = Mock()
        mock_client = Mock()
        mock_user = Mock()
        mock_user.name = "Test User"
        mock_user.username = "testuser"
        mock_client.authenticate.return_value = mock_user
        mock_container.gitlab_client.return_value = mock_client
        
        server.container = mock_container
        
        await server.test_gitlab_connection()
        mock_client.authenticate.assert_called_once()

    @pytest.mark.asyncio
    async def test_gitlab_connection_auth_failure(self):
        """Test GitLab connection with auth failure."""
        mock_container = Mock()
        mock_client = Mock()
        mock_client.authenticate.side_effect = Exception("Auth failed")
        mock_container.gitlab_client.return_value = mock_client
        
        server.container = mock_container
        
        # Auth failure is logged as warning, not raised
        await server.test_gitlab_connection()
        mock_client.authenticate.assert_called_once()


class TestLogServerConfiguration:
    """Test server configuration logging."""

    @pytest.mark.asyncio
    async def test_log_config_no_container(self):
        """Test logging without container."""
        server.container = None
        # Should not raise exception
        await server.log_server_configuration()

    @pytest.mark.asyncio
    @patch('src.server.get_container_info')
    @patch('src.server.get_registry_stats')
    async def test_log_config_success(self, mock_registry_stats, mock_container_info):
        """Test successful configuration logging."""
        mock_container = Mock()
        mock_settings = Mock()
        mock_settings.get_profile_config.return_value = {
            'environment': 'test',
            'read_only_mode': True,
            'cache_ttl': 300,
            'gitlab_url': 'https://test.com'
        }
        mock_container.settings.return_value = mock_settings
        
        mock_client = Mock()
        mock_user = Mock()
        mock_user.name = "Test User"
        mock_user.username = "testuser"
        mock_user.email = "test@example.com"
        mock_client.gl.user = mock_user
        mock_container.gitlab_client.return_value = mock_client
        
        mock_container_info.return_value = {
            'health': {'status': 'healthy'},
            'provider_count': 5
        }
        
        mock_registry_stats.return_value = {
            'registry_stats': {'total_registrations': 100}
        }
        
        server.container = mock_container
        
        await server.log_server_configuration()
        
        mock_settings.get_profile_config.assert_called_once()
        mock_container_info.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_config_error_handling(self):
        """Test error handling in configuration logging."""
        mock_container = Mock()
        mock_container.settings.side_effect = Exception("Settings error")
        
        server.container = mock_container
        
        # Should not raise exception
        await server.log_server_configuration()


class TestRegisterToolsWithErrorHandling:
    """Test tool registration."""

    @pytest.mark.asyncio
    async def test_register_tools_no_container(self):
        """Test tool registration without container."""
        server.container = None
        mock_app = Mock()
        
        with pytest.raises(RuntimeError, match="Container not initialized"):
            await server.register_tools_with_error_handling(mock_app)

    @pytest.mark.asyncio
    @patch('src.server.register_all_tools')
    @patch('src.server.get_registry_stats')
    async def test_register_tools_success(self, mock_stats, mock_register):
        """Test successful tool registration."""
        mock_container = Mock()
        mock_container.wire = Mock()
        
        mock_stats.return_value = {
            'registry_stats': {'total_registrations': 100}
        }
        
        server.container = mock_container
        mock_app = Mock()
        
        await server.register_tools_with_error_handling(mock_app)
        
        mock_container.wire.assert_called_once()
        mock_register.assert_called_once_with(mock_app)


class TestCleanupServerResources:
    """Test server cleanup."""

    @pytest.mark.asyncio
    async def test_cleanup_no_container(self):
        """Test cleanup without container."""
        server.container = None
        # Should not raise exception
        await server.cleanup_server_resources()

    @pytest.mark.asyncio
    @patch('src.core.container.reset_container_cache')
    async def test_cleanup_with_container(self, mock_reset):
        """Test cleanup with container."""
        mock_container = Mock()
        mock_reset.return_value = {'success': True, 'operations': []}
        
        server.container = mock_container
        
        await server.cleanup_server_resources()
        
        # Verify cleanup was attempted
        assert server.server_stats['status'] == 'stopped'


class TestPerformHealthCheck:
    """Test health check functionality."""

    @pytest.mark.asyncio
    async def test_health_check_no_container(self):
        """Test health check without container."""
        server.container = None
        
        result = await server.perform_health_check()
        
        assert result['status'] == 'unhealthy'
        assert 'Container not initialized' in result['errors']

    @pytest.mark.asyncio
    @patch('src.server.get_container_info')
    @patch('src.server.get_registry_stats')
    async def test_health_check_success(self, mock_registry_stats, mock_container_info):
        """Test successful health check."""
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

    @pytest.mark.asyncio
    @patch('src.server.get_container_info')
    @patch('src.server.get_registry_stats')
    async def test_health_check_with_warnings(self, mock_registry_stats, mock_container_info):
        """Test health check with warnings."""
        mock_container = Mock()
        mock_client = Mock()
        mock_client.get_client_stats.return_value = {'requests': 100, 'error_rate': 0.01}
        mock_container.gitlab_client.return_value = mock_client
        
        mock_container_info.return_value = {
            'health': {'status': 'healthy', 'errors': ['Warning 1']},
            'provider_count': 5
        }
        mock_registry_stats.return_value = {
            'registry_stats': {'total_registrations': 100}
        }
        
        server.container = mock_container
        
        result = await server.perform_health_check()
        
        assert result['status'] == 'unhealthy'
        assert len(result['errors']) > 0
