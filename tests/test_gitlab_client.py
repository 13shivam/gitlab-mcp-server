"""Unit tests for GitLab client."""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from gitlab.exceptions import (
    GitlabAuthenticationError as SDKAuthError,
    GitlabGetError,
    GitlabCreateError,
    GitlabUpdateError,
    GitlabDeleteError,
    GitlabListError,
    GitlabError
)
from src.gitlab_client import GitLabClient
from src.core.cache import CacheManager
from src.core.rate_limiter import RateLimiter
from src.domain.models import ContentContext
from src.exceptions import (
    GitLabAuthenticationError,
    GitLabNotFoundError,
    GitLabPermissionError,
    GitLabServerError
)


class TestGitLabClientInit:
    """Test GitLabClient initialization."""

    def test_init_valid(self):
        """Test valid initialization."""
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        assert client.url == "https://gitlab.com"
        assert client.timeout == 30

    def test_init_with_options(self):
        """Test initialization with optional parameters."""
        rate_limiter = RateLimiter()
        cache_manager = CacheManager()
        
        client = GitLabClient(
            url="https://gitlab.com",
            token="test-token",
            timeout=60,
            ssl_verify=False,
            rate_limiter=rate_limiter,
            cache_manager=cache_manager,
            retry_attempts=5,
            retry_delay=2.0
        )
        
        assert client.timeout == 60
        assert client.ssl_verify is False
        assert client.rate_limiter == rate_limiter
        assert client.cache_manager == cache_manager
        assert client.retry_attempts == 5
        assert client.retry_delay == 2.0

    def test_init_empty_url(self):
        """Test initialization with empty URL."""
        with pytest.raises(GitLabServerError, match="initialization failed"):
            GitLabClient(url="", token="test-token")

    def test_init_empty_token(self):
        """Test initialization with empty token."""
        with pytest.raises(GitLabServerError, match="initialization failed"):
            GitLabClient(url="https://gitlab.com", token="")

    def test_init_invalid_url_type(self):
        """Test initialization with invalid URL type."""
        with pytest.raises(GitLabServerError, match="initialization failed"):
            GitLabClient(url=123, token="test-token")

    def test_init_strips_whitespace(self):
        """Test initialization strips whitespace."""
        client = GitLabClient(url="  https://gitlab.com  ", token="  test-token  ")
        assert client.url == "https://gitlab.com"

    def test_init_negative_timeout(self):
        """Test initialization with negative timeout."""
        client = GitLabClient(url="https://gitlab.com", token="test-token", timeout=-5)
        assert client.timeout == 1  # Should be clamped to minimum

    def test_init_stats_initialized(self):
        """Test stats are initialized."""
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        assert client._stats['requests'] == 0
        assert client._stats['cache_hits'] == 0
        assert 'created_at' in client._stats


class TestGitLabClientStats:
    """Test GitLabClient statistics tracking."""

    @pytest.fixture
    def client(self):
        return GitLabClient(url="https://gitlab.com", token="test-token")

    def test_update_stats_basic(self, client):
        """Test basic stats update."""
        client._update_stats('test_op', execution_time=1.5)
        assert client._stats['requests'] == 1
        assert client._stats['total_time'] == 1.5

    def test_update_stats_error(self, client):
        """Test stats update with error."""
        client._update_stats('test_op', error=True)
        assert client._stats['errors'] == 1

    def test_update_stats_cache_hit(self, client):
        """Test stats update with cache hit."""
        client._update_stats('test_op', cache_hit=True)
        assert client._stats['cache_hits'] == 1

    def test_update_stats_cache_miss(self, client):
        """Test stats update with cache miss."""
        client._update_stats('test_op', cache_hit=False)
        assert client._stats['cache_misses'] == 1


