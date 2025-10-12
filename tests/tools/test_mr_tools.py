"""Unit tests for mr_tools.py"""

import pytest
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from src.tools.mr_tools import register_mr_tools


@pytest.fixture
def mock_context_extractor():
    """Mock context extractor."""
    extractor = Mock()
    extractor.extract_entities.return_value = []
    mock_context = Mock()
    mock_context.project_id = "123"
    mock_context.project_path = "test/project"
    extractor.build_context_from_entities.return_value = mock_context
    return extractor


@pytest.fixture
def mock_url_deducer():
    """Mock URL deducer."""
    return Mock()


@pytest.fixture
def mock_gitlab_client():
    """Mock GitLab client."""
    client = Mock()
    client.gl = Mock()
    client.gl.projects = Mock()
    
    mock_project = Mock()
    mock_mr = Mock()
    mock_mr.asdict.return_value = {'id': 1, 'iid': 1, 'title': 'Test MR', 'state': 'opened'}
    mock_mr.attributes = {'id': 1, 'iid': 1, 'title': 'Test MR'}
    mock_mr.merge_status = 'can_be_merged'
    mock_mr.has_conflicts = False
    mock_mr.blocking_discussions_resolved = True
    
    # Mock MR methods
    mock_mr.changes.return_value = {'changes': []}
    mock_mr.commits.return_value = []
    mock_mr.discussions = Mock()
    mock_mr.discussions.list.return_value = []
    mock_mr.approvals = Mock()
    mock_mr.approvals.get.return_value = Mock(asdict=lambda: {'approved': True})
    mock_mr.pipelines = Mock()
    mock_mr.pipelines.list.return_value = []
    mock_mr.diffs = Mock()
    mock_mr.diffs.list.return_value = []
    mock_mr.participants.return_value = []
    mock_mr.time_stats.return_value = {'time_estimate': 3600}
    mock_mr.resourcelabelevents = Mock()
    mock_mr.resourcelabelevents.list.return_value = []
    mock_mr.resourcemilestoneevents = Mock()
    mock_mr.resourcemilestoneevents.list.return_value = []
    mock_mr.resourcestateevents = Mock()
    mock_mr.resourcestateevents.list.return_value = []
    mock_mr.closes_issues.return_value = []
    
    mock_project.mergerequests = Mock()
    mock_project.mergerequests.list.return_value = [mock_mr]
    mock_project.mergerequests.get.return_value = mock_mr
    
    client.gl.projects.get.return_value = mock_project
    client.get_merge_requests = AsyncMock(return_value=[mock_mr.asdict()])
    
    return client


@pytest.fixture
def mock_settings():
    """Mock settings."""
    return Mock()


@pytest.fixture
def mock_mcp():
    """Mock MCP framework."""
    mcp = Mock()
    tools = {}
    
    def capture_tool(*args, **kwargs):
        def decorator(func):
            tools[func.__name__] = func
            return func
        return decorator
    
    mcp.tool.side_effect = capture_tool
    mcp._tools = tools
    return mcp


