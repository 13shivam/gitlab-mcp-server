"""Unit tests for issue_tools.py"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from src.tools.issue_tools import register_issue_tools


class TestIssueTools:
    """Test cases for issue tools."""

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
        
        # Mock project and issues
        mock_project = Mock()
        mock_issue = Mock()
        mock_issue.asdict.return_value = {'id': 1, 'title': 'Test Issue', 'state': 'opened'}
        
        mock_project.issues = Mock()
        mock_project.issues.list.return_value = [mock_issue]
        mock_project.issues.get.return_value = mock_issue
        
        client.gl.projects.get.return_value = mock_project
        
        # Mock async methods
        client.get_issues = AsyncMock(return_value=[{'id': 1, 'title': 'Test Issue'}])
        client.get_issue = AsyncMock(return_value={'id': 1, 'title': 'Test Issue'})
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
        
        with patch('src.tools.issue_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.issue_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.issue_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.issue_tools.ContentContext'), \
             patch('src.tools.issue_tools.ContextExtractor'):
            
            register_issue_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        return tools

    @pytest.mark.asyncio
    async def test_gitlab_list_issues_smart_success(self, registered_tools):
        """Test smart issue listing."""
        func = registered_tools['gitlab_list_issues_smart']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, dict)
        assert 'issues' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_issue_smart_success(self, registered_tools):
        """Test smart issue retrieval."""
        func = registered_tools['gitlab_get_issue_smart']
        result = await func(issue_iid=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_issues_success(self, registered_tools, mock_gitlab_client):
        """Test issue listing."""
        func = registered_tools['gitlab_list_issues']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_issue_success(self, registered_tools, mock_gitlab_client):
        """Test issue retrieval."""
        func = registered_tools['gitlab_get_issue']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_search_issues_contextual_success(self, registered_tools):
        """Test contextual issue search."""
        func = registered_tools['gitlab_search_issues_contextual']
        result = await func(query="test")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_issues_by_labels_success(self, registered_tools, mock_gitlab_client):
        """Test listing issues by labels."""
        func = registered_tools['gitlab_list_issues_by_labels']
        result = await func(project_id="123", labels="bug,urgent")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_issues_without_assignee_success(self, registered_tools, mock_gitlab_client):
        """Test listing issues without assignee."""
        func = registered_tools['gitlab_list_issues_without_assignee']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_issue_notes_success(self, registered_tools, mock_gitlab_client):
        """Test getting issue notes."""
        mock_note = Mock()
        mock_note.asdict.return_value = {'id': 1, 'body': 'Test note'}
        mock_gitlab_client.gl.projects.get.return_value.issues.get.return_value.notes.list.return_value = [mock_note]
        
        func = registered_tools['gitlab_get_issue_notes']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_issue_time_stats_success(self, registered_tools, mock_gitlab_client):
        """Test getting issue time stats."""
        mock_gitlab_client.gl.projects.get.return_value.issues.get.return_value.time_stats.return_value = {
            'time_estimate': 3600,
            'total_time_spent': 1800
        }
        
        func = registered_tools['gitlab_get_issue_time_stats']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_issue_participants_success(self, registered_tools, mock_gitlab_client):
        """Test getting issue participants."""
        mock_participant = Mock()
        mock_participant.asdict.return_value = {'id': 1, 'name': 'User'}
        mock_gitlab_client.gl.projects.get.return_value.issues.get.return_value.participants.return_value = [mock_participant]
        
        func = registered_tools['gitlab_get_issue_participants']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, list)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_gitlab_list_issue_links_success(self, registered_tools, mock_gitlab_client):
        """Test listing issue links."""
        mock_link = Mock()
        mock_link.asdict.return_value = {'id': 1, 'link_type': 'relates_to'}
        mock_gitlab_client.gl.projects.get.return_value.issues.get.return_value.links.list.return_value = [mock_link]
        
        func = registered_tools['gitlab_list_issue_links']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_issue_resource_label_events_success(self, registered_tools, mock_gitlab_client):
        """Test getting issue label events."""
        mock_event = Mock()
        mock_event.asdict.return_value = {'id': 1, 'action': 'add', 'label': 'bug'}
        mock_gitlab_client.gl.projects.get.return_value.issues.get.return_value.resourcelabelevents.list.return_value = [mock_event]
        
        func = registered_tools['gitlab_get_issue_resource_label_events']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_issue_resource_milestone_events_success(self, registered_tools, mock_gitlab_client):
        """Test getting issue milestone events."""
        mock_event = Mock()
        mock_event.asdict.return_value = {'id': 1, 'action': 'add', 'milestone': 'v1.0'}
        mock_gitlab_client.gl.projects.get.return_value.issues.get.return_value.resourcemilestoneevents.list.return_value = [mock_event]
        
        func = registered_tools['gitlab_get_issue_resource_milestone_events']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_issue_resource_state_events_success(self, registered_tools, mock_gitlab_client):
        """Test getting issue state events."""
        mock_event = Mock()
        mock_event.asdict.return_value = {'id': 1, 'state': 'closed'}
        mock_gitlab_client.gl.projects.get.return_value.issues.get.return_value.resourcestateevents.list.return_value = [mock_event]
        
        func = registered_tools['gitlab_get_issue_resource_state_events']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_issues_by_milestone_success(self, registered_tools, mock_gitlab_client):
        """Test listing issues by milestone."""
        func = registered_tools['gitlab_list_issues_by_milestone']
        result = await func(project_id="123", milestone="v1.0")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_overdue_issues_success(self, registered_tools, mock_gitlab_client):
        """Test listing overdue issues."""
        from datetime import datetime, timedelta
        overdue_date = (datetime.now() - timedelta(days=5)).strftime('%Y-%m-%d')
        
        mock_issue = Mock()
        mock_issue.due_date = overdue_date
        mock_issue.asdict.return_value = {'id': 1, 'title': 'Overdue Issue', 'due_date': overdue_date}
        mock_gitlab_client.gl.projects.get.return_value.issues.list.return_value = [mock_issue]
        
        func = registered_tools['gitlab_list_overdue_issues']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_issues_without_milestone_success(self, registered_tools, mock_gitlab_client):
        """Test listing issues without milestone."""
        func = registered_tools['gitlab_list_issues_without_milestone']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_issues_without_labels_success(self, registered_tools, mock_gitlab_client):
        """Test listing issues without labels."""
        mock_issue = Mock()
        mock_issue.labels = []
        mock_issue.asdict.return_value = {'id': 1, 'title': 'Unlabeled Issue', 'labels': []}
        mock_gitlab_client.gl.projects.get.return_value.issues.list.return_value = [mock_issue]
        
        func = registered_tools['gitlab_list_issues_without_labels']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_issues_by_weight_success(self, registered_tools, mock_gitlab_client):
        """Test listing issues by weight."""
        func = registered_tools['gitlab_list_issues_by_weight']
        result = await func(project_id="123", weight=5)
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_list_confidential_issues_success(self, registered_tools, mock_gitlab_client):
        """Test listing confidential issues."""
        func = registered_tools['gitlab_list_confidential_issues']
        result = await func(project_id="123")
        
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_gitlab_get_issue_related_merge_requests_success(self, registered_tools, mock_gitlab_client):
        """Test getting related merge requests."""
        mock_mr = Mock()
        mock_mr.asdict.return_value = {'id': 1, 'title': 'Related MR'}
        mock_gitlab_client.gl.projects.get.return_value.issues.get.return_value.related_merge_requests.return_value = [mock_mr]
        
        func = registered_tools['gitlab_get_issue_related_merge_requests']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, list)

    # Error handling tests
    @pytest.mark.asyncio
    async def test_gitlab_get_issue_participants_error(self, registered_tools, mock_gitlab_client):
        """Test error handling for get issue participants."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("API Error")
        
        func = registered_tools['gitlab_get_issue_participants']
        result = await func(project_id="123", issue_iid=1)
        
        assert isinstance(result, list)
        assert "error" in result[0]

    @pytest.mark.asyncio
    async def test_gitlab_list_overdue_issues_no_due_date(self, registered_tools, mock_gitlab_client):
        """Test overdue issues with no due date."""
        mock_issue = Mock()
        mock_issue.due_date = None
        mock_gitlab_client.gl.projects.get.return_value.issues.list.return_value = [mock_issue]
        
        func = registered_tools['gitlab_list_overdue_issues']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert len(result) == 0

    @pytest.mark.asyncio
    async def test_gitlab_list_issues_without_labels_with_labels(self, registered_tools, mock_gitlab_client):
        """Test issues without labels when issue has labels."""
        mock_issue = Mock()
        mock_issue.labels = ['bug', 'feature']
        mock_gitlab_client.gl.projects.get.return_value.issues.list.return_value = [mock_issue]
        
        func = registered_tools['gitlab_list_issues_without_labels']
        result = await func(project_id="123")
        
        assert isinstance(result, list)
        assert len(result) == 0

    def test_register_issue_tools_creates_functions(self, mock_mcp, mock_gitlab_client, mock_settings):
        """Test that register_issue_tools creates the expected functions."""
        with patch('src.tools.issue_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.issue_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.issue_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.issue_tools.ContentContext'), \
             patch('src.tools.issue_tools.ContextExtractor'):
            
            register_issue_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        assert mock_mcp.tool.call_count > 20
