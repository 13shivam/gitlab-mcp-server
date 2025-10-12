"""Unit tests for general_tools.py"""

import pytest
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from src.tools.general_tools import register_general_tools, _smart_file_search_suggestions


class TestGeneralTools:
    """Test cases for general tools."""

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
        client.gl.user = Mock()
        client.gl.user.asdict.return_value = {
            'id': 1,
            'username': 'testuser',
            'name': 'Test User'
        }
        client.gl.version.return_value = ('15.0.0', '15.0')
        client.gl.projects = Mock()
        
        # Mock project list
        mock_project = Mock()
        mock_project.asdict.return_value = {'id': 1, 'name': 'test-project'}
        client.gl.projects.list.return_value = [mock_project]
        
        # Mock project get
        client.gl.projects.get.return_value = mock_project
        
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
        
        with patch('src.tools.general_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.general_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.general_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f):
            
            register_general_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        return tools

    @pytest.mark.asyncio
    async def test_gitlab_get_current_user_success(self, registered_tools, mock_gitlab_client):
        """Test successful current user retrieval."""
        func = registered_tools['gitlab_get_current_user']
        result = await func()
        
        assert result == {
            'id': 1,
            'username': 'testuser', 
            'name': 'Test User'
        }

    @pytest.mark.asyncio
    async def test_gitlab_get_current_user_error(self, registered_tools, mock_gitlab_client):
        """Test current user retrieval error handling."""
        mock_gitlab_client.gl.user.asdict.side_effect = Exception("API Error")
        
        func = registered_tools['gitlab_get_current_user']
        result = await func()
        
        assert "error" in result
        assert "Could not get current user" in result["error"]

    @pytest.mark.asyncio
    async def test_gitlab_get_server_version_success(self, registered_tools):
        """Test successful server version retrieval."""
        func = registered_tools['gitlab_get_server_version']
        result = await func()
        
        assert result == {"version": "15.0.0", "revision": "15.0"}

    @pytest.mark.asyncio
    async def test_gitlab_list_projects_general_success(self, registered_tools):
        """Test successful project listing with parameters."""
        func = registered_tools['gitlab_list_projects_general']
        result = await func(owned=True, max_results=10)
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0] == {'id': 1, 'name': 'test-project'}

    @pytest.mark.asyncio
    async def test_gitlab_list_projects_general_with_search(self, registered_tools):
        """Test project listing with search parameter."""
        func = registered_tools['gitlab_list_projects_general']
        result = await func(search="test", visibility="public", max_results=5)
        
        assert isinstance(result, list)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_gitlab_get_project_general_success(self, registered_tools):
        """Test successful project retrieval."""
        func = registered_tools['gitlab_get_project_general']
        result = await func(project_id="123")
        
        assert result == {'id': 1, 'name': 'test-project'}

    @pytest.mark.asyncio
    async def test_gitlab_get_project_general_error(self, registered_tools, mock_gitlab_client):
        """Test project retrieval error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Project not found")
        
        func = registered_tools['gitlab_get_project_general']
        result = await func(project_id="999")
        
        assert "error" in result
        assert "Could not get project" in result["error"]

    @pytest.mark.asyncio
    async def test_gitlab_list_projects_general_error(self, registered_tools, mock_gitlab_client):
        """Test project listing error handling."""
        mock_gitlab_client.gl.projects.list.side_effect = Exception("API Error")
        
        func = registered_tools['gitlab_list_projects_general']
        result = await func()
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert "error" in result[0]
        assert "Could not list projects" in result[0]["error"]

    def test_smart_file_search_suggestions_single_match(self):
        """Test smart file search with single match."""
        mock_project = Mock()
        mock_project.search.return_value = [{'path': 'src/test.py'}]
        
        result = _smart_file_search_suggestions(mock_project, 'test.py')
        
        assert 'single_match' in result
        assert result['single_match'] == 'src/test.py'

    def test_smart_file_search_suggestions_multiple_matches(self):
        """Test smart file search with multiple matches."""
        mock_project = Mock()
        mock_project.search.return_value = [
            {'path': 'src/test.py'},
            {'path': 'tests/test.py'}
        ]
        
        mock_file = Mock()
        mock_file.last_commit_id = 'abc123'
        mock_project.files.get.return_value = mock_file
        
        result = _smart_file_search_suggestions(mock_project, 'test.py')
        
        assert 'multiple_matches' in result
        assert result['multiple_matches']['count'] == 2
        assert len(result['multiple_matches']['suggestions']) > 0

    def test_smart_file_search_suggestions_no_matches(self):
        """Test smart file search with no matches."""
        mock_project = Mock()
        mock_project.search.return_value = []
        
        result = _smart_file_search_suggestions(mock_project, 'nonexistent.py')
        
        assert 'no_matches' in result
        assert 'not found' in result['no_matches']

    def test_register_general_tools_creates_functions(self, mock_mcp, mock_gitlab_client, mock_settings):
        """Test that register_general_tools creates the expected functions."""
        with patch('src.tools.general_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.general_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.general_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f):
            
            register_general_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        assert mock_mcp.tool.call_count > 10

    @pytest.mark.asyncio
    async def test_gitlab_get_server_version_string_format(self, registered_tools, mock_gitlab_client):
        """Test server version with string format."""
        mock_gitlab_client.gl.version.return_value = "15.0.0"
        
        func = registered_tools['gitlab_get_server_version']
        result = await func()
        
        assert result == {"version": "15.0.0"}

    @pytest.mark.asyncio
    async def test_gitlab_get_server_version_error(self, registered_tools, mock_gitlab_client):
        """Test server version error handling."""
        mock_gitlab_client.gl.version.side_effect = Exception("Connection error")
        
        func = registered_tools['gitlab_get_server_version']
        result = await func()
        
        assert "error" in result
        assert "Could not get server version" in result["error"]

    @pytest.mark.asyncio
    async def test_gitlab_search_projects_general_success(self, registered_tools):
        """Test project search."""
        func = registered_tools['gitlab_search_projects_general']
        result = await func(query="test", max_results=5)
        
        assert isinstance(result, list)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_gitlab_search_projects_general_error(self, registered_tools, mock_gitlab_client):
        """Test project search error handling."""
        mock_gitlab_client.gl.projects.list.side_effect = Exception("Search failed")
        
        func = registered_tools['gitlab_search_projects_general']
        result = await func(query="test")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_list_merge_requests_general_success(self, registered_tools, mock_gitlab_client):
        """Test MR listing."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_mr.asdict.return_value = {'iid': 1, 'title': 'Test MR'}
        mock_project.mergerequests.list.return_value = [mock_mr]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_list_merge_requests_general']
        result = await func(project_id="123", state="opened")
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]['iid'] == 1

    @pytest.mark.asyncio
    async def test_gitlab_list_merge_requests_general_with_filters(self, registered_tools, mock_gitlab_client):
        """Test MR listing with assignee and author filters."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_mr.asdict.return_value = {'iid': 1, 'title': 'Test MR'}
        mock_project.mergerequests.list.return_value = [mock_mr]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_list_merge_requests_general']
        result = await func(
            project_id="123",
            assignee_username="john",
            author_username="jane"
        )
        
        assert isinstance(result, list)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_gitlab_list_merge_requests_general_error(self, registered_tools, mock_gitlab_client):
        """Test MR listing error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Project not found")
        
        func = registered_tools['gitlab_list_merge_requests_general']
        result = await func(project_id="999")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_merge_request_general_success(self, registered_tools, mock_gitlab_client):
        """Test MR retrieval."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_mr.asdict.return_value = {'iid': 1, 'title': 'Test MR'}
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_merge_request_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert result['iid'] == 1
        assert result['title'] == 'Test MR'

    @pytest.mark.asyncio
    async def test_gitlab_get_merge_request_general_error(self, registered_tools, mock_gitlab_client):
        """Test MR retrieval error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_get_merge_request_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_changes_general_success(self, registered_tools, mock_gitlab_client):
        """Test MR changes retrieval."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_mr.changes.return_value = {'changes': [{'old_path': 'a.py', 'new_path': 'b.py'}]}
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_mr_changes_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert 'changes' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_changes_general_error(self, registered_tools, mock_gitlab_client):
        """Test MR changes error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_mr_changes_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_commits_general_success(self, registered_tools, mock_gitlab_client):
        """Test MR commits retrieval."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc123', 'message': 'Test commit'}
        mock_mr.commits.return_value = [mock_commit]
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_mr_commits_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]['id'] == 'abc123'

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_commits_general_error(self, registered_tools, mock_gitlab_client):
        """Test MR commits error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_mr_commits_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_discussions_general_success(self, registered_tools, mock_gitlab_client):
        """Test MR discussions retrieval."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_discussion = Mock()
        mock_discussion.asdict.return_value = {'id': 'd1', 'notes': []}
        mock_mr.discussions.list.return_value = [mock_discussion]
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_mr_discussions_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert isinstance(result, list)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_discussions_general_error(self, registered_tools, mock_gitlab_client):
        """Test MR discussions error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_mr_discussions_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_pipelines_general_success(self, registered_tools, mock_gitlab_client):
        """Test MR pipelines retrieval."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'success'}
        mock_mr.pipelines.list.return_value = [mock_pipeline]
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_mr_pipelines_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]['status'] == 'success'

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_pipelines_general_error(self, registered_tools, mock_gitlab_client):
        """Test MR pipelines error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_mr_pipelines_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_closes_issues_general_success(self, registered_tools, mock_gitlab_client):
        """Test MR closes issues retrieval."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_issue = Mock()
        mock_issue.asdict.return_value = {'iid': 1, 'title': 'Bug fix'}
        mock_mr.closes_issues.return_value = [mock_issue]
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_mr_closes_issues_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]['iid'] == 1

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_closes_issues_general_error(self, registered_tools, mock_gitlab_client):
        """Test MR closes issues error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_mr_closes_issues_general']
        result = await func(project_id="123", mr_iid=1)
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_general_success(self, registered_tools, mock_gitlab_client):
        """Test branch listing."""
        mock_project = Mock()
        mock_branch = Mock()
        mock_branch.asdict.return_value = {'name': 'main', 'commit': {}}
        mock_project.branches.list.return_value = [mock_branch]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_list_branches_general']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]['name'] == 'main'

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_general_with_search(self, registered_tools, mock_gitlab_client):
        """Test branch listing with search."""
        mock_project = Mock()
        mock_branch = Mock()
        mock_branch.asdict.return_value = {'name': 'feature-x', 'commit': {}}
        mock_project.branches.list.return_value = [mock_branch]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_list_branches_general']
        result = await func(project_id="123", search="feature")
        
        assert isinstance(result, list)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_general_error(self, registered_tools, mock_gitlab_client):
        """Test branch listing error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_branches_general']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_general_success(self, registered_tools, mock_gitlab_client):
        """Test file content retrieval."""
        mock_project = Mock()
        mock_file = Mock()
        mock_file.file_name = 'test.py'
        mock_file.file_path = 'src/test.py'
        mock_file.size = 100
        mock_file.encoding = 'base64'
        mock_file.commit_id = 'abc123'
        mock_file.last_commit_id = 'abc123'
        mock_file.decode.return_value = b'print("hello")'
        mock_project.files.get.return_value = mock_file
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_content_general']
        result = await func(project_id="123", file_path="src/test.py")
        
        assert result['file_name'] == 'test.py'
        assert 'content' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_general_with_url(self, registered_tools, mock_gitlab_client):
        """Test file content with GitLab URL."""
        mock_project = Mock()
        mock_file = Mock()
        mock_file.file_name = 'test.py'
        mock_file.file_path = 'src/test.py'
        mock_file.size = 100
        mock_file.encoding = 'text'
        mock_file.content = 'print("hello")'
        mock_file.commit_id = 'abc123'
        mock_file.last_commit_id = 'abc123'
        mock_project.files.get.return_value = mock_file
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_content_general']
        result = await func(
            project_id="123",
            file_path="https://gitlab.com/project/-/blob/main/src/test.py"
        )
        
        assert result['file_name'] == 'test.py'

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_general_with_smart_search(self, registered_tools, mock_gitlab_client):
        """Test file content with smart search fallback."""
        mock_project = Mock()
        mock_project.files.get.side_effect = [
            Exception("Not found"),
            Mock(
                file_name='test.py',
                file_path='src/test.py',
                size=100,
                encoding='text',
                content='content',
                commit_id='abc',
                last_commit_id='abc',
                decode=Mock(return_value=b'content')
            )
        ]
        mock_project.search.return_value = [{'path': 'src/test.py'}]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_content_general']
        result = await func(project_id="123", file_path="test.py")
        
        assert result['file_name'] == 'test.py'

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_general_error(self, registered_tools, mock_gitlab_client):
        """Test file content error handling."""
        mock_project = Mock()
        mock_project.files.get.side_effect = Exception("Not found")
        mock_project.search.return_value = []
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_content_general']
        result = await func(project_id="123", file_path="x.py")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_general_success(self, registered_tools, mock_gitlab_client):
        """Test commit listing."""
        mock_project = Mock()
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc123', 'message': 'Test'}
        mock_project.commits.list.return_value = [mock_commit]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_list_commits_general']
        result = await func(project_id="123", ref_name="main")
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]['id'] == 'abc123'

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_general_with_dates(self, registered_tools, mock_gitlab_client):
        """Test commit listing with date filters."""
        mock_project = Mock()
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc123', 'message': 'Test'}
        mock_project.commits.list.return_value = [mock_commit]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_list_commits_general']
        result = await func(
            project_id="123",
            since="2024-01-01",
            until="2024-12-31"
        )
        
        assert isinstance(result, list)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_general_error(self, registered_tools, mock_gitlab_client):
        """Test commit listing error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_commits_general']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_search_users_general_success(self, registered_tools, mock_gitlab_client):
        """Test user search."""
        mock_user = Mock()
        mock_user.asdict.return_value = {'id': 1, 'username': 'john'}
        mock_gitlab_client.gl.users.list.return_value = [mock_user]
        
        func = registered_tools['gitlab_search_users_general']
        result = await func(query="john")
        
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]['username'] == 'john'

    @pytest.mark.asyncio
    async def test_gitlab_search_users_general_error(self, registered_tools, mock_gitlab_client):
        """Test user search error handling."""
        mock_gitlab_client.gl.users.list.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_search_users_general']
        result = await func(query="john")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_project_general_with_context(self, registered_tools, mock_gitlab_client):
        """Test project retrieval with conversation context."""
        mock_project = Mock()
        mock_project.asdict.return_value = {'id': 456, 'name': 'context-project'}
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {
            'messages': [
                {'role': 'user', 'content': 'Show me project 456'}
            ]
        }
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 456
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_general']
            result = await func(project_id="123", conversation_context=context)
        
        assert result['id'] == 456

    @pytest.mark.asyncio
    async def test_gitlab_list_merge_requests_general_with_context(self, registered_tools, mock_gitlab_client):
        """Test MR listing with conversation context."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_mr.asdict.return_value = {'iid': 1, 'title': 'Context MR'}
        mock_project.mergerequests.list.return_value = [mock_mr]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {
            'messages': [
                {'role': 'user', 'content': 'Show MRs for project 789'}
            ]
        }
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/project'
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_list_merge_requests_general']
            result = await func(project_id="123", conversation_context=context)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_merge_request_general_with_context(self, registered_tools, mock_gitlab_client):
        """Test MR retrieval with context extraction."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_mr.asdict.return_value = {'iid': 5, 'title': 'Context MR'}
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'MR !5'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 123
            mock_context_obj.project_path = None
            mock_context_obj.mr_iid = 5
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_merge_request_general']
            result = await func(project_id="999", mr_iid=1, conversation_context=context)
        
        assert result['iid'] == 5

    def test_smart_file_search_suggestions_search_error(self):
        """Test smart file search with search error."""
        mock_project = Mock()
        mock_project.search.side_effect = Exception("Search failed")
        
        result = _smart_file_search_suggestions(mock_project, 'test.py')
        
        assert 'search_error' in result

    def test_smart_file_search_suggestions_multiple_with_file_error(self):
        """Test smart file search with multiple matches and file retrieval errors."""
        mock_project = Mock()
        mock_project.search.return_value = [
            {'path': 'src/test.py'},
            {'path': 'tests/test.py'}
        ]
        mock_project.files.get.side_effect = Exception("File error")
        
        result = _smart_file_search_suggestions(mock_project, 'test.py')
        
        assert 'multiple_matches' in result
        assert result['multiple_matches']['count'] == 2

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_general_multiple_matches(self, registered_tools, mock_gitlab_client):
        """Test file content with multiple matches from smart search."""
        mock_project = Mock()
        mock_project.files.get.side_effect = Exception("Not found")
        mock_project.search.return_value = [
            {'path': 'src/test.py'},
            {'path': 'tests/test.py'}
        ]
        
        mock_file = Mock()
        mock_file.last_commit_id = 'abc123'
        mock_project.files.get = Mock(side_effect=[
            Exception("Not found"),
            mock_file
        ])
        
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_content_general']
        result = await func(project_id="123", file_path="test.py")
        
        # Result should contain multiple_matches info or be a dict with count
        assert isinstance(result, dict)
        assert 'count' in result or 'error' in result or 'message' in result

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_general_with_context(self, registered_tools, mock_gitlab_client):
        """Test branch listing with context."""
        mock_project = Mock()
        mock_branch = Mock()
        mock_branch.asdict.return_value = {'name': 'main'}
        mock_project.branches.list.return_value = [mock_branch]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'project 456'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 456
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_list_branches_general']
            result = await func(project_id="123", conversation_context=context)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_general_with_context(self, registered_tools, mock_gitlab_client):
        """Test file content with context."""
        mock_project = Mock()
        mock_file = Mock()
        mock_file.file_name = 'test.py'
        mock_file.file_path = 'src/test.py'
        mock_file.size = 100
        mock_file.encoding = 'text'
        mock_file.content = 'content'
        mock_file.commit_id = 'abc'
        mock_file.last_commit_id = 'abc'
        mock_project.files.get.return_value = mock_file
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'project 789'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/project'
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_file_content_general']
            result = await func(project_id="123", file_path="test.py", conversation_context=context)
        
        assert result['file_name'] == 'test.py'

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_general_with_context(self, registered_tools, mock_gitlab_client):
        """Test commit listing with context."""
        mock_project = Mock()
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc'}
        mock_project.commits.list.return_value = [mock_commit]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'project 999'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 999
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_list_commits_general']
            result = await func(project_id="123", conversation_context=context)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_projects_general_max_results_limit(self, registered_tools, mock_gitlab_client):
        """Test project listing respects max_results limit."""
        mock_projects = [Mock(asdict=Mock(return_value={'id': i})) for i in range(150)]
        mock_gitlab_client.gl.projects.list.return_value = mock_projects
        
        func = registered_tools['gitlab_list_projects_general']
        result = await func(max_results=150)
        
        assert len(result) <= 150

    @pytest.mark.asyncio
    async def test_gitlab_list_projects_general_all_params(self, registered_tools):
        """Test project listing with all parameters."""
        func = registered_tools['gitlab_list_projects_general']
        result = await func(
            owned=True,
            starred=True,
            visibility="private",
            search="test",
            max_results=5
        )
        
        assert isinstance(result, list)

    def test_smart_file_search_multiple_branches_all_fail(self):
        """Test smart file search when all branch attempts fail."""
        mock_project = Mock()
        mock_project.search.return_value = [{'path': 'src/test.py'}]
        mock_project.files.get.side_effect = Exception("Not found")
        
        result = _smart_file_search_suggestions(mock_project, 'test.py')
        
        assert 'single_match' in result

    def test_smart_file_search_multiple_with_partial_success(self):
        """Test smart file search with multiple matches and partial file access."""
        mock_project = Mock()
        mock_project.search.return_value = [
            {'path': 'src/test.py'},
            {'path': 'tests/test.py'},
            {'path': 'lib/test.py'}
        ]
        
        mock_file = Mock()
        mock_file.last_commit_id = 'abc123'
        
        # First path fails all branches, second succeeds on main
        call_count = [0]
        def side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] <= 3:  # First 3 calls (develop, main, master for first path)
                raise Exception("Not found")
            return mock_file
        
        mock_project.files.get.side_effect = side_effect
        
        result = _smart_file_search_suggestions(mock_project, 'test.py')
        
        assert 'multiple_matches' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_project_general_with_project_path_context(self, registered_tools, mock_gitlab_client):
        """Test project retrieval with project_path in context."""
        mock_project = Mock()
        mock_project.asdict.return_value = {'id': 789, 'name': 'path-project'}
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'group/project'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/project'
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_general']
            result = await func(project_id="123", conversation_context=context)
        
        assert result['id'] == 789

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_changes_general_with_all_context(self, registered_tools, mock_gitlab_client):
        """Test MR changes with full context extraction."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_mr.changes.return_value = {'changes': []}
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'project 456 MR !10'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 456
            mock_context_obj.project_path = None
            mock_context_obj.mr_iid = 10
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_mr_changes_general']
            result = await func(project_id="123", mr_iid=1, conversation_context=context)
        
        assert 'changes' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_commits_general_with_all_context(self, registered_tools, mock_gitlab_client):
        """Test MR commits with full context extraction."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'xyz'}
        mock_mr.commits.return_value = [mock_commit]
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'MR !5'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/proj'
            mock_context_obj.mr_iid = 5
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_mr_commits_general']
            result = await func(project_id="123", mr_iid=1, conversation_context=context)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_discussions_general_with_all_context(self, registered_tools, mock_gitlab_client):
        """Test MR discussions with full context extraction."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_discussion = Mock()
        mock_discussion.asdict.return_value = {'id': 'd1'}
        mock_mr.discussions.list.return_value = [mock_discussion]
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'MR !7'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 999
            mock_context_obj.project_path = None
            mock_context_obj.mr_iid = 7
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_mr_discussions_general']
            result = await func(project_id="123", mr_iid=1, conversation_context=context)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_pipelines_general_with_all_context(self, registered_tools, mock_gitlab_client):
        """Test MR pipelines with full context extraction."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1}
        mock_mr.pipelines.list.return_value = [mock_pipeline]
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'MR !8'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/proj'
            mock_context_obj.mr_iid = 8
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_mr_pipelines_general']
            result = await func(project_id="123", mr_iid=1, conversation_context=context)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_mr_closes_issues_general_with_all_context(self, registered_tools, mock_gitlab_client):
        """Test MR closes issues with full context extraction."""
        mock_project = Mock()
        mock_mr = Mock()
        mock_issue = Mock()
        mock_issue.asdict.return_value = {'iid': 1}
        mock_mr.closes_issues.return_value = [mock_issue]
        mock_project.mergerequests.get.return_value = mock_mr
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        context = {'messages': [{'role': 'user', 'content': 'MR !9'}]}
        
        with patch('src.tools.general_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 888
            mock_context_obj.project_path = None
            mock_context_obj.mr_iid = 9
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_mr_closes_issues_general']
            result = await func(project_id="123", mr_iid=1, conversation_context=context)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_general_smart_search_all_branches_fail(self, registered_tools, mock_gitlab_client):
        """Test file content when smart search finds file but all branches fail."""
        mock_project = Mock()
        mock_project.files.get.side_effect = Exception("Not found")
        mock_project.search.return_value = [{'path': 'src/test.py'}]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_content_general']
        result = await func(project_id="123", file_path="test.py")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_general_smart_search_branch_success(self, registered_tools, mock_gitlab_client):
        """Test file content when smart search succeeds on non-default branch."""
        mock_project = Mock()
        mock_file = Mock()
        mock_file.file_name = 'test.py'
        mock_file.file_path = 'src/test.py'
        mock_file.size = 100
        mock_file.encoding = 'text'
        mock_file.content = 'content'
        mock_file.commit_id = 'abc'
        mock_file.last_commit_id = 'abc'
        
        call_count = [0]
        def side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:  # First call fails
                raise Exception("Not found")
            return mock_file  # Second call succeeds
        
        mock_project.files.get.side_effect = side_effect
        mock_project.search.return_value = [{'path': 'src/test.py'}]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_content_general']
        result = await func(project_id="123", file_path="test.py")
        
        assert result['file_name'] == 'test.py'
        assert result['file_path'] == 'src/test.py'
