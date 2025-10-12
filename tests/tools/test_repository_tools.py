"""Unit tests for repository_tools.py"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from src.tools.repository_tools import register_repository_tools, _smart_file_search_suggestions


class TestRepositoryTools:
    """Test cases for repository tools."""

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
        
        # Mock project and repository
        mock_project = Mock()
        mock_branch = Mock()
        mock_branch.asdict.return_value = {'name': 'main', 'commit': {'id': 'abc123'}}
        
        mock_project.branches = Mock()
        mock_project.branches.list.return_value = [mock_branch]
        mock_project.branches.get.return_value = mock_branch
        
        mock_project.repository_tree.return_value = [{'name': 'file.py', 'type': 'blob'}]
        mock_project.files.get.return_value = Mock(decode=Mock(return_value=b'file content'))
        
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
        
        with patch('src.tools.repository_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.repository_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.repository_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f):
            
            register_repository_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        return tools

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_success(self, registered_tools):
        """Test branch listing."""
        func = registered_tools['gitlab_list_branches']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_branch_success(self, registered_tools):
        """Test branch retrieval."""
        func = registered_tools['gitlab_get_branch']
        result = await func(project_id="123", branch_name="main")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_repository_tree_success(self, registered_tools):
        """Test repository tree listing."""
        func = registered_tools['gitlab_list_repository_tree']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_success(self, registered_tools):
        """Test file content retrieval."""
        func = registered_tools['gitlab_get_file_content']
        result = await func(project_id="123", file_path="test.py")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_success(self, registered_tools, mock_gitlab_client):
        """Test commit listing."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc123', 'message': 'Test commit'}
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_list_commits']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_success(self, registered_tools, mock_gitlab_client):
        """Test commit retrieval."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc123', 'message': 'Test commit'}
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit']
        result = await func(project_id="123", commit_sha="abc123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_tags_success(self, registered_tools, mock_gitlab_client):
        """Test tag listing."""
        mock_tag = Mock()
        mock_tag.asdict.return_value = {'name': 'v1.0', 'commit': {'id': 'abc123'}}
        mock_gitlab_client.gl.projects.get.return_value.tags.list.return_value = [mock_tag]
        
        func = registered_tools['gitlab_list_tags']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    def test_register_repository_tools_creates_functions(self, mock_mcp, mock_gitlab_client, mock_settings):
        """Test that register_repository_tools creates the expected functions."""
        with patch('src.tools.repository_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.repository_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.repository_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f):
            
            register_repository_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        assert mock_mcp.tool.call_count > 10

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_no_project(self, registered_tools):
        """Test branch listing without project ID."""
        func = registered_tools['gitlab_list_branches']
        result = await func()
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_with_search(self, registered_tools):
        """Test branch listing with search."""
        func = registered_tools['gitlab_list_branches']
        result = await func(project_id="123", search="feature")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_error(self, registered_tools, mock_gitlab_client):
        """Test branch listing error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_list_branches']
        result = await func(project_id="999")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_success(self, registered_tools, mock_gitlab_client):
        """Test commit retrieval with stats."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {
            'id': 'abc123',
            'message': 'Test commit',
            'parent_ids': []
        }
        mock_commit.stats = {'additions': 10, 'deletions': 5}
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit']
        result = await func(commit_sha="abc123", project_id="123", include_stats=True)
        
        assert result['commit']['id'] == 'abc123'

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_no_project(self, registered_tools):
        """Test commit retrieval without project."""
        func = registered_tools['gitlab_get_commit']
        result = await func(commit_sha="abc123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_error(self, registered_tools, mock_gitlab_client):
        """Test commit retrieval error."""
        mock_gitlab_client.gl.projects.get.return_value.commits.get.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_get_commit']
        result = await func(commit_sha="invalid", project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_with_filters(self, registered_tools, mock_gitlab_client):
        """Test commit listing with date filters."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc123'}
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_list_commits']
        result = await func(
            project_id="123",
            ref_name="develop",
            since="2024-01-01",
            until="2024-12-31",
            author="john"
        )
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_no_project(self, registered_tools):
        """Test commit listing without project."""
        func = registered_tools['gitlab_list_commits']
        result = await func()
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_error(self, registered_tools, mock_gitlab_client):
        """Test commit listing error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_commits']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_with_url(self, registered_tools, mock_gitlab_client):
        """Test file content with GitLab URL."""
        mock_file = Mock()
        mock_file.decode.return_value = b'content'
        mock_file.file_name = 'test.py'
        mock_file.file_path = 'src/test.py'
        mock_file.size = 100
        mock_file.encoding = 'base64'
        mock_file.commit_id = 'abc'
        mock_file.last_commit_id = 'abc'
        mock_gitlab_client.gl.projects.get.return_value.files.get.return_value = mock_file
        
        func = registered_tools['gitlab_get_file_content']
        result = await func(
            project_id="123",
            file_path="https://gitlab.com/proj/-/blob/main/src/test.py"
        )
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_no_project(self, registered_tools):
        """Test file content without project."""
        func = registered_tools['gitlab_get_file_content']
        result = await func(file_path="test.py")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_error(self, registered_tools, mock_gitlab_client):
        """Test file content error."""
        mock_gitlab_client.gl.projects.get.return_value.files.get.side_effect = Exception("Not found")
        mock_gitlab_client.gl.projects.get.return_value.search.return_value = []
        
        func = registered_tools['gitlab_get_file_content']
        result = await func(project_id="123", file_path="x.py")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_repository_tree_recursive(self, registered_tools):
        """Test repository tree with recursive option."""
        func = registered_tools['gitlab_list_repository_tree']
        result = await func(project_id="123", recursive=True, path="src")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_repository_tree_no_project(self, registered_tools):
        """Test repository tree without project."""
        func = registered_tools['gitlab_list_repository_tree']
        result = await func()
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_repository_tree_error(self, registered_tools, mock_gitlab_client):
        """Test repository tree error."""
        mock_gitlab_client.gl.projects.get.return_value.repository_tree.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_repository_tree']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_tags_with_search(self, registered_tools, mock_gitlab_client):
        """Test tag listing with search."""
        mock_tag = Mock()
        mock_tag.asdict.return_value = {'name': 'v1.0'}
        mock_gitlab_client.gl.projects.get.return_value.tags.list.return_value = [mock_tag]
        
        func = registered_tools['gitlab_list_tags']
        result = await func(project_id="123", search="v1")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_tags_error(self, registered_tools, mock_gitlab_client):
        """Test tag listing error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_tags']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_tag_success(self, registered_tools, mock_gitlab_client):
        """Test tag retrieval."""
        mock_tag = Mock()
        mock_tag.asdict.return_value = {'name': 'v1.0', 'commit': {'id': 'abc'}}
        mock_gitlab_client.gl.projects.get.return_value.tags.get.return_value = mock_tag
        
        func = registered_tools['gitlab_get_tag']
        result = await func(project_id="123", tag_name="v1.0")
        
        assert result['name'] == 'v1.0'

    @pytest.mark.asyncio
    async def test_gitlab_get_tag_error(self, registered_tools, mock_gitlab_client):
        """Test tag retrieval error."""
        mock_gitlab_client.gl.projects.get.return_value.tags.get.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_get_tag']
        result = await func(project_id="123", tag_name="invalid")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_branch_error(self, registered_tools, mock_gitlab_client):
        """Test branch retrieval error."""
        mock_gitlab_client.gl.projects.get.return_value.branches.get.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_get_branch']
        result = await func(project_id="123", branch_name="invalid")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_compare_branches_success(self, registered_tools, mock_gitlab_client):
        """Test branch comparison."""
        mock_gitlab_client.gl.projects.get.return_value.repository_compare.return_value = {
            'commits': [],
            'diffs': []
        }
        
        func = registered_tools['gitlab_compare_branches']
        result = await func(project_id="123", from_ref="main", to_ref="develop")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_compare_branches_error(self, registered_tools, mock_gitlab_client):
        """Test branch comparison error."""
        mock_gitlab_client.gl.projects.get.return_value.repository_compare.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_compare_branches']
        result = await func(project_id="123", from_ref="main", to_ref="develop")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_diff_success(self, registered_tools, mock_gitlab_client):
        """Test commit diff retrieval."""
        mock_commit = Mock()
        mock_commit.diff.return_value = [{'old_path': 'a.py', 'new_path': 'b.py'}]
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit_diff']
        result = await func(project_id="123", commit_sha="abc123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_diff_error(self, registered_tools, mock_gitlab_client):
        """Test commit diff error."""
        mock_gitlab_client.gl.projects.get.return_value.commits.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_commit_diff']
        result = await func(project_id="123", commit_sha="abc")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_comments_success(self, registered_tools, mock_gitlab_client):
        """Test commit comments retrieval."""
        mock_comment = Mock()
        mock_comment.asdict.return_value = {'note': 'Test comment'}
        mock_commit = Mock()
        mock_commit.comments.list.return_value = [mock_comment]
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit_comments']
        result = await func(project_id="123", commit_sha="abc123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_comments_error(self, registered_tools, mock_gitlab_client):
        """Test commit comments error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_commit_comments']
        result = await func(project_id="123", commit_sha="abc")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_statuses_success(self, registered_tools, mock_gitlab_client):
        """Test commit statuses retrieval."""
        mock_status = Mock()
        mock_status.asdict.return_value = {'status': 'success'}
        mock_commit = Mock()
        mock_commit.statuses.list.return_value = [mock_status]
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit_statuses']
        result = await func(project_id="123", commit_sha="abc123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_statuses_error(self, registered_tools, mock_gitlab_client):
        """Test commit statuses error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_commit_statuses']
        result = await func(project_id="123", commit_sha="abc")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_file_blame_success(self, registered_tools, mock_gitlab_client):
        """Test file blame retrieval."""
        mock_gitlab_client.gl.projects.get.return_value.files.blame.return_value = [
            {'commit': {'id': 'abc'}, 'lines': ['line1']}
        ]
        
        func = registered_tools['gitlab_get_file_blame']
        result = await func(project_id="123", file_path="test.py")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_blame_error(self, registered_tools, mock_gitlab_client):
        """Test file blame error."""
        mock_gitlab_client.gl.projects.get.return_value.files.blame.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_file_blame']
        result = await func(project_id="123", file_path="test.py")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_contributors_success(self, registered_tools, mock_gitlab_client):
        """Test repository contributors retrieval."""
        mock_gitlab_client.gl.projects.get.return_value.repository_contributors.return_value = [
            {'name': 'John', 'commits': 10}
        ]
        
        func = registered_tools['gitlab_get_repository_contributors']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_contributors_error(self, registered_tools, mock_gitlab_client):
        """Test repository contributors error."""
        mock_gitlab_client.gl.projects.get.return_value.repository_contributors.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_repository_contributors']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_archive_success(self, registered_tools, mock_gitlab_client):
        """Test repository archive retrieval."""
        mock_gitlab_client.gl.projects.get.return_value.repository_archive.return_value = b'archive data'
        
        func = registered_tools['gitlab_get_repository_archive']
        result = await func(project_id="123", format="tar.gz")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_archive_error(self, registered_tools, mock_gitlab_client):
        """Test repository archive error."""
        mock_gitlab_client.gl.projects.get.return_value.repository_archive.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_repository_archive']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_commit_refs_success(self, registered_tools, mock_gitlab_client):
        """Test commit refs retrieval."""
        mock_commit = Mock()
        mock_commit.refs.return_value = [{'type': 'branch', 'name': 'main'}]
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_list_commit_refs']
        result = await func(project_id="123", commit_sha="abc123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_commit_refs_error(self, registered_tools, mock_gitlab_client):
        """Test commit refs error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_commit_refs']
        result = await func(project_id="123", commit_sha="abc")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_file_history_success(self, registered_tools, mock_gitlab_client):
        """Test file history retrieval."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc', 'message': 'Update file'}
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_get_file_history']
        result = await func(project_id="123", file_path="test.py")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_history_error(self, registered_tools, mock_gitlab_client):
        """Test file history error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_file_history']
        result = await func(project_id="123", file_path="test.py")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_search_repository_files_success(self, registered_tools, mock_gitlab_client):
        """Test repository file search."""
        mock_gitlab_client.gl.projects.get.return_value.search.return_value = [
            {'path': 'test.py', 'ref': 'main'}
        ]
        
        func = registered_tools['gitlab_search_repository_files']
        result = await func(project_id="123", query="test")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_repository_files_error(self, registered_tools, mock_gitlab_client):
        """Test repository file search error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_search_repository_files']
        result = await func(project_id="123", query="test")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_size_success(self, registered_tools, mock_gitlab_client):
        """Test repository size retrieval."""
        mock_project = Mock()
        mock_project.asdict.return_value = {
            'statistics': {'repository_size': 1024000}
        }
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_repository_size']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_size_error(self, registered_tools, mock_gitlab_client):
        """Test repository size error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_repository_size']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_submodules_success(self, registered_tools, mock_gitlab_client):
        """Test submodules listing."""
        mock_gitlab_client.gl.projects.get.return_value.submodules.list.return_value = [
            Mock(asdict=Mock(return_value={'name': 'submod'}))
        ]
        
        func = registered_tools['gitlab_list_submodules']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_submodules_error(self, registered_tools, mock_gitlab_client):
        """Test submodules listing error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_submodules']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_with_context(self, registered_tools, mock_gitlab_client):
        """Test branch listing with context extraction."""
        with patch('src.tools.repository_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 456
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_list_branches']
            result = await func(conversation_context="project 456")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_with_context(self, registered_tools, mock_gitlab_client):
        """Test commit retrieval with context extraction."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc', 'parent_ids': []}
        mock_commit.stats = {}
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        with patch('src.tools.repository_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/proj'
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_commit']
            result = await func(commit_sha="abc", conversation_context="group/proj")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_with_context(self, registered_tools, mock_gitlab_client):
        """Test commit listing with context extraction."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc'}
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        with patch('src.tools.repository_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 789
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_list_commits']
            result = await func(conversation_context="project 789")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_with_context(self, registered_tools, mock_gitlab_client):
        """Test file content with context extraction."""
        mock_file = Mock()
        mock_file.decode.return_value = b'content'
        mock_file.file_name = 'test.py'
        mock_file.file_path = 'test.py'
        mock_file.size = 100
        mock_file.encoding = 'text'
        mock_file.commit_id = 'abc'
        mock_file.last_commit_id = 'abc'
        mock_gitlab_client.gl.projects.get.return_value.files.get.return_value = mock_file
        
        with patch('src.tools.repository_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 999
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_file_content']
            result = await func(file_path="test.py", conversation_context="project 999")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_repository_tree_with_context(self, registered_tools, mock_gitlab_client):
        """Test repository tree with context extraction."""
        with patch('src.tools.repository_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/proj'
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_list_repository_tree']
            result = await func(conversation_context="group/proj")
        
        assert isinstance(result, dict)

    def test_smart_file_search_single_match(self):
        """Test smart file search with single match."""
        mock_project = Mock()
        mock_project.search.return_value = [{'path': 'src/test.py'}]
        
        result = _smart_file_search_suggestions(mock_project, 'test.py')
        
        assert 'single_match' in result
        assert result['single_match'] == 'src/test.py'

    def test_smart_file_search_multiple_matches(self):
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

    def test_smart_file_search_no_matches(self):
        """Test smart file search with no matches."""
        mock_project = Mock()
        mock_project.search.return_value = []
        
        result = _smart_file_search_suggestions(mock_project, 'nonexistent.py')
        
        assert 'no_matches' in result

    def test_smart_file_search_exception(self):
        """Test smart file search with exception."""
        mock_project = Mock()
        mock_project.search.side_effect = Exception("Search failed")
        
        result = _smart_file_search_suggestions(mock_project, 'test.py')
        
        assert 'search_failed' in result

    def test_smart_file_search_multiple_with_file_errors(self):
        """Test smart file search with file access errors."""
        mock_project = Mock()
        mock_project.search.return_value = [
            {'path': 'src/test.py'},
            {'path': 'tests/test.py'}
        ]
        mock_project.files.get.side_effect = Exception("File error")
        
        result = _smart_file_search_suggestions(mock_project, 'test.py')
        
        assert 'multiple_matches' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_with_smart_search(self, registered_tools, mock_gitlab_client):
        """Test file content with smart search fallback."""
        import base64
        
        mock_file = Mock()
        mock_file.file_name = 'test.py'
        mock_file.file_path = 'src/test.py'
        mock_file.size = 100
        mock_file.encoding = 'base64'
        mock_file.content = base64.b64encode(b'content').decode('utf-8')
        mock_file.commit_id = 'abc'
        mock_file.last_commit_id = 'abc'
        mock_file.blob_id = 'blob123'
        
        mock_project = Mock()
        mock_project.files.get.side_effect = [
            Exception("Not found"),
            mock_file
        ]
        mock_project.search.return_value = [{'path': 'src/test.py'}]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_content']
        result = await func(project_id="123", file_path="test.py")
        
        assert result['file_path'] == 'src/test.py'

    @pytest.mark.asyncio
    async def test_gitlab_get_file_blame_with_url(self, registered_tools, mock_gitlab_client):
        """Test file blame with GitLab URL."""
        mock_gitlab_client.gl.projects.get.return_value.files.blame.return_value = [
            {'commit': {'id': 'abc'}}
        ]
        
        func = registered_tools['gitlab_get_file_blame']
        result = await func(
            project_id="123",
            file_path="https://gitlab.com/proj/-/blob/main/src/test.py"
        )
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_history_with_url(self, registered_tools, mock_gitlab_client):
        """Test file history with GitLab URL."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc'}
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_get_file_history']
        result = await func(
            project_id="123",
            file_path="https://gitlab.com/proj/-/blob/develop/src/test.py"
        )
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_without_stats(self, registered_tools, mock_gitlab_client):
        """Test commit retrieval without stats."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc', 'parent_ids': []}
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit']
        result = await func(commit_sha="abc", project_id="123", include_stats=False)
        
        assert result['commit']['id'] == 'abc'

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_with_author(self, registered_tools, mock_gitlab_client):
        """Test commit listing with author filter."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc'}
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_list_commits']
        result = await func(project_id="123", author="john@example.com")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_repository_tree_max_results(self, registered_tools, mock_gitlab_client):
        """Test repository tree with max results limit."""
        items = [{'name': f'file{i}.py', 'type': 'blob'} for i in range(150)]
        mock_gitlab_client.gl.projects.get.return_value.repository_tree.return_value = items
        
        func = registered_tools['gitlab_list_repository_tree']
        result = await func(project_id="123", max_results=50)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_archive_with_ref(self, registered_tools, mock_gitlab_client):
        """Test repository archive with specific ref."""
        mock_gitlab_client.gl.projects.get.return_value.repository_archive.return_value = b'data'
        
        func = registered_tools['gitlab_get_repository_archive']
        result = await func(project_id="123", ref="develop", format="zip")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_search_repository_files_with_ref(self, registered_tools, mock_gitlab_client):
        """Test repository file search with ref."""
        mock_gitlab_client.gl.projects.get.return_value.search.return_value = [
            {'path': 'test.py'}
        ]
        
        func = registered_tools['gitlab_search_repository_files']
        result = await func(project_id="123", query="test", ref="develop")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_submodules_with_ref(self, registered_tools, mock_gitlab_client):
        """Test submodules listing with ref."""
        mock_gitlab_client.gl.projects.get.return_value.submodules.list.return_value = [
            Mock(asdict=Mock(return_value={'name': 'sub'}))
        ]
        
        func = registered_tools['gitlab_list_submodules']
        result = await func(project_id="123", ref="develop")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_multiple_matches(self, registered_tools, mock_gitlab_client):
        """Test file content with multiple matches from smart search."""
        mock_project = Mock()
        mock_project.files.get.side_effect = Exception("Not found")
        mock_project.search.return_value = [
            {'path': 'src/test.py'},
            {'path': 'tests/test.py'}
        ]
        
        mock_file = Mock()
        mock_file.last_commit_id = 'abc'
        mock_project.files.get = Mock(side_effect=[
            Exception("Not found"),
            mock_file
        ])
        
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_content']
        result = await func(project_id="123", file_path="test.py")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_blame_short_filename(self, registered_tools, mock_gitlab_client):
        """Test file blame with short filename (no smart search)."""
        mock_gitlab_client.gl.projects.get.return_value.files.blame.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_get_file_blame']
        result = await func(project_id="123", file_path="a.py")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_stats_error(self, registered_tools, mock_gitlab_client):
        """Test commit retrieval when stats fail."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc', 'parent_ids': []}
        mock_commit.stats = property(lambda self: (_ for _ in ()).throw(Exception("Stats error")))
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit']
        result = await func(commit_sha="abc", project_id="123", include_stats=True)
        
        assert result['commit']['id'] == 'abc'

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_analysis(self, registered_tools, mock_gitlab_client):
        """Test branch listing with analysis."""
        mock_branch = Mock()
        mock_branch.asdict.return_value = {
            'name': 'main',
            'commit': {'id': 'abc', 'committed_date': '2024-01-01'}
        }
        mock_gitlab_client.gl.projects.get.return_value.branches.list.return_value = [mock_branch]
        
        func = registered_tools['gitlab_list_branches']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_analysis(self, registered_tools, mock_gitlab_client):
        """Test commit listing with analysis."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {
            'id': 'abc',
            'message': 'Test commit',
            'parent_ids': []
        }
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_list_commits']
        result = await func(project_id="123", max_results=5)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_short_filename_error(self, registered_tools, mock_gitlab_client):
        """Test file content error with short filename (no smart search)."""
        mock_gitlab_client.gl.projects.get.return_value.files.get.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_get_file_content']
        result = await func(project_id="123", file_path="a.py")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_repository_tree_analysis(self, registered_tools, mock_gitlab_client):
        """Test repository tree with analysis."""
        items = [
            {'name': 'file.py', 'type': 'blob', 'path': 'src/file.py'},
            {'name': 'dir', 'type': 'tree', 'path': 'src/dir'}
        ]
        mock_gitlab_client.gl.projects.get.return_value.repository_tree.return_value = items
        
        func = registered_tools['gitlab_list_repository_tree']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'tree_analysis' in result

    @pytest.mark.asyncio
    async def test_gitlab_compare_branches_with_context(self, registered_tools, mock_gitlab_client):
        """Test branch comparison with context."""
        mock_gitlab_client.gl.projects.get.return_value.repository_compare.return_value = {
            'commits': [],
            'diffs': []
        }
        
        func = registered_tools['gitlab_compare_branches']
        result = await func(project_id="123", from_ref="main", to_ref="develop")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_diff_with_context(self, registered_tools, mock_gitlab_client):
        """Test commit diff with context."""
        mock_commit = Mock()
        mock_commit.diff.return_value = [{'old_path': 'a.py'}]
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit_diff']
        result = await func(project_id="123", commit_sha="abc")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_comments_with_context(self, registered_tools, mock_gitlab_client):
        """Test commit comments with context."""
        mock_comment = Mock()
        mock_comment.asdict.return_value = {'note': 'comment'}
        mock_commit = Mock()
        mock_commit.comments.list.return_value = [mock_comment]
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit_comments']
        result = await func(project_id="123", commit_sha="abc")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_statuses_with_context(self, registered_tools, mock_gitlab_client):
        """Test commit statuses with context."""
        mock_status = Mock()
        mock_status.asdict.return_value = {'status': 'success'}
        mock_commit = Mock()
        mock_commit.statuses.list.return_value = [mock_status]
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit_statuses']
        result = await func(project_id="123", commit_sha="abc")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_blame_with_context(self, registered_tools, mock_gitlab_client):
        """Test file blame with context."""
        mock_gitlab_client.gl.projects.get.return_value.files.blame.return_value = [
            {'commit': {'id': 'abc'}}
        ]
        
        func = registered_tools['gitlab_get_file_blame']
        result = await func(project_id="123", file_path="test.py", ref="develop")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_contributors_with_context(self, registered_tools, mock_gitlab_client):
        """Test repository contributors with context."""
        mock_gitlab_client.gl.projects.get.return_value.repository_contributors.return_value = [
            {'name': 'John', 'commits': 10}
        ]
        
        func = registered_tools['gitlab_get_repository_contributors']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_archive_with_context(self, registered_tools, mock_gitlab_client):
        """Test repository archive with context."""
        mock_gitlab_client.gl.projects.get.return_value.repository_archive.return_value = b'data'
        
        func = registered_tools['gitlab_get_repository_archive']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_commit_refs_with_context(self, registered_tools, mock_gitlab_client):
        """Test commit refs with context."""
        mock_commit = Mock()
        mock_commit.refs.return_value = [{'type': 'branch', 'name': 'main'}]
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_list_commit_refs']
        result = await func(project_id="123", commit_sha="abc")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_history_with_context(self, registered_tools, mock_gitlab_client):
        """Test file history with context."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc'}
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_get_file_history']
        result = await func(project_id="123", file_path="test.py", max_results=5)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_search_repository_files_with_context(self, registered_tools, mock_gitlab_client):
        """Test repository file search with context."""
        mock_gitlab_client.gl.projects.get.return_value.search.return_value = [
            {'path': 'test.py'}
        ]
        
        func = registered_tools['gitlab_search_repository_files']
        result = await func(project_id="123", query="test", max_results=10)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_size_with_context(self, registered_tools, mock_gitlab_client):
        """Test repository size with context."""
        mock_project = Mock()
        mock_project.asdict.return_value = {
            'statistics': {'repository_size': 1024000}
        }
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_repository_size']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_submodules_with_context(self, registered_tools, mock_gitlab_client):
        """Test submodules listing with context."""
        mock_gitlab_client.gl.projects.get.return_value.submodules.list.return_value = [
            Mock(asdict=Mock(return_value={'name': 'sub'}))
        ]
        
        func = registered_tools['gitlab_list_submodules']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_with_protected(self, registered_tools, mock_gitlab_client):
        """Test branch listing with protected branches."""
        mock_branch = Mock()
        mock_branch.asdict.return_value = {
            'name': 'main',
            'protected': True,
            'commit': {'id': 'abc', 'committed_date': '2024-01-01'}
        }
        mock_gitlab_client.gl.projects.get.return_value.branches.list.return_value = [mock_branch]
        
        func = registered_tools['gitlab_list_branches']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_feature_branch(self, registered_tools, mock_gitlab_client):
        """Test branch listing with feature branches."""
        mock_branch = Mock()
        mock_branch.asdict.return_value = {
            'name': 'feature/test',
            'protected': False,
            'commit': {'id': 'abc'}
        }
        mock_gitlab_client.gl.projects.get.return_value.branches.list.return_value = [mock_branch]
        
        func = registered_tools['gitlab_list_branches']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_merge_commit(self, registered_tools, mock_gitlab_client):
        """Test commit listing with merge commits."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {
            'id': 'abc',
            'message': 'Merge branch feature',
            'parent_ids': ['parent1', 'parent2']
        }
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_list_commits']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_merge_commit(self, registered_tools, mock_gitlab_client):
        """Test commit retrieval for merge commit."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {
            'id': 'abc',
            'message': 'Merge branch',
            'parent_ids': ['p1', 'p2']
        }
        mock_commit.stats = {'additions': 10}
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit']
        result = await func(commit_sha="abc", project_id="123")
        
        assert result['commit']['id'] == 'abc'

    @pytest.mark.asyncio
    async def test_gitlab_list_repository_tree_with_files_and_dirs(self, registered_tools, mock_gitlab_client):
        """Test repository tree with mixed files and directories."""
        items = [
            {'name': 'file1.py', 'type': 'blob', 'path': 'src/file1.py'},
            {'name': 'file2.js', 'type': 'blob', 'path': 'src/file2.js'},
            {'name': 'dir1', 'type': 'tree', 'path': 'src/dir1'},
            {'name': 'dir2', 'type': 'tree', 'path': 'src/dir2'}
        ]
        mock_gitlab_client.gl.projects.get.return_value.repository_tree.return_value = items
        
        func = registered_tools['gitlab_list_repository_tree']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'tree_analysis' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_with_analysis(self, registered_tools, mock_gitlab_client):
        """Test file content with file analysis."""
        import base64
        
        content = "line1\nline2\nline3"
        mock_file = Mock()
        mock_file.content = base64.b64encode(content.encode()).decode()
        mock_file.encoding = 'base64'
        mock_file.blob_id = 'blob123'
        mock_file.commit_id = 'abc'
        mock_file.last_commit_id = 'abc'
        mock_gitlab_client.gl.projects.get.return_value.files.get.return_value = mock_file
        
        func = registered_tools['gitlab_get_file_content']
        result = await func(project_id="123", file_path="test.py")
        
        assert 'file_analysis' in result
        assert result['file_analysis']['line_count'] == 3

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_release_branch(self, registered_tools, mock_gitlab_client):
        """Test branch listing with release branches."""
        mock_branch = Mock()
        mock_branch.asdict.return_value = {
            'name': 'release/v1.0',
            'protected': False,
            'commit': {'id': 'abc'}
        }
        mock_gitlab_client.gl.projects.get.return_value.branches.list.return_value = [mock_branch]
        
        func = registered_tools['gitlab_list_branches']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_no_extension(self, registered_tools, mock_gitlab_client):
        """Test file content without extension."""
        import base64
        
        content = "content"
        mock_file = Mock()
        mock_file.content = base64.b64encode(content.encode()).decode()
        mock_file.encoding = 'base64'
        mock_file.blob_id = 'blob123'
        mock_file.commit_id = 'abc'
        mock_file.last_commit_id = 'abc'
        mock_gitlab_client.gl.projects.get.return_value.files.get.return_value = mock_file
        
        func = registered_tools['gitlab_get_file_content']
        result = await func(project_id="123", file_path="README")
        
        assert 'file_analysis' in result
        assert result['file_analysis']['file_extension'] is None

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_with_issue_refs(self, registered_tools, mock_gitlab_client):
        """Test commit listing with issue references."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {
            'id': 'abc',
            'message': 'Fix #123 and closes #456',
            'parent_ids': []
        }
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_list_commits']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_with_issue_refs(self, registered_tools, mock_gitlab_client):
        """Test commit retrieval with issue references."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {
            'id': 'abc',
            'message': 'Fixes #789',
            'parent_ids': []
        }
        mock_commit.stats = {}
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit']
        result = await func(commit_sha="abc", project_id="123")
        
        assert result['commit']['id'] == 'abc'

    @pytest.mark.asyncio
    async def test_gitlab_get_file_blame_smart_search_no_matches(self, registered_tools, mock_gitlab_client):
        """Test file blame with smart search returning no matches."""
        mock_project = Mock()
        mock_project.files.blame.side_effect = Exception("Not found")
        mock_project.search.return_value = []
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_blame']
        result = await func(project_id="123", file_path="longfilename.py")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_file_blame_smart_search_single_match(self, registered_tools, mock_gitlab_client):
        """Test file blame with smart search single match."""
        mock_project = Mock()
        mock_project.files.blame.side_effect = [
            Exception("Not found"),
            [{'commit': {'id': 'abc'}}]
        ]
        mock_project.search.return_value = [{'path': 'src/test.py'}]
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_blame']
        result = await func(project_id="123", file_path="test.py")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_file_blame_smart_search_multiple_matches(self, registered_tools, mock_gitlab_client):
        """Test file blame with smart search multiple matches."""
        mock_project = Mock()
        mock_project.files.blame.side_effect = Exception("Not found")
        mock_project.search.return_value = [
            {'path': 'src/test.py'},
            {'path': 'tests/test.py'}
        ]
        
        mock_file = Mock()
        mock_file.last_commit_id = 'abc'
        mock_project.files.get.return_value = mock_file
        
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_file_blame']
        result = await func(project_id="123", file_path="test.py")
        
        assert isinstance(result, list)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_gitlab_list_tags_max_results(self, registered_tools, mock_gitlab_client):
        """Test tag listing with max results."""
        tags = [Mock(asdict=Mock(return_value={'name': f'v{i}.0'})) for i in range(50)]
        mock_gitlab_client.gl.projects.get.return_value.tags.list.return_value = tags
        
        func = registered_tools['gitlab_list_tags']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, list)
        assert len(result) <= 10

    @pytest.mark.asyncio
    async def test_gitlab_get_repository_contributors_max_results(self, registered_tools, mock_gitlab_client):
        """Test repository contributors with max results."""
        contributors = [{'name': f'User{i}', 'commits': i} for i in range(100)]
        mock_gitlab_client.gl.projects.get.return_value.repository_contributors.return_value = contributors
        
        func = registered_tools['gitlab_get_repository_contributors']
        result = await func(project_id="123", max_results=20)
        
        assert isinstance(result, list)
        assert len(result) <= 20

    @pytest.mark.asyncio
    async def test_gitlab_search_repository_files_max_results(self, registered_tools, mock_gitlab_client):
        """Test repository file search with max results."""
        files = [{'path': f'file{i}.py'} for i in range(100)]
        mock_gitlab_client.gl.projects.get.return_value.search.return_value = files
        
        func = registered_tools['gitlab_search_repository_files']
        result = await func(project_id="123", query="test", max_results=15)
        
        assert isinstance(result, list)
        assert len(result) <= 15

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_model_creation_error(self, registered_tools, mock_gitlab_client):
        """Test branch listing when model creation fails."""
        mock_branch = Mock()
        # Invalid data that will cause model creation to fail
        mock_branch.asdict.return_value = {
            'name': 'test',
            'commit': None  # This will cause model creation to fail
        }
        mock_gitlab_client.gl.projects.get.return_value.branches.list.return_value = [mock_branch]
        
        func = registered_tools['gitlab_list_branches']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_model_creation_error(self, registered_tools, mock_gitlab_client):
        """Test commit listing when model creation fails."""
        mock_commit = Mock()
        # Invalid data that will cause model creation to fail
        mock_commit.asdict.return_value = {
            'id': 'abc',
            'message': None  # This might cause model creation to fail
        }
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = [mock_commit]
        
        func = registered_tools['gitlab_list_commits']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_commit_model_creation_error(self, registered_tools, mock_gitlab_client):
        """Test commit retrieval when model creation fails."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {
            'id': 'abc',
            'message': None  # Invalid data
        }
        mock_commit.stats = {}
        mock_gitlab_client.gl.projects.get.return_value.commits.get.return_value = mock_commit
        
        func = registered_tools['gitlab_get_commit']
        result = await func(commit_sha="abc", project_id="123")
        
        assert result['commit']['id'] == 'abc'

    @pytest.mark.asyncio
    async def test_gitlab_list_commits_with_multiple_authors(self, registered_tools, mock_gitlab_client):
        """Test commit listing with multiple authors."""
        commits = []
        for i in range(5):
            mock_commit = Mock()
            mock_commit.asdict.return_value = {
                'id': f'abc{i}',
                'message': f'Commit {i}',
                'author_name': f'Author{i}',
                'parent_ids': []
            }
            commits.append(mock_commit)
        
        mock_gitlab_client.gl.projects.get.return_value.commits.list.return_value = commits
        
        func = registered_tools['gitlab_list_commits']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'commit_analysis' in result

    @pytest.mark.asyncio
    async def test_gitlab_list_branches_with_multiple_types(self, registered_tools, mock_gitlab_client):
        """Test branch listing with multiple branch types."""
        branches = [
            Mock(asdict=Mock(return_value={'name': 'main', 'protected': True, 'commit': {'id': 'a'}})),
            Mock(asdict=Mock(return_value={'name': 'feature/test', 'protected': False, 'commit': {'id': 'b'}})),
            Mock(asdict=Mock(return_value={'name': 'release/v1.0', 'protected': False, 'commit': {'id': 'c'}})),
        ]
        mock_gitlab_client.gl.projects.get.return_value.branches.list.return_value = branches
        
        func = registered_tools['gitlab_list_branches']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'branch_analysis' in result

    @pytest.mark.asyncio
    async def test_gitlab_list_repository_tree_with_extension_analysis(self, registered_tools, mock_gitlab_client):
        """Test repository tree with file extension analysis."""
        items = [
            {'name': 'file1.py', 'type': 'blob', 'path': 'src/file1.py'},
            {'name': 'file2.py', 'type': 'blob', 'path': 'src/file2.py'},
            {'name': 'file3.js', 'type': 'blob', 'path': 'src/file3.js'},
            {'name': 'README.md', 'type': 'blob', 'path': 'README.md'},
        ]
        mock_gitlab_client.gl.projects.get.return_value.repository_tree.return_value = items
        
        func = registered_tools['gitlab_list_repository_tree']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'tree_analysis' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_file_content_with_extension_analysis(self, registered_tools, mock_gitlab_client):
        """Test file content with extension analysis."""
        import base64
        
        content = "def test():\n    pass"
        mock_file = Mock()
        mock_file.content = base64.b64encode(content.encode()).decode()
        mock_file.encoding = 'base64'
        mock_file.blob_id = 'blob123'
        mock_file.commit_id = 'abc'
        mock_file.last_commit_id = 'abc'
        mock_gitlab_client.gl.projects.get.return_value.files.get.return_value = mock_file
        
        func = registered_tools['gitlab_get_file_content']
        result = await func(project_id="123", file_path="test.py")
        
        assert 'file_analysis' in result
        assert result['file_analysis']['file_extension'] == 'py'
