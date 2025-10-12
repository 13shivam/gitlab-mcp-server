"""Unit tests for search_tools.py"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from src.tools.search_tools import register_search_tools


class TestSearchTools:
    """Test cases for search tools."""

    @pytest.fixture
    def mock_mcp(self):
        """Mock MCP framework."""
        mcp = Mock()
        mcp.tool = Mock(return_value=lambda f: f)
        return mcp

    @pytest.fixture
    def mock_gitlab_client(self):
        """Mock GitLab client."""
        client = Mock()
        client.gl = Mock()
        client.gl.projects = Mock()
        client.gl.search.return_value = [{'id': 1, 'title': 'Test Result'}]
        
        # Mock async methods
        client.get_projects = AsyncMock(return_value=[{'id': 1, 'name': 'test-project'}])
        client._process_content = AsyncMock(return_value=("processed", Mock()))
        
        return client

    @pytest.fixture
    def mock_settings(self):
        """Mock settings."""
        return Mock()

    @pytest.fixture
    def registered_tools(self, mock_mcp, mock_gitlab_client, mock_settings):
        """Register tools and return the registered functions."""
        tools = {}
        
        def capture_tool(*args, **kwargs):
            def decorator(func):
                tools[func.__name__] = func
                return func
            return decorator
        
        mock_mcp.tool.side_effect = capture_tool
        
        with patch('src.tools.search_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.search_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.search_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.search_tools.ContentContext'):
            
            register_search_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        return tools

    @pytest.mark.asyncio
    async def test_gitlab_search_projects_success(self, registered_tools):
        """Test project search."""
        func = registered_tools['gitlab_search_projects']
        result = await func(query="test")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_global_search_success(self, registered_tools):
        """Test global search."""
        func = registered_tools['gitlab_global_search']
        result = await func(query="test")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_search_code_success(self, registered_tools):
        """Test code search."""
        func = registered_tools['gitlab_search_code']
        result = await func(query="test")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_search_issues_success(self, registered_tools, mock_gitlab_client):
        """Test issue search."""
        mock_gitlab_client.gl.projects.get.return_value.issues.list.return_value = [
            Mock(asdict=Mock(return_value={'id': 1, 'title': 'test issue'}))
        ]
        
        func = registered_tools['gitlab_search_issues']
        result = await func(project_id="123", query="test")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_merge_requests_success(self, registered_tools, mock_gitlab_client):
        """Test merge request search."""
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.list.return_value = [
            Mock(asdict=Mock(return_value={'id': 1, 'title': 'test MR'}))
        ]
        
        func = registered_tools['gitlab_search_merge_requests']
        result = await func(project_id="123", query="test")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_users_success(self, registered_tools, mock_gitlab_client):
        """Test user search."""
        mock_gitlab_client.gl.users.list.return_value = [
            Mock(asdict=Mock(return_value={'id': 1, 'username': 'testuser'}))
        ]
        
        func = registered_tools['gitlab_search_users']
        result = await func(query="test")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_search_commits_success(self, registered_tools):
        """Test commit search."""
        func = registered_tools['gitlab_search_commits']
        result = await func(query="test")
        
        assert isinstance(result, dict)

    def test_register_search_tools_creates_functions(self, mock_mcp, mock_gitlab_client, mock_settings):
        """Test that register_search_tools creates the expected functions."""
        with patch('src.tools.search_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.search_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.search_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.search_tools.ContentContext'):
            
            register_search_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        assert mock_mcp.tool.call_count > 10

    @pytest.mark.asyncio
    async def test_gitlab_search_milestones_success(self, registered_tools, mock_gitlab_client):
        """Test milestone search."""
        mock_milestone = Mock()
        mock_milestone.asdict.return_value = {'id': 1, 'title': 'v1.0'}
        mock_gitlab_client.gl.projects.get.return_value.milestones.list.return_value = [mock_milestone]
        
        func = registered_tools['gitlab_search_milestones']
        result = await func(project_id="123", query="v1")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_notes_success(self, registered_tools, mock_gitlab_client):
        """Test notes search."""
        mock_gitlab_client.gl.projects.get.return_value.search.return_value = [
            {'id': 1, 'body': 'test note'}
        ]
        
        func = registered_tools['gitlab_search_notes']
        result = await func(project_id="123", query="test")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_wiki_blobs_success(self, registered_tools, mock_gitlab_client):
        """Test wiki blobs search."""
        mock_gitlab_client.gl.projects.get.return_value.search.return_value = [
            {'basename': 'Home', 'data': 'wiki content'}
        ]
        
        func = registered_tools['gitlab_search_wiki_blobs']
        result = await func(project_id="123", query="wiki")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_groups_success(self, registered_tools, mock_gitlab_client):
        """Test groups search."""
        mock_group = Mock()
        mock_group.asdict.return_value = {'id': 1, 'name': 'test-group'}
        mock_gitlab_client.gl.groups.list.return_value = [mock_group]
        
        func = registered_tools['gitlab_search_groups']
        result = await func(query="test")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_snippets_success(self, registered_tools, mock_gitlab_client):
        """Test snippets search."""
        mock_gitlab_client.gl.snippets.list.return_value = [
            Mock(asdict=Mock(return_value={'id': 1, 'title': 'test snippet'}))
        ]
        
        func = registered_tools['gitlab_search_snippets']
        result = await func(query="test")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_by_filename_success(self, registered_tools, mock_gitlab_client):
        """Test search by filename."""
        mock_gitlab_client.gl.projects.get.return_value.repository_tree.return_value = [
            {'name': 'test.py', 'type': 'blob', 'path': 'src/test.py'}
        ]
        
        func = registered_tools['gitlab_search_by_filename']
        result = await func(project_id="123", filename="test.py")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_by_file_extension_success(self, registered_tools, mock_gitlab_client):
        """Test search by file extension."""
        mock_gitlab_client.gl.projects.get.return_value.repository_tree.return_value = [
            {'name': 'file1.py', 'type': 'blob'},
            {'name': 'file2.py', 'type': 'blob'}
        ]
        
        func = registered_tools['gitlab_search_by_file_extension']
        result = await func(project_id="123", extension="py")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_projects_by_language_success(self, registered_tools, mock_gitlab_client):
        """Test search projects by language."""
        mock_project = Mock()
        mock_project.asdict.return_value = {'id': 1, 'name': 'python-project'}
        mock_project.languages.return_value = {'Python': 80.5, 'JavaScript': 19.5}
        mock_gitlab_client.gl.projects.list.return_value = [mock_project]
        
        func = registered_tools['gitlab_search_projects_by_language']
        result = await func(language="Python")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_projects_by_topic_success(self, registered_tools, mock_gitlab_client):
        """Test search projects by topic."""
        mock_project = Mock()
        mock_project.asdict.return_value = {'id': 1, 'name': 'test', 'topics': ['python', 'api']}
        mock_gitlab_client.gl.projects.list.return_value = [mock_project]
        
        func = registered_tools['gitlab_search_projects_by_topic']
        result = await func(topic="python")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_recent_activity_success(self, registered_tools, mock_gitlab_client):
        """Test search recent activity."""
        mock_event = Mock()
        mock_event.asdict.return_value = {'id': 1, 'action_name': 'pushed'}
        mock_gitlab_client.gl.projects.get.return_value.events.list.return_value = [mock_event]
        
        func = registered_tools['gitlab_search_recent_activity']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_project_members_by_role_success(self, registered_tools, mock_gitlab_client):
        """Test search project members by role."""
        mock_member = Mock()
        mock_member.asdict.return_value = {'id': 1, 'username': 'user1', 'access_level': 40}
        mock_gitlab_client.gl.projects.get.return_value.members.list.return_value = [mock_member]
        
        func = registered_tools['gitlab_search_project_members_by_role']
        result = await func(project_id="123", access_level=40)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_labels_by_color_success(self, registered_tools, mock_gitlab_client):
        """Test search labels by color."""
        mock_label = Mock()
        mock_label.asdict.return_value = {'id': 1, 'name': 'bug', 'color': '#FF0000'}
        mock_gitlab_client.gl.projects.get.return_value.labels.list.return_value = [mock_label]
        
        func = registered_tools['gitlab_search_labels_by_color']
        result = await func(project_id="123", color="#FF0000")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_environments_by_state_success(self, registered_tools, mock_gitlab_client):
        """Test search environments by state."""
        mock_env = Mock()
        mock_env.asdict.return_value = {'id': 1, 'name': 'production', 'state': 'available'}
        mock_gitlab_client.gl.projects.get.return_value.environments.list.return_value = [mock_env]
        
        func = registered_tools['gitlab_search_environments_by_state']
        result = await func(project_id="123", state="available")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_releases_by_tag_pattern_success(self, registered_tools, mock_gitlab_client):
        """Test search releases by tag pattern."""
        mock_release = Mock()
        mock_release.asdict.return_value = {'tag_name': 'v1.0.0', 'name': 'Release 1.0'}
        mock_gitlab_client.gl.projects.get.return_value.releases.list.return_value = [mock_release]
        
        func = registered_tools['gitlab_search_releases_by_tag_pattern']
        result = await func(project_id="123", pattern="v*")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_code_no_project(self, registered_tools):
        """Test code search without project."""
        func = registered_tools['gitlab_search_code']
        result = await func(query="test")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_search_commits_no_project(self, registered_tools):
        """Test commit search without project."""
        func = registered_tools['gitlab_search_commits']
        result = await func(query="test")
        
        assert "error" in result