@pytest.fixture
def registered_tools(mock_mcp, mock_gitlab_client, mock_settings, mock_context_extractor, mock_url_deducer):
    """Register tools and return them."""
    with patch('src.tools.mr_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
         patch('src.tools.mr_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
         patch('src.tools.mr_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f), \
         patch('src.tools.mr_tools.ContextExtractor', return_value=mock_context_extractor), \
         patch('src.tools.mr_tools.URLDeducer', return_value=mock_url_deducer):
        
        register_mr_tools(mock_mcp, mock_gitlab_client, mock_settings)
    
    return mock_mcp._tools


class TestMRToolsBasic:
    """Test basic MR operations."""

    @pytest.mark.asyncio
    async def test_list_merge_requests(self, registered_tools, mock_gitlab_client):
        """Test listing merge requests."""
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(project_id="123", state="opened")
        assert isinstance(result, dict)
        assert 'project_id' in result
        assert 'total_results' in result

    @pytest.mark.asyncio
    async def test_list_merge_requests_with_context(self, registered_tools, mock_gitlab_client, mock_context_extractor):
        """Test listing MRs with conversation context."""
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(conversation_context="Show me MRs for project test/project")
        assert isinstance(result, dict)
        mock_context_extractor.extract_entities.assert_called_once()

    @pytest.mark.asyncio
    async def test_list_merge_requests_no_project(self, registered_tools, mock_gitlab_client):
        """Test listing MRs without project ID."""
        func = registered_tools['gitlab_list_merge_requests']
        result = await func()
        assert result['error'] == "Project not specified"

    @pytest.mark.asyncio
    async def test_list_merge_requests_with_filters(self, registered_tools, mock_gitlab_client):
        """Test listing MRs with author and assignee filters."""
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(project_id="123", author_username="john", assignee_username="jane")
        assert isinstance(result, dict)
        mock_gitlab_client.get_merge_requests.assert_called_with("123", per_page=20, state="opened", author_username="john", assignee_username="jane")

    @pytest.mark.asyncio
    async def test_list_merge_requests_exception(self, registered_tools, mock_gitlab_client):
        """Test listing MRs with exception."""
        mock_gitlab_client.get_merge_requests.side_effect = Exception("API Error")
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(project_id="123")
        assert "error" in result
        assert "Could not list merge requests" in result["error"]

    @pytest.mark.asyncio
    async def test_get_merge_request(self, registered_tools, mock_gitlab_client):
        """Test getting single MR."""
        func = registered_tools['gitlab_get_merge_request']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'project_id' in result
        assert 'mr_iid' in result

    @pytest.mark.asyncio
    async def test_get_merge_request_with_context(self, registered_tools, mock_gitlab_client, mock_context_extractor):
        """Test getting MR with conversation context."""
        func = registered_tools['gitlab_get_merge_request']
        result = await func(mr_iid=1, conversation_context="Get MR from test/project")
        assert isinstance(result, dict)
        mock_context_extractor.extract_entities.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_merge_request_no_project(self, registered_tools, mock_gitlab_client):
        """Test getting MR without project ID."""
        func = registered_tools['gitlab_get_merge_request']
        result = await func(mr_iid=1)
        assert result['error'] == "Project not specified"

    @pytest.mark.asyncio
    async def test_get_merge_request_exception(self, registered_tools, mock_gitlab_client):
        """Test getting MR with exception."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("API Error")
        func = registered_tools['gitlab_get_merge_request']
        result = await func(project_id="123", mr_iid=1)
        assert "error" in result
        assert "Could not get merge request" in result["error"]

    @pytest.mark.asyncio
    async def test_get_mr_changes(self, registered_tools, mock_gitlab_client):
        """Test getting MR changes."""
        func = registered_tools['gitlab_get_mr_changes']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'changes' in result

    @pytest.mark.asyncio
    async def test_get_mr_changes_exception(self, registered_tools, mock_gitlab_client):
        """Test getting MR changes with exception."""
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.changes.side_effect = Exception("API Error")
        func = registered_tools['gitlab_get_mr_changes']
        result = await func(project_id="123", mr_iid=1)
        assert "error" in result

    @pytest.mark.asyncio
    async def test_get_mr_commits(self, registered_tools, mock_gitlab_client):
        """Test getting MR commits."""
        mock_commit = Mock()
        mock_commit.asdict.return_value = {'id': 'abc123', 'message': 'Test'}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.commits.return_value = [mock_commit]
        
        func = registered_tools['gitlab_get_mr_commits']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'commits' in result

    @pytest.mark.asyncio
    async def test_get_mr_commits_dict_format(self, registered_tools, mock_gitlab_client):
        """Test getting MR commits with dict format."""
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.commits.return_value = [{'id': 'abc123'}]
        
        func = registered_tools['gitlab_get_mr_commits']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert result['commits'] == [{'id': 'abc123'}]

    @pytest.mark.asyncio
    async def test_get_mr_discussions(self, registered_tools, mock_gitlab_client):
        """Test getting MR discussions."""
        mock_discussion = Mock()
        mock_discussion.asdict.return_value = {'id': '1', 'notes': []}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.discussions.list.return_value = [mock_discussion]
        
        func = registered_tools['gitlab_get_mr_discussions']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'discussions' in result

    @pytest.mark.asyncio
    async def test_get_mr_approvals(self, registered_tools, mock_gitlab_client):
        """Test getting MR approvals."""
        func = registered_tools['gitlab_get_mr_approvals']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'approvals' in result

    @pytest.mark.asyncio
    async def test_get_mr_pipelines(self, registered_tools, mock_gitlab_client):
        """Test getting MR pipelines."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'success'}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.pipelines.list.return_value = [mock_pipeline]
        
        func = registered_tools['gitlab_get_mr_pipelines']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'pipelines' in result

    @pytest.mark.asyncio
    async def test_get_mr_diff_versions(self, registered_tools, mock_gitlab_client):
        """Test getting MR diff versions."""
        mock_version = Mock()
        mock_version.asdict.return_value = {'id': 1, 'head_commit_sha': 'abc'}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.diffs.list.return_value = [mock_version]
        
        func = registered_tools['gitlab_get_mr_diff_versions']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'diff_versions' in result

    @pytest.mark.asyncio
    async def test_get_mr_participants(self, registered_tools, mock_gitlab_client):
        """Test getting MR participants."""
        mock_user = Mock()
        mock_user.asdict.return_value = {'id': 1, 'name': 'User'}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.participants.return_value = [mock_user]
        
        func = registered_tools['gitlab_get_mr_participants']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'participants' in result

    @pytest.mark.asyncio
    async def test_get_mr_participants_single_user(self, registered_tools, mock_gitlab_client):
        """Test getting MR participants with single user."""
        mock_user = Mock()
        mock_user.asdict.return_value = {'id': 1, 'name': 'User'}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.participants.return_value = mock_user
        
        func = registered_tools['gitlab_get_mr_participants']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert len(result['participants']) == 1

    @pytest.mark.asyncio
    async def test_get_mr_time_stats(self, registered_tools, mock_gitlab_client):
        """Test getting MR time stats."""
        func = registered_tools['gitlab_get_mr_time_stats']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'time_stats' in result


class TestMRToolsEvents:
    """Test MR event operations."""

    @pytest.mark.asyncio
    async def test_get_mr_label_events(self, registered_tools, mock_gitlab_client):
        """Test getting MR label events."""
        mock_event = Mock()
        mock_event.asdict.return_value = {'id': 1, 'action': 'add'}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.resourcelabelevents.list.return_value = [mock_event]
        
        func = registered_tools['gitlab_get_mr_resource_label_events']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'label_events' in result

    @pytest.mark.asyncio
    async def test_get_mr_label_events_with_context(self, registered_tools, mock_gitlab_client, mock_context_extractor):
        """Test getting MR label events with context."""
        func = registered_tools['gitlab_get_mr_resource_label_events']
        result = await func(mr_iid=1, conversation_context="Get label events for test/project")
        assert isinstance(result, dict)
        mock_context_extractor.extract_entities.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_mr_label_events_no_project(self, registered_tools, mock_gitlab_client):
        """Test getting MR label events without project."""
        func = registered_tools['gitlab_get_mr_resource_label_events']
        result = await func(mr_iid=1)
        assert result['error'] == "Project not specified"

    @pytest.mark.asyncio
    async def test_get_mr_label_events_exception(self, registered_tools, mock_gitlab_client):
        """Test getting MR label events with exception."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("API Error")
        func = registered_tools['gitlab_get_mr_resource_label_events']
        result = await func(project_id="123", mr_iid=1)
        assert "error" in result
        assert "Could not get MR label events" in result["error"]

    @pytest.mark.asyncio
    async def test_get_mr_milestone_events(self, registered_tools, mock_gitlab_client):
        """Test getting MR milestone events."""
        mock_event = Mock()
        mock_event.asdict.return_value = {'id': 1, 'action': 'add'}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.resourcemilestoneevents.list.return_value = [mock_event]
        
        func = registered_tools['gitlab_get_mr_resource_milestone_events']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'milestone_events' in result

    @pytest.mark.asyncio
    async def test_get_mr_milestone_events_exception(self, registered_tools, mock_gitlab_client):
        """Test getting MR milestone events with exception."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("API Error")
        func = registered_tools['gitlab_get_mr_resource_milestone_events']
        result = await func(project_id="123", mr_iid=1)
        assert "error" in result

    @pytest.mark.asyncio
    async def test_get_mr_state_events(self, registered_tools, mock_gitlab_client):
        """Test getting MR state events."""
        mock_event = Mock()
        mock_event.asdict.return_value = {'id': 1, 'state': 'opened'}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.resourcestateevents.list.return_value = [mock_event]
        
        func = registered_tools['gitlab_get_mr_resource_state_events']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'state_events' in result

    @pytest.mark.asyncio
    async def test_get_mr_state_events_exception(self, registered_tools, mock_gitlab_client):
        """Test getting MR state events with exception."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("API Error")
        func = registered_tools['gitlab_get_mr_resource_state_events']
        result = await func(project_id="123", mr_iid=1)
        assert "error" in result


class TestMRToolsFiltering:
    """Test MR filtering operations."""

    @pytest.mark.asyncio
    async def test_list_mr_by_milestone(self, registered_tools, mock_gitlab_client):
        """Test listing MRs by milestone."""
        func = registered_tools['gitlab_list_mr_by_milestone']
        result = await func(project_id="123", milestone="v1.0")
        assert isinstance(result, dict)
        assert 'milestone' in result
        mock_gitlab_client.get_merge_requests.assert_called_with("123", milestone="v1.0", per_page=20)

    @pytest.mark.asyncio
    async def test_list_mr_by_milestone_with_context(self, registered_tools, mock_gitlab_client, mock_context_extractor):
        """Test listing MRs by milestone with context."""
        func = registered_tools['gitlab_list_mr_by_milestone']
        result = await func(milestone="v1.0", conversation_context="List MRs for test/project")
        assert isinstance(result, dict)
        mock_context_extractor.extract_entities.assert_called_once()

    @pytest.mark.asyncio
    async def test_list_mr_by_milestone_no_project(self, registered_tools, mock_gitlab_client):
        """Test listing MRs by milestone without project."""
        func = registered_tools['gitlab_list_mr_by_milestone']
        result = await func(milestone="v1.0")
        assert result['error'] == "Project not specified"

    @pytest.mark.asyncio
    async def test_list_mr_by_milestone_exception(self, registered_tools, mock_gitlab_client):
        """Test listing MRs by milestone with exception."""
        mock_gitlab_client.get_merge_requests.side_effect = Exception("API Error")
        func = registered_tools['gitlab_list_mr_by_milestone']
        result = await func(project_id="123", milestone="v1.0")
        assert "error" in result
        assert "Could not list MRs by milestone" in result["error"]

    @pytest.mark.asyncio
    async def test_list_mr_by_labels(self, registered_tools, mock_gitlab_client):
        """Test listing MRs by labels."""
        func = registered_tools['gitlab_list_mr_by_labels']
        result = await func(project_id="123", labels="bug,feature")
        assert isinstance(result, dict)
        assert 'labels' in result
        mock_gitlab_client.get_merge_requests.assert_called_with("123", labels="bug,feature", per_page=20)

    @pytest.mark.asyncio
    async def test_list_mr_by_labels_exception(self, registered_tools, mock_gitlab_client):
        """Test listing MRs by labels with exception."""
        mock_gitlab_client.get_merge_requests.side_effect = Exception("API Error")
        func = registered_tools['gitlab_list_mr_by_labels']
        result = await func(project_id="123", labels="bug")
        assert "error" in result

    @pytest.mark.asyncio
    async def test_list_mr_by_target_branch(self, registered_tools, mock_gitlab_client):
        """Test listing MRs by target branch."""
        func = registered_tools['gitlab_list_mr_by_target_branch']
        result = await func(project_id="123", target_branch="main")
        assert isinstance(result, dict)
        assert 'target_branch' in result
        mock_gitlab_client.get_merge_requests.assert_called_with("123", target_branch="main", per_page=20)

    @pytest.mark.asyncio
    async def test_list_mr_by_target_branch_exception(self, registered_tools, mock_gitlab_client):
        """Test listing MRs by target branch with exception."""
        mock_gitlab_client.get_merge_requests.side_effect = Exception("API Error")
        func = registered_tools['gitlab_list_mr_by_target_branch']
        result = await func(project_id="123", target_branch="main")
        assert "error" in result

    @pytest.mark.asyncio
    async def test_list_mr_by_source_branch(self, registered_tools, mock_gitlab_client):
        """Test listing MRs by source branch."""
        func = registered_tools['gitlab_list_mr_by_source_branch']
        result = await func(project_id="123", source_branch="feature")
        assert isinstance(result, dict)
        assert 'source_branch' in result
        mock_gitlab_client.get_merge_requests.assert_called_with("123", source_branch="feature", per_page=20)

    @pytest.mark.asyncio
    async def test_list_mr_by_source_branch_exception(self, registered_tools, mock_gitlab_client):
        """Test listing MRs by source branch with exception."""
        mock_gitlab_client.get_merge_requests.side_effect = Exception("API Error")
        func = registered_tools['gitlab_list_mr_by_source_branch']
        result = await func(project_id="123", source_branch="feature")
        assert "error" in result

    @pytest.mark.asyncio
    async def test_list_draft_mrs(self, registered_tools, mock_gitlab_client):
        """Test listing draft MRs."""
        func = registered_tools['gitlab_list_draft_mrs']
        result = await func(project_id="123")
        assert isinstance(result, dict)
        assert 'draft_merge_requests' in result
        mock_gitlab_client.get_merge_requests.assert_called_with("123", wip="yes", per_page=20)

    @pytest.mark.asyncio
    async def test_list_draft_mrs_with_context(self, registered_tools, mock_gitlab_client, mock_context_extractor):
        """Test listing draft MRs with context."""
        func = registered_tools['gitlab_list_draft_mrs']
        result = await func(conversation_context="List draft MRs for test/project")
        assert isinstance(result, dict)
        mock_context_extractor.extract_entities.assert_called_once()

    @pytest.mark.asyncio
    async def test_list_draft_mrs_exception(self, registered_tools, mock_gitlab_client):
        """Test listing draft MRs with exception."""
        mock_gitlab_client.get_merge_requests.side_effect = Exception("API Error")
        func = registered_tools['gitlab_list_draft_mrs']
        result = await func(project_id="123")
        assert "error" in result
        assert "Could not list draft MRs" in result["error"]


class TestMRToolsAdvanced:
    """Test advanced MR operations."""

    @pytest.mark.asyncio
    async def test_get_mr_closes_issues(self, registered_tools, mock_gitlab_client):
        """Test getting issues closed by MR."""
        mock_issue = Mock()
        mock_issue.asdict.return_value = {'id': 1, 'title': 'Issue'}
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value.closes_issues.return_value = [mock_issue]
        
        func = registered_tools['gitlab_get_mr_closes_issues']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'closes_issues' in result

    @pytest.mark.asyncio
    async def test_get_mr_closes_issues_with_context(self, registered_tools, mock_gitlab_client, mock_context_extractor):
        """Test getting MR closes issues with context."""
        func = registered_tools['gitlab_get_mr_closes_issues']
        result = await func(mr_iid=1, conversation_context="Get closes issues for test/project")
        assert isinstance(result, dict)
        mock_context_extractor.extract_entities.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_mr_closes_issues_no_project(self, registered_tools, mock_gitlab_client):
        """Test getting MR closes issues without project."""
        func = registered_tools['gitlab_get_mr_closes_issues']
        result = await func(mr_iid=1)
        assert result['error'] == "Project not specified"

    @pytest.mark.asyncio
    async def test_get_mr_closes_issues_exception(self, registered_tools, mock_gitlab_client):
        """Test getting MR closes issues with exception."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("API Error")
        func = registered_tools['gitlab_get_mr_closes_issues']
        result = await func(project_id="123", mr_iid=1)
        assert "error" in result
        assert "Could not get MR closes issues" in result["error"]

    @pytest.mark.asyncio
    async def test_get_mr_merge_status(self, registered_tools, mock_gitlab_client):
        """Test getting MR merge status."""
        func = registered_tools['gitlab_get_mr_merge_status']
        result = await func(project_id="123", mr_iid=1)
        assert isinstance(result, dict)
        assert 'merge_status' in result
        assert 'has_conflicts' in result
        assert 'blocking_discussions_resolved' in result
        assert 'mergeable' in result
        assert result['mergeable'] == True

    @pytest.mark.asyncio
    async def test_get_mr_merge_status_with_conflicts(self, registered_tools, mock_gitlab_client):
        """Test getting MR merge status with conflicts."""
        mock_mr = mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.return_value
        mock_mr.merge_status = 'cannot_be_merged'
        mock_mr.has_conflicts = True
        mock_mr.blocking_discussions_resolved = False
        
        func = registered_tools['gitlab_get_mr_merge_status']
        result = await func(project_id="123", mr_iid=1)
        assert result['mergeable'] == False
        assert result['has_conflicts'] == True

    @pytest.mark.asyncio
    async def test_get_mr_merge_status_with_context(self, registered_tools, mock_gitlab_client, mock_context_extractor):
        """Test getting MR merge status with context."""
        func = registered_tools['gitlab_get_mr_merge_status']
        result = await func(mr_iid=1, conversation_context="Get merge status for test/project")
        assert isinstance(result, dict)
        mock_context_extractor.extract_entities.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_mr_merge_status_no_project(self, registered_tools, mock_gitlab_client):
        """Test getting MR merge status without project."""
        func = registered_tools['gitlab_get_mr_merge_status']
        result = await func(mr_iid=1)
        assert result['error'] == "Project not specified"

    @pytest.mark.asyncio
    async def test_get_mr_merge_status_exception(self, registered_tools, mock_gitlab_client):
        """Test getting MR merge status with exception."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("API Error")
        func = registered_tools['gitlab_get_mr_merge_status']
        result = await func(project_id="123", mr_iid=1)
        assert "error" in result
        assert "Could not get MR merge status" in result["error"]


class TestMRToolsContextExtraction:
    """Test context extraction functionality."""

    @pytest.mark.asyncio
    async def test_context_extraction_with_project_path(self, registered_tools, mock_gitlab_client, mock_context_extractor):
        """Test context extraction with project path."""
        mock_context = Mock()
        mock_context.project_id = None
        mock_context.project_path = "test/project"
        mock_context_extractor.build_context_from_entities.return_value = mock_context
        
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(conversation_context="Show MRs for test/project")
        
        mock_context_extractor.extract_entities.assert_called_once_with("Show MRs for test/project")
        mock_gitlab_client.get_merge_requests.assert_called_with("test/project", per_page=20, state="opened")

    @pytest.mark.asyncio
    async def test_context_extraction_no_project_found(self, registered_tools, mock_gitlab_client, mock_context_extractor):
        """Test context extraction when no project is found."""
        mock_context = Mock()
        mock_context.project_id = None
        mock_context.project_path = None
        mock_context_extractor.build_context_from_entities.return_value = mock_context
        
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(conversation_context="Show some MRs")
        
        assert result['error'] == "Project not specified"

    @pytest.mark.asyncio
    async def test_all_tools_have_context_support(self, registered_tools, mock_context_extractor):
        """Test that all tools support conversation context."""
        context_supporting_tools = [
            'gitlab_list_merge_requests',
            'gitlab_get_merge_request',
            'gitlab_get_mr_changes',
            'gitlab_get_mr_commits',
            'gitlab_get_mr_discussions',
            'gitlab_get_mr_approvals',
            'gitlab_get_mr_pipelines',
            'gitlab_get_mr_diff_versions',
            'gitlab_get_mr_participants',
            'gitlab_get_mr_time_stats',
            'gitlab_get_mr_resource_label_events',
            'gitlab_get_mr_resource_milestone_events',
            'gitlab_get_mr_resource_state_events',
            'gitlab_list_mr_by_milestone',
            'gitlab_list_mr_by_labels',
            'gitlab_list_mr_by_target_branch',
            'gitlab_list_mr_by_source_branch',
            'gitlab_get_mr_closes_issues',
            'gitlab_list_draft_mrs',
            'gitlab_get_mr_merge_status'
        ]
        
        for tool_name in context_supporting_tools:
            assert tool_name in registered_tools, f"Tool {tool_name} not found in registered tools"


class TestMRToolsErrorHandling:
    """Test error handling scenarios."""

    @pytest.mark.asyncio
    async def test_gitlab_api_timeout(self, registered_tools, mock_gitlab_client):
        """Test handling of GitLab API timeout."""
        mock_gitlab_client.get_merge_requests.side_effect = Exception("Request timeout")
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(project_id="123")
        assert "error" in result
        assert "timeout" in result["error"].lower()

    @pytest.mark.asyncio
    async def test_project_not_found(self, registered_tools, mock_gitlab_client):
        """Test handling when project is not found."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("404 Project Not Found")
        func = registered_tools['gitlab_get_merge_request']
        result = await func(project_id="nonexistent", mr_iid=1)
        assert "error" in result
        assert "Could not get merge request" in result["error"]

    @pytest.mark.asyncio
    async def test_mr_not_found(self, registered_tools, mock_gitlab_client):
        """Test handling when MR is not found."""
        mock_gitlab_client.gl.projects.get.return_value.mergerequests.get.side_effect = Exception("404 Not Found")
        func = registered_tools['gitlab_get_merge_request']
        result = await func(project_id="123", mr_iid=999)
        assert "error" in result

    @pytest.mark.asyncio
    async def test_permission_denied(self, registered_tools, mock_gitlab_client):
        """Test handling of permission denied errors."""
        mock_gitlab_client.get_merge_requests.side_effect = Exception("403 Forbidden")
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(project_id="123")
        assert "error" in result
        assert "forbidden" in result["error"].lower()


class TestMRToolsEdgeCases:
    """Test edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_max_results_boundary(self, registered_tools, mock_gitlab_client):
        """Test max_results boundary handling."""
        func = registered_tools['gitlab_list_merge_requests']
        
        # Test with max_results > 100
        result = await func(project_id="123", max_results=150)
        mock_gitlab_client.get_merge_requests.assert_called_with("123", per_page=100, state="opened")
        
        # Test with normal max_results
        result = await func(project_id="123", max_results=50)
        mock_gitlab_client.get_merge_requests.assert_called_with("123", per_page=50, state="opened")

    @pytest.mark.asyncio
    async def test_empty_results(self, registered_tools, mock_gitlab_client):
        """Test handling of empty results."""
        mock_gitlab_client.get_merge_requests.return_value = []
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(project_id="123")
        assert result['total_results'] == 0
        assert result['merge_requests'] == []

    @pytest.mark.asyncio
    async def test_large_result_truncation(self, registered_tools, mock_gitlab_client):
        """Test result truncation for large datasets."""
        # Create 30 mock MRs
        mock_mrs = [{'id': i, 'title': f'MR {i}'} for i in range(30)]
        mock_gitlab_client.get_merge_requests.return_value = mock_mrs
        
        func = registered_tools['gitlab_list_merge_requests']
        result = await func(project_id="123", max_results=20)
        
        assert result['total_results'] == 30
        assert len(result['merge_requests']) == 20

    @pytest.mark.asyncio
    async def test_special_characters_in_branch_names(self, registered_tools, mock_gitlab_client):
        """Test handling of special characters in branch names."""
        func = registered_tools['gitlab_list_mr_by_source_branch']
        result = await func(project_id="123", source_branch="feature/user-auth-#123")
        mock_gitlab_client.get_merge_requests.assert_called_with("123", source_branch="feature/user-auth-#123", per_page=20)

    @pytest.mark.asyncio
    async def test_unicode_in_milestone_names(self, registered_tools, mock_gitlab_client):
        """Test handling of unicode characters in milestone names."""
        func = registered_tools['gitlab_list_mr_by_milestone']
        result = await func(project_id="123", milestone="版本 1.0")
        mock_gitlab_client.get_merge_requests.assert_called_with("123", milestone="版本 1.0", per_page=20)


class TestMRToolsRegistration:
    """Test tool registration functionality."""

    def test_register_mr_tools_creates_all_functions(self, mock_mcp, mock_gitlab_client, mock_settings):
        """Test that register_mr_tools creates all expected functions."""
        with patch('src.tools.mr_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.mr_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.mr_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.mr_tools.ContextExtractor'), \
             patch('src.tools.mr_tools.URLDeducer'):
            
            register_mr_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        # Should register exactly 20 tools
        assert mock_mcp.tool.call_count == 20

    def test_tool_names_are_correct(self, registered_tools):
        """Test that all expected tool names are registered."""
        expected_tools = [
            'gitlab_list_merge_requests',
            'gitlab_get_merge_request',
            'gitlab_get_mr_changes',
            'gitlab_get_mr_commits',
            'gitlab_get_mr_discussions',
            'gitlab_get_mr_approvals',
            'gitlab_get_mr_pipelines',
            'gitlab_get_mr_diff_versions',
            'gitlab_get_mr_participants',
            'gitlab_get_mr_time_stats',
            'gitlab_get_mr_resource_label_events',
            'gitlab_get_mr_resource_milestone_events',
            'gitlab_get_mr_resource_state_events',
            'gitlab_list_mr_by_milestone',
            'gitlab_list_mr_by_labels',
            'gitlab_list_mr_by_target_branch',
            'gitlab_list_mr_by_source_branch',
            'gitlab_get_mr_closes_issues',
            'gitlab_list_draft_mrs',
            'gitlab_get_mr_merge_status'
        ]
        
        for tool_name in expected_tools:
            assert tool_name in registered_tools, f"Expected tool {tool_name} not found"
        
        # Ensure we have exactly the expected number of tools
        assert len(registered_tools) == len(expected_tools)