class TestGitLabClientCaching:
    """Test GitLabClient caching functionality."""

    @pytest.fixture
    def client_with_cache(self):
        cache_manager = CacheManager(ttl=60)
        return GitLabClient(
            url="https://gitlab.com",
            token="test-token",
            cache_manager=cache_manager
        )

    def test_get_cached_or_fetch_cache_hit(self, client_with_cache):
        """Test cache hit scenario."""
        client_with_cache.cache_manager.set("test_key", "cached_value")
        
        fetch_func = Mock(return_value="fetched_value")
        result = client_with_cache._get_cached_or_fetch("test_key", fetch_func)
        
        assert result == "cached_value"
        fetch_func.assert_not_called()

    def test_get_cached_or_fetch_cache_miss(self, client_with_cache):
        """Test cache miss scenario."""
        fetch_func = Mock(return_value="fetched_value")
        result = client_with_cache._get_cached_or_fetch("test_key", fetch_func)
        
        assert result == "fetched_value"
        fetch_func.assert_called_once()

    def test_get_cached_or_fetch_no_cache_manager(self):
        """Test without cache manager."""
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        fetch_func = Mock(return_value="fetched_value")
        
        result = client._get_cached_or_fetch("test_key", fetch_func)
        
        assert result == "fetched_value"
        fetch_func.assert_called_once()

    def test_get_cached_or_fetch_cache_error(self, client_with_cache):
        """Test cache error handling."""
        client_with_cache.cache_manager.get = Mock(side_effect=Exception("Cache error"))
        fetch_func = Mock(return_value="fetched_value")
        
        result = client_with_cache._get_cached_or_fetch("test_key", fetch_func)
        
        assert result == "fetched_value"


class TestGitLabClientRateLimiting:
    """Test GitLabClient rate limiting."""

    @pytest.fixture
    def client_with_limiter(self):
        rate_limiter = RateLimiter(requests_per_window=10, window_seconds=60)
        return GitLabClient(
            url="https://gitlab.com",
            token="test-token",
            rate_limiter=rate_limiter
        )

    @pytest.mark.asyncio
    async def test_rate_limited_call_success(self, client_with_limiter):
        """Test successful rate limited call."""
        func = Mock(return_value="result")
        result = await client_with_limiter._rate_limited_call(func, "arg1", key="value")
        
        assert result == "result"
        func.assert_called_once_with("arg1", key="value")

    @pytest.mark.asyncio
    async def test_rate_limited_call_no_limiter(self):
        """Test rate limited call without limiter."""
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        func = Mock(return_value="result")
        
        result = await client._rate_limited_call(func)
        
        assert result == "result"


class TestGitLabClientContentProcessing:
    """Test GitLabClient content processing."""

    @pytest.fixture
    def client(self):
        return GitLabClient(url="https://gitlab.com", token="test-token")

    @pytest.mark.asyncio
    async def test_process_content_basic(self, client):
        """Test basic content processing."""
        content = "Test content with #123"
        result_content, result_context = await client._process_content(content)
        
        assert isinstance(result_content, str)
        assert isinstance(result_context, ContentContext)

    @pytest.mark.asyncio
    async def test_process_content_empty(self, client):
        """Test processing empty content."""
        result_content, result_context = await client._process_content("")
        
        assert result_content == ""
        assert isinstance(result_context, ContentContext)

    @pytest.mark.asyncio
    async def test_process_content_none(self, client):
        """Test processing None content."""
        result_content, result_context = await client._process_content(None)
        
        assert result_content == ""
        assert isinstance(result_context, ContentContext)

    @pytest.mark.asyncio
    async def test_process_content_oversized(self, client):
        """Test processing oversized content."""
        large_content = "x" * 2000000  # Exceeds MAX_CONTENT_LENGTH
        result_content, result_context = await client._process_content(large_content)
        
        assert len(result_content) <= client.MAX_CONTENT_LENGTH


