"""Unit tests for project_tools.py"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from src.tools.project_tools import register_project_tools


class TestProjectTools:
    """Test cases for project tools."""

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
        
        # Mock project
        mock_project = Mock()
        mock_project.asdict.return_value = {'id': 1, 'name': 'test-project'}
        mock_project.members = Mock()
        mock_project.variables = Mock()
        mock_project.languages.return_value = {'Python': 80.5, 'JavaScript': 19.5}
        
        client.gl.projects.list.return_value = [mock_project]
        client.gl.projects.get.return_value = mock_project
        
        # Mock async methods
        client.get_projects = AsyncMock(return_value=[{'id': 1, 'name': 'test-project'}])
        client.get_project = AsyncMock(return_value={'id': 1, 'name': 'test-project'})
        
        # Mock enhanced context with proper attributes
        mock_context = Mock()
        mock_context.user_mentions = []
        mock_context.project_mentions = []
        client._process_content = AsyncMock(return_value=("processed", mock_context))
        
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
        
        with patch('src.tools.project_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.project_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.project_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.project_tools.ContentContext'):
            
            register_project_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        return tools

    @pytest.mark.asyncio
    async def test_gitlab_list_projects_success(self, registered_tools):
        """Test successful project listing."""
        func = registered_tools['gitlab_list_projects']
        result = await func(max_results=10)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_success(self, registered_tools):
        """Test successful project retrieval."""
        func = registered_tools['gitlab_get_project']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'id' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_project_members_success(self, registered_tools, mock_gitlab_client):
        """Test successful project members retrieval."""
        mock_member = Mock()
        mock_member.asdict.return_value = {'id': 1, 'username': 'user1', 'access_level': 40}
        mock_gitlab_client.gl.projects.get.return_value.members.list.return_value = [mock_member]
        
        func = registered_tools['gitlab_get_project_members']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'members' in result
        assert result['project_id'] == "123"

    @pytest.mark.asyncio
    async def test_gitlab_get_project_variables_success(self, registered_tools, mock_gitlab_client):
        """Test successful project variables retrieval."""
        mock_var = Mock()
        mock_var.asdict.return_value = {'key': 'TEST_VAR', 'value': 'test_value'}
        mock_gitlab_client.gl.projects.get.return_value.variables.list.return_value = [mock_var]
        
        func = registered_tools['gitlab_get_project_variables']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'variables' in result
        assert result['project_id'] == "123"

    @pytest.mark.asyncio
    async def test_gitlab_get_project_languages_success(self, registered_tools, mock_gitlab_client):
        """Test successful project languages retrieval."""
        mock_gitlab_client.gl.projects.get.return_value.languages.return_value = {'Python': 80.5}
        
        func = registered_tools['gitlab_get_project_languages']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'languages' in result
        assert result['project_id'] == "123"

    @pytest.mark.asyncio
    async def test_gitlab_search_projects_smart_success(self, registered_tools):
        """Test smart project search."""
        func = registered_tools['gitlab_search_projects_smart']
        result = await func(query="test")
        
        assert isinstance(result, dict)

    def test_register_project_tools_creates_functions(self, mock_mcp, mock_gitlab_client, mock_settings):
        """Test that register_project_tools creates the expected functions."""
        with patch('src.tools.project_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.project_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.project_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.project_tools.ContentContext'):
            
            register_project_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        assert mock_mcp.tool.call_count > 15

    @pytest.mark.asyncio
    async def test_gitlab_get_project_statistics_success(self, registered_tools, mock_gitlab_client):
        """Test project statistics retrieval."""
        mock_project = Mock()
        mock_project.asdict.return_value = {
            'id': 1,
            'statistics': {
                'commit_count': 100,
                'storage_size': 1024000,
                'repository_size': 512000
            }
        }
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        func = registered_tools['gitlab_get_project_statistics']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)
        assert 'statistics' in result

    @pytest.mark.asyncio
    async def test_gitlab_list_project_forks_success(self, registered_tools, mock_gitlab_client):
        """Test project forks listing."""
        mock_fork = Mock()
        mock_fork.asdict.return_value = {'id': 2, 'name': 'forked-project'}
        mock_gitlab_client.gl.projects.get.return_value.forks.list.return_value = [mock_fork]
        
        func = registered_tools['gitlab_list_project_forks']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_hooks_success(self, registered_tools, mock_gitlab_client):
        """Test project hooks retrieval."""
        mock_hook = Mock()
        mock_hook.asdict.return_value = {'id': 1, 'url': 'https://example.com/hook'}
        mock_gitlab_client.gl.projects.get.return_value.hooks.list.return_value = [mock_hook]
        
        func = registered_tools['gitlab_get_project_hooks']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_deploy_keys_success(self, registered_tools, mock_gitlab_client):
        """Test project deploy keys retrieval."""
        mock_key = Mock()
        mock_key.asdict.return_value = {'id': 1, 'title': 'Deploy Key', 'key': 'ssh-rsa...'}
        mock_gitlab_client.gl.projects.get.return_value.keys.list.return_value = [mock_key]
        
        func = registered_tools['gitlab_get_project_deploy_keys']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_labels_success(self, registered_tools, mock_gitlab_client):
        """Test project labels retrieval."""
        mock_label = Mock()
        mock_label.asdict.return_value = {'id': 1, 'name': 'bug', 'color': '#FF0000'}
        mock_gitlab_client.gl.projects.get.return_value.labels.list.return_value = [mock_label]
        
        func = registered_tools['gitlab_get_project_labels']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_milestones_success(self, registered_tools, mock_gitlab_client):
        """Test project milestones retrieval."""
        mock_milestone = Mock()
        mock_milestone.asdict.return_value = {'id': 1, 'title': 'v1.0', 'state': 'active'}
        mock_gitlab_client.gl.projects.get.return_value.milestones.list.return_value = [mock_milestone]
        
        func = registered_tools['gitlab_get_project_milestones']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_environments_success(self, registered_tools, mock_gitlab_client):
        """Test project environments retrieval."""
        mock_env = Mock()
        mock_env.asdict.return_value = {'id': 1, 'name': 'production', 'state': 'available'}
        mock_gitlab_client.gl.projects.get.return_value.environments.list.return_value = [mock_env]
        
        func = registered_tools['gitlab_get_project_environments']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_releases_success(self, registered_tools, mock_gitlab_client):
        """Test project releases retrieval."""
        mock_release = Mock()
        mock_release.asdict.return_value = {'tag_name': 'v1.0.0', 'name': 'Release 1.0'}
        mock_gitlab_client.gl.projects.get.return_value.releases.list.return_value = [mock_release]
        
        func = registered_tools['gitlab_get_project_releases']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_snippets_success(self, registered_tools, mock_gitlab_client):
        """Test project snippets retrieval."""
        mock_snippet = Mock()
        mock_snippet.asdict.return_value = {'id': 1, 'title': 'Test Snippet'}
        mock_gitlab_client.gl.projects.get.return_value.snippets.list.return_value = [mock_snippet]
        
        func = registered_tools['gitlab_get_project_snippets']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_access_tokens_success(self, registered_tools, mock_gitlab_client):
        """Test project access tokens retrieval."""
        mock_token = Mock()
        mock_token.asdict.return_value = {'id': 1, 'name': 'Deploy Token', 'active': True}
        mock_gitlab_client.gl.projects.get.return_value.access_tokens.list.return_value = [mock_token]
        
        func = registered_tools['gitlab_get_project_access_tokens']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_badges_success(self, registered_tools, mock_gitlab_client):
        """Test project badges retrieval."""
        mock_badge = Mock()
        mock_badge.asdict.return_value = {'id': 1, 'name': 'coverage', 'link_url': 'https://example.com'}
        mock_gitlab_client.gl.projects.get.return_value.badges.list.return_value = [mock_badge]
        
        func = registered_tools['gitlab_get_project_badges']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_protected_branches_success(self, registered_tools, mock_gitlab_client):
        """Test project protected branches retrieval."""
        mock_branch = Mock()
        mock_branch.asdict.return_value = {'name': 'main', 'push_access_levels': []}
        mock_gitlab_client.gl.projects.get.return_value.protectedbranches.list.return_value = [mock_branch]
        
        func = registered_tools['gitlab_get_project_protected_branches']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_protected_tags_success(self, registered_tools, mock_gitlab_client):
        """Test project protected tags retrieval."""
        mock_tag = Mock()
        mock_tag.asdict.return_value = {'name': 'v*', 'create_access_levels': []}
        mock_gitlab_client.gl.projects.get.return_value.protectedtags.list.return_value = [mock_tag]
        
        func = registered_tools['gitlab_get_project_protected_tags']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_push_rules_success(self, registered_tools, mock_gitlab_client):
        """Test project push rules retrieval."""
        mock_rules = Mock()
        mock_rules.asdict.return_value = {'commit_message_regex': '^JIRA', 'branch_name_regex': ''}
        mock_gitlab_client.gl.projects.get.return_value.pushrules.get.return_value = mock_rules
        
        func = registered_tools['gitlab_get_project_push_rules']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_statistics_error(self, registered_tools, mock_gitlab_client):
        """Test project statistics error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_get_project_statistics']
        result = await func(project_id="999")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_project_forks_error(self, registered_tools, mock_gitlab_client):
        """Test project forks error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_list_project_forks']
        result = await func(project_id="999")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_project_hooks_error(self, registered_tools, mock_gitlab_client):
        """Test project hooks error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Not found")
        
        func = registered_tools['gitlab_get_project_hooks']
        result = await func(project_id="999")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_project_milestones_with_state(self, registered_tools, mock_gitlab_client):
        """Test project milestones with state filter."""
        mock_milestone = Mock()
        mock_milestone.asdict.return_value = {'id': 1, 'title': 'v1.0', 'state': 'active'}
        mock_gitlab_client.gl.projects.get.return_value.milestones.list.return_value = [mock_milestone]
        
        func = registered_tools['gitlab_get_project_milestones']
        result = await func(project_id="123", state="active")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_members_with_role_analysis(self, registered_tools, mock_gitlab_client):
        """Test project members with role analysis."""
        members = []
        for i, level in enumerate([50, 40, 30, 20, 10]):  # Owner, Maintainer, Developer, Reporter, Guest
            mock_member = Mock()
            mock_member.asdict.return_value = {
                'id': i,
                'username': f'user{i}',
                'access_level': level
            }
            members.append(mock_member)
        
        mock_gitlab_client.gl.projects.get.return_value.members.list.return_value = members
        
        func = registered_tools['gitlab_get_project_members']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, dict)
        assert 'members' in result

    @pytest.mark.asyncio
    async def test_gitlab_list_projects_with_filters(self, registered_tools):
        """Test project listing with filters."""
        func = registered_tools['gitlab_list_projects']
        result = await func(max_results=5)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_with_context(self, registered_tools, mock_gitlab_client):
        """Test project retrieval with conversation context."""
        mock_project = Mock()
        mock_project.asdict.return_value = {'id': 456, 'name': 'context-project'}
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 456
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project']
            result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_search_projects_smart_with_context(self, registered_tools, mock_gitlab_client):
        """Test smart project search with context extraction."""
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            
            func = registered_tools['gitlab_search_projects_smart']
            result = await func(query="test")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_members_no_project(self, registered_tools):
        """Test project members without project ID."""
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_members']
            result = await func()
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_project_variables_no_project(self, registered_tools):
        """Test project variables without project ID."""
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_variables']
            result = await func()
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_project_statistics_no_project(self, registered_tools):
        """Test project statistics without project ID."""
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_statistics']
            result = await func()
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_project_languages_no_project(self, registered_tools):
        """Test project languages without project ID."""
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_languages']
            result = await func()
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_project_members_with_context_project_path(self, registered_tools, mock_gitlab_client):
        """Test project members with context using project_path."""
        mock_member = Mock()
        mock_member.asdict.return_value = {'id': 1, 'username': 'user1'}
        mock_gitlab_client.gl.projects.get.return_value.members.list.return_value = [mock_member]
        
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/project'
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_members']
            result = await func(conversation_context="group/project")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_variables_with_context(self, registered_tools, mock_gitlab_client):
        """Test project variables with context extraction."""
        mock_var = Mock()
        mock_var.asdict.return_value = {'key': 'VAR', 'value': 'val'}
        mock_gitlab_client.gl.projects.get.return_value.variables.list.return_value = [mock_var]
        
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 789
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_variables']
            result = await func(conversation_context="project 789")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_statistics_with_context(self, registered_tools, mock_gitlab_client):
        """Test project statistics with context extraction."""
        mock_project = Mock()
        mock_project.asdict.return_value = {'id': 1, 'statistics': {'commit_count': 100}}
        mock_gitlab_client.gl.projects.get.return_value = mock_project
        
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/proj'
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_statistics']
            result = await func(conversation_context="group/proj")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_languages_with_context(self, registered_tools, mock_gitlab_client):
        """Test project languages with context extraction."""
        mock_gitlab_client.gl.projects.get.return_value.languages.return_value = {'Python': 90}
        
        with patch('src.tools.project_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 999
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_project_languages']
            result = await func(conversation_context="project 999")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_project_variables_error(self, registered_tools, mock_gitlab_client):
        """Test project variables error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_project_variables']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_project_languages_error(self, registered_tools, mock_gitlab_client):
        """Test project languages error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_project_languages']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_project_members_error(self, registered_tools, mock_gitlab_client):
        """Test project members error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_project_members']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_project_deploy_keys_error(self, registered_tools, mock_gitlab_client):
        """Test deploy keys error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_project_deploy_keys']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_project_labels_error(self, registered_tools, mock_gitlab_client):
        """Test labels error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_project_labels']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_get_project_milestones_error(self, registered_tools, mock_gitlab_client):
        """Test milestones error handling."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_project_milestones']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert "error" in result[0]