class TestGitLabClientErrorHandling:
    """Test GitLabClient error handling."""

    @pytest.fixture
    def client(self):
        return GitLabClient(url="https://gitlab.com", token="test-token")

    def test_handle_gitlab_error_auth(self, client):
        """Test handling authentication error."""
        error = SDKAuthError("Auth failed")
        
        with pytest.raises(GitLabAuthenticationError, match="Authentication failed"):
            client._handle_gitlab_error(error, "test_operation")

    def test_handle_gitlab_error_not_found(self, client):
        """Test handling 404 error."""
        error = GitlabGetError("404 Not Found")
        
        with pytest.raises(GitLabNotFoundError, match="Resource not found"):
            client._handle_gitlab_error(error, "test_operation")

    def test_handle_gitlab_error_permission(self, client):
        """Test handling 403 error."""
        error = GitlabGetError("403 Forbidden")
        
        with pytest.raises(GitLabPermissionError, match="Permission denied"):
            client._handle_gitlab_error(error, "test_operation")

    def test_handle_gitlab_error_create(self, client):
        """Test handling create error."""
        error = GitlabCreateError("Create failed")
        
        with pytest.raises(GitLabServerError, match="Modification operation failed"):
            client._handle_gitlab_error(error, "test_operation")

    def test_handle_gitlab_error_list(self, client):
        """Test handling list error."""
        error = GitlabListError("List failed")
        
        with pytest.raises(GitLabServerError, match="List operation failed"):
            client._handle_gitlab_error(error, "test_operation")


class TestGitLabClientProjectIdConversion:
    """Test GitLabClient project ID conversion."""

    @pytest.fixture
    def client(self):
        return GitLabClient(url="https://gitlab.com", token="test-token")

    def test_safe_project_id_conversion_int(self, client):
        """Test conversion with integer."""
        numeric_id, path = client._safe_project_id_conversion(123)
        assert numeric_id == 123
        assert path is None

    def test_safe_project_id_conversion_numeric_string(self, client):
        """Test conversion with numeric string."""
        numeric_id, path = client._safe_project_id_conversion("456")
        assert numeric_id == 456
        assert path is None

    def test_safe_project_id_conversion_path(self, client):
        """Test conversion with project path."""
        numeric_id, path = client._safe_project_id_conversion("group/project")
        assert numeric_id is None
        assert path == "group/project"

    def test_safe_project_id_conversion_none(self, client):
        """Test conversion with None."""
        numeric_id, path = client._safe_project_id_conversion(None)
        assert numeric_id is None
        assert path is None

    def test_safe_project_id_conversion_invalid_type(self, client):
        """Test conversion with invalid type."""
        numeric_id, path = client._safe_project_id_conversion([1, 2, 3])
        assert numeric_id is None
        assert isinstance(path, str)

    def test_safe_project_id_conversion_exception(self, client):
        """Test conversion with exception during processing."""
        # Test with an object that causes exception during int() conversion
        class BadObject:
            def __int__(self):
                raise ValueError("Cannot convert to int")
        
        bad_obj = BadObject()
        numeric_id, path = client._safe_project_id_conversion(bad_obj)
        assert numeric_id is None
        assert isinstance(path, str)


class TestGitLabClientAuthenticate:
    """Test GitLabClient authenticate method."""

    @patch('gitlab.Gitlab')
    def test_authenticate_success(self, mock_gitlab_class):
        """Test successful authentication."""
        mock_gl = Mock()
        mock_user = Mock()
        mock_user.name = "Test User"
        mock_gl.user = mock_user
        mock_gl.auth = Mock()
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        user = client.authenticate()
        
        assert user == mock_user
        mock_gl.auth.assert_called_once()

    @patch('gitlab.Gitlab')
    def test_authenticate_auth_error(self, mock_gitlab_class):
        """Test authentication failure."""
        mock_gl = Mock()
        mock_gl.auth = Mock(side_effect=SDKAuthError("Invalid token"))
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabAuthenticationError, match="Invalid token"):
            client.authenticate()

    @patch('gitlab.Gitlab')
    def test_authenticate_gitlab_error(self, mock_gitlab_class):
        """Test GitLab server error during authentication."""
        mock_gl = Mock()
        mock_gl.auth = Mock(side_effect=GitlabError("Server error"))
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError, match="Server error"):
            client.authenticate()

    @patch('gitlab.Gitlab')
    def test_authenticate_unexpected_error(self, mock_gitlab_class):
        """Test unexpected error during authentication."""
        mock_gl = Mock()
        mock_gl.auth = Mock(side_effect=Exception("Unexpected error"))
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError, match="Authentication failed"):
            client.authenticate()


class TestGitLabClientGetProjects:
    """Test GitLabClient get_projects method."""

    @pytest.fixture
    def client(self):
        return GitLabClient(url="https://gitlab.com", token="test-token")

    @pytest.fixture
    def client_with_cache(self):
        cache_manager = CacheManager(ttl=60)
        return GitLabClient(
            url="https://gitlab.com",
            token="test-token",
            cache_manager=cache_manager
        )

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_projects_success(self, mock_gitlab_class):
        """Test successful get_projects."""
        mock_project = Mock()
        mock_project.asdict.return_value = {"id": 1, "name": "test"}
        
        mock_gl = Mock()
        mock_gl.projects.list.return_value = [mock_project]
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        result = await client.get_projects()
        
        assert result == [{"id": 1, "name": "test"}]

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_projects_with_cache(self, mock_gitlab_class):
        """Test get_projects with caching."""
        mock_project = Mock()
        mock_project.asdict.return_value = {"id": 1, "name": "test"}
        
        mock_gl = Mock()
        mock_gl.projects.list.return_value = [mock_project]
        mock_gitlab_class.return_value = mock_gl
        
        cache_manager = CacheManager(ttl=60)
        client = GitLabClient(
            url="https://gitlab.com",
            token="test-token",
            cache_manager=cache_manager
        )
        
        result = await client.get_projects(owned=True)
        assert result == [{"id": 1, "name": "test"}]
        
        # Second call should use cache
        mock_gl.projects.list.reset_mock()
        result2 = await client.get_projects(owned=True)
        assert result2 == [{"id": 1, "name": "test"}]
        mock_gl.projects.list.assert_not_called()

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_projects_gitlab_error(self, mock_gitlab_class):
        """Test get_projects with GitLab error."""
        mock_gl = Mock()
        mock_gl.projects.list.side_effect = GitlabGetError("API error")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError):
            await client.get_projects()

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_projects_unexpected_error(self, mock_gitlab_class):
        """Test get_projects with unexpected error."""
        mock_gl = Mock()
        mock_gl.projects.list.side_effect = Exception("Unexpected error")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError, match="Failed to get projects"):
            await client.get_projects()


class TestGitLabClientGetProject:
    """Test GitLabClient get_project method."""

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_project_success(self, mock_gitlab_class):
        """Test successful get_project."""
        mock_project = Mock()
        mock_project.asdict.return_value = {"id": 1, "name": "test"}
        
        mock_gl = Mock()
        mock_gl.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        result = await client.get_project(1)
        
        assert result == {"id": 1, "name": "test"}

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_project_not_found(self, mock_gitlab_class):
        """Test get_project with 404 error."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = GitlabGetError("404 Not Found")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabNotFoundError, match="Project 1 not found"):
            await client.get_project(1)

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_project_with_cache(self, mock_gitlab_class):
        """Test get_project with caching."""
        mock_project = Mock()
        mock_project.asdict.return_value = {"id": 1, "name": "test"}
        
        mock_gl = Mock()
        mock_gl.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gl
        
        cache_manager = CacheManager(ttl=60)
        client = GitLabClient(
            url="https://gitlab.com",
            token="test-token",
            cache_manager=cache_manager
        )
        
        result = await client.get_project(1)
        assert result == {"id": 1, "name": "test"}

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_project_permission_error(self, mock_gitlab_class):
        """Test get_project with permission error."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = GitLabPermissionError("Permission denied")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabPermissionError):
            await client.get_project(1)

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_project_gitlab_error(self, mock_gitlab_class):
        """Test get_project with GitLab error."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = GitlabGetError("500 Server Error")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError):
            await client.get_project(1)

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_project_unexpected_error(self, mock_gitlab_class):
        """Test get_project with unexpected error."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = Exception("Unexpected error")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError, match="Failed to get project"):
            await client.get_project(1)


class TestGitLabClientGetMergeRequests:
    """Test GitLabClient get_merge_requests method."""

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_merge_requests_success(self, mock_gitlab_class):
        """Test successful get_merge_requests."""
        mock_mr = Mock()
        mock_mr.asdict.return_value = {"iid": 1, "title": "Test MR", "description": "Test description"}
        
        mock_project = Mock()
        mock_project.mergerequests.list.return_value = [mock_mr]
        
        mock_gl = Mock()
        mock_gl.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        result = await client.get_merge_requests(1)
        
        assert len(result) == 1
        assert result[0]["iid"] == 1

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_merge_requests_project_not_found(self, mock_gitlab_class):
        """Test get_merge_requests with project not found."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = GitlabGetError("404 Not Found")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabNotFoundError, match="Project 1 not found"):
            await client.get_merge_requests(1)

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_merge_requests_processing_error(self, mock_gitlab_class):
        """Test get_merge_requests with content processing error."""
        mock_mr = Mock()
        mock_mr.asdict.return_value = {"iid": 1, "title": "Test MR", "description": "Test description"}
        mock_mr.get.return_value = 1
        
        mock_project = Mock()
        mock_project.mergerequests.list.return_value = [mock_mr]
        
        mock_gl = Mock()
        mock_gl.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        # Mock content processing to fail
        with patch.object(client, '_process_content', side_effect=Exception("Processing error")):
            result = await client.get_merge_requests(1)
            
        # Should still return the MR even if processing fails
        assert len(result) == 1
        assert result[0]["iid"] == 1

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_merge_requests_gitlab_error(self, mock_gitlab_class):
        """Test get_merge_requests with GitLab error."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = GitlabGetError("500 Server Error")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError):
            await client.get_merge_requests(1)

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_merge_requests_other_gitlab_error(self, mock_gitlab_class):
        """Test get_merge_requests with other GitLab error."""
        mock_project = Mock()
        mock_project.mergerequests.list.side_effect = GitlabListError("List error")
        
        mock_gl = Mock()
        mock_gl.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError):
            await client.get_merge_requests(1)

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_merge_requests_unexpected_error(self, mock_gitlab_class):
        """Test get_merge_requests with unexpected error."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = Exception("Unexpected error")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError, match="Failed to get merge requests"):
            await client.get_merge_requests(1)


class TestGitLabClientGetIssues:
    """Test GitLabClient get_issues method."""

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_issues_success(self, mock_gitlab_class):
        """Test successful get_issues."""
        mock_issue = Mock()
        mock_issue.asdict.return_value = {"iid": 1, "title": "Test Issue", "description": "Test description"}
        
        mock_project = Mock()
        mock_project.issues.list.return_value = [mock_issue]
        
        mock_gl = Mock()
        mock_gl.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        result = await client.get_issues(1)
        
        assert len(result) == 1
        assert result[0]["iid"] == 1

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_issues_project_not_found(self, mock_gitlab_class):
        """Test get_issues with project not found."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = GitlabGetError("404 Not Found")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabNotFoundError, match="Project 1 not found"):
            await client.get_issues(1)

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_issues_processing_error(self, mock_gitlab_class):
        """Test get_issues with content processing error."""
        mock_issue = Mock()
        mock_issue.asdict.return_value = {"iid": 1, "title": "Test Issue", "description": "Test description"}
        mock_issue.get.return_value = 1
        
        mock_project = Mock()
        mock_project.issues.list.return_value = [mock_issue]
        
        mock_gl = Mock()
        mock_gl.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        # Mock content processing to fail
        with patch.object(client, '_process_content', side_effect=Exception("Processing error")):
            result = await client.get_issues(1)
            
        # Should still return the issue even if processing fails
        assert len(result) == 1
        assert result[0]["iid"] == 1

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_issues_gitlab_error(self, mock_gitlab_class):
        """Test get_issues with GitLab error."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = GitlabGetError("500 Server Error")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError):
            await client.get_issues(1)

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_issues_other_gitlab_error(self, mock_gitlab_class):
        """Test get_issues with other GitLab error."""
        mock_project = Mock()
        mock_project.issues.list.side_effect = GitlabListError("List error")
        
        mock_gl = Mock()
        mock_gl.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError):
            await client.get_issues(1)

    @pytest.mark.asyncio
    @patch('gitlab.Gitlab')
    async def test_get_issues_unexpected_error(self, mock_gitlab_class):
        """Test get_issues with unexpected error."""
        mock_gl = Mock()
        mock_gl.projects.get.side_effect = Exception("Unexpected error")
        mock_gitlab_class.return_value = mock_gl
        
        client = GitLabClient(url="https://gitlab.com", token="test-token")
        
        with pytest.raises(GitLabServerError, match="Failed to get issues"):
            await client.get_issues(1)


class TestGitLabClientAdditionalMethods:
    """Test additional GitLabClient methods."""

    @pytest.fixture
    def client(self):
        return GitLabClient(url="https://gitlab.com", token="test-token")

    def test_get_client_stats(self, client):
        """Test get_client_stats method."""
        # Add some stats
        client._stats['requests'] = 10
        client._stats['cache_hits'] = 3
        client._stats['cache_misses'] = 7
        client._stats['errors'] = 2
        client._stats['total_time'] = 15.0
        
        stats = client.get_client_stats()
        
        assert stats['requests'] == 10
        assert stats['cache_hit_rate'] == 0.3
        assert stats['error_rate'] == 0.2
        assert stats['avg_request_time'] == 1.5
        assert 'uptime' in stats

    def test_get_client_stats_zero_division(self, client):
        """Test get_client_stats with zero values."""
        stats = client.get_client_stats()
        
        assert stats['cache_hit_rate'] == 0.0
        assert stats['error_rate'] == 0.0
        assert stats['avg_request_time'] == 0.0

    def test_get_client_stats_error(self, client):
        """Test get_client_stats with error."""
        # Corrupt stats to cause error
        client._stats = None
        
        stats = client.get_client_stats()
        assert 'error' in stats

    def test_reset_stats(self, client):
        """Test reset_stats method."""
        # Add some stats
        client._stats['requests'] = 10
        client._stats['errors'] = 5
        
        client.reset_stats()
        
        assert client._stats['requests'] == 0
        assert client._stats['errors'] == 0

    def test_reset_stats_error(self, client):
        """Test reset_stats with error."""
        # Corrupt stats to cause error
        client._stats = None
        
        # Should not raise exception
        client.reset_stats()

    def test_getattr_success(self, client):
        """Test __getattr__ delegation."""
        # Should delegate to underlying GitLab client
        assert hasattr(client, 'gl')
        result = client.users  # This should delegate to client.gl.users
        assert result is not None

    def test_getattr_missing_attribute(self, client):
        """Test __getattr__ with missing attribute."""
        with pytest.raises(AttributeError, match="has no attribute 'nonexistent'"):
            _ = client.nonexistent

    def test_repr(self, client):
        """Test __repr__ method."""
        repr_str = repr(client)
        assert "GitLabClient" in repr_str
        assert "https://gitlab.com" in repr_str
        assert "timeout=30" in repr_str


class TestGitLabClientAdvancedErrorHandling:
    """Test advanced error handling scenarios."""

    @pytest.fixture
    def client(self):
        return GitLabClient(url="https://gitlab.com", token="test-token")

    def test_handle_gitlab_error_update(self, client):
        """Test handling update error."""
        error = GitlabUpdateError("Update failed")
        
        with pytest.raises(GitLabServerError, match="Modification operation failed"):
            client._handle_gitlab_error(error, "test_operation")

    def test_handle_gitlab_error_delete(self, client):
        """Test handling delete error."""
        error = GitlabDeleteError("Delete failed")
        
        with pytest.raises(GitLabServerError, match="Modification operation failed"):
            client._handle_gitlab_error(error, "test_operation")

    def test_handle_gitlab_error_create_permission(self, client):
        """Test handling create permission error."""
        error = GitlabCreateError("403 Forbidden")
        
        with pytest.raises(GitLabPermissionError, match="Permission denied"):
            client._handle_gitlab_error(error, "test_operation")

    def test_handle_gitlab_error_generic(self, client):
        """Test handling generic GitLab error."""
        error = GitlabError("Generic error")
        
        with pytest.raises(GitLabServerError, match="GitLab API error"):
            client._handle_gitlab_error(error, "test_operation")

    def test_handle_gitlab_error_with_resource_id(self, client):
        """Test handling error with resource ID."""
        error = GitlabGetError("404 Not Found")
        
        with pytest.raises(GitLabNotFoundError, match="Resource not found for test_operation resource123"):
            client._handle_gitlab_error(error, "test_operation", "resource123")


class TestGitLabClientRateLimitingAdvanced:
    """Test advanced rate limiting scenarios."""

    @pytest.fixture
    def client_with_limiter(self):
        rate_limiter = RateLimiter(requests_per_window=10, window_seconds=60)
        return GitLabClient(
            url="https://gitlab.com",
            token="test-token",
            rate_limiter=rate_limiter,
            retry_attempts=2,
            retry_delay=0.1
        )

    @pytest.mark.asyncio
    async def test_rate_limited_call_with_retries(self, client_with_limiter):
        """Test rate limited call with retry logic."""
        call_count = 0
        
        def failing_func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise GitlabError("Temporary error")
            return "success"
        
        result = await client_with_limiter._rate_limited_call(failing_func)
        
        assert result == "success"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_rate_limited_call_all_retries_fail(self, client_with_limiter):
        """Test rate limited call when all retries fail."""
        def always_failing_func():
            raise GitlabError("Persistent error")
        
        with pytest.raises(GitlabError, match="Persistent error"):
            await client_with_limiter._rate_limited_call(always_failing_func)

    @pytest.mark.asyncio
    async def test_rate_limited_call_unexpected_error(self, client_with_limiter):
        """Test rate limited call with unexpected error."""
        def error_func():
            raise Exception("Unexpected error")
        
        with pytest.raises(Exception, match="Unexpected error"):
            await client_with_limiter._rate_limited_call(error_func)


class TestGitLabClientCachingAdvanced:
    """Test advanced caching scenarios."""

    @pytest.fixture
    def client_with_cache(self):
        cache_manager = CacheManager(ttl=60)
        return GitLabClient(
            url="https://gitlab.com",
            token="test-token",
            cache_manager=cache_manager
        )

    def test_get_cached_or_fetch_cache_set_error(self, client_with_cache):
        """Test cache set error handling."""
        client_with_cache.cache_manager.set = Mock(side_effect=Exception("Cache set error"))
        fetch_func = Mock(return_value="fetched_value")
        
        result = client_with_cache._get_cached_or_fetch("test_key", fetch_func)
        
        assert result == "fetched_value"
        fetch_func.assert_called_once()

    def test_get_cached_or_fetch_fetch_error(self, client_with_cache):
        """Test fetch function error handling."""
        fetch_func = Mock(side_effect=Exception("Fetch error"))
        
        with pytest.raises(Exception, match="Fetch error"):
            client_with_cache._get_cached_or_fetch("test_key", fetch_func)


class TestGitLabClientContentProcessingAdvanced:
    """Test advanced content processing scenarios."""

    @pytest.fixture
    def client(self):
        return GitLabClient(url="https://gitlab.com", token="test-token")

    @pytest.mark.asyncio
    async def test_process_content_with_context(self, client):
        """Test content processing with context."""
        content = "Test content"
        context = ContentContext(project_id=1)
        
        result_content, result_context = await client._process_content(content, context)
        
        assert isinstance(result_content, str)
        assert isinstance(result_context, ContentContext)

    @pytest.mark.asyncio
    async def test_process_content_pipeline_error(self, client):
        """Test content processing with pipeline error."""
        content = "Test content"
        
        # Mock pipeline to fail
        with patch.object(client.content_pipeline, 'process', side_effect=Exception("Pipeline error")):
            result_content, result_context = await client._process_content(content)
            
        # Should return original content on error
        assert result_content == content
        assert isinstance(result_context, ContentContext)

    def test_update_stats_error_handling(self, client):
        """Test stats update error handling."""
        # Corrupt stats to cause error
        original_stats = client._stats
        client._stats = None
        
        # Should not raise exception
        client._update_stats('test_op')
        
        # Restore stats
        client._stats = original_stats


class TestGitLabClientInitAdvanced:
    """Test advanced initialization scenarios."""

    @patch('gitlab.Gitlab')
    def test_init_gitlab_client_error(self, mock_gitlab_class):
        """Test initialization with GitLab client error."""
        mock_gitlab_class.side_effect = Exception("GitLab init error")
        
        with pytest.raises(GitLabServerError, match="GitLab client initialization failed"):
            GitLabClient(url="https://gitlab.com", token="test-token")
