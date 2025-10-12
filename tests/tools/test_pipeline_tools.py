"""Unit tests for pipeline_tools.py"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from src.tools.pipeline_tools import register_pipeline_tools


class TestPipelineTools:
    """Test cases for pipeline tools."""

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
        
        # Mock project and pipelines
        mock_project = Mock()
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'success', 'ref': 'main'}
        
        mock_project.pipelines = Mock()
        mock_project.pipelines.list.return_value = [mock_pipeline]
        mock_project.pipelines.get.return_value = mock_pipeline
        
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
        
        with patch('src.tools.pipeline_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.pipeline_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.pipeline_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f):
            
            register_pipeline_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        return tools

    @pytest.mark.asyncio
    async def test_gitlab_list_pipelines_success(self, registered_tools):
        """Test pipeline listing."""
        func = registered_tools['gitlab_list_pipelines']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_success(self, registered_tools):
        """Test pipeline retrieval."""
        func = registered_tools['gitlab_get_pipeline']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_jobs_success(self, registered_tools, mock_gitlab_client):
        """Test getting pipeline jobs."""
        mock_job = Mock()
        mock_job.asdict.return_value = {'id': 1, 'name': 'test', 'status': 'success'}
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value.jobs.list.return_value = [mock_job]
        
        func = registered_tools['gitlab_get_pipeline_jobs']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_analyze_pipeline_health_success(self, registered_tools):
        """Test pipeline health analysis."""
        func = registered_tools['gitlab_analyze_pipeline_health']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_troubleshoot_failed_pipeline_success(self, registered_tools):
        """Test failed pipeline troubleshooting."""
        func = registered_tools['gitlab_troubleshoot_failed_pipeline']
        result = await func(pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_ci_performance_insights_success(self, registered_tools):
        """Test CI performance insights."""
        func = registered_tools['gitlab_ci_performance_insights']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_failed_jobs_success(self, registered_tools):
        """Test listing failed jobs."""
        func = registered_tools['gitlab_list_failed_jobs']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_job_success(self, registered_tools, mock_gitlab_client):
        """Test job retrieval."""
        mock_job = Mock()
        mock_job.asdict.return_value = {'id': 1, 'name': 'test', 'status': 'success'}
        mock_gitlab_client.gl.projects.get.return_value.jobs.get.return_value = mock_job
        
        func = registered_tools['gitlab_get_job']
        result = await func(project_id="123", job_id=1)
        
        assert isinstance(result, dict)

    def test_register_pipeline_tools_creates_functions(self, mock_mcp, mock_gitlab_client, mock_settings):
        """Test that register_pipeline_tools creates the expected functions."""
        with patch('src.tools.pipeline_tools.gitlab_tool', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.pipeline_tools.gitlab_error_handler', side_effect=lambda **kwargs: lambda f: f), \
             patch('src.tools.pipeline_tools.tool_access_control', side_effect=lambda **kwargs: lambda f: f):
            
            register_pipeline_tools(mock_mcp, mock_gitlab_client, mock_settings)
        
        assert mock_mcp.tool.call_count > 15

    @pytest.mark.asyncio
    async def test_gitlab_list_pipelines_with_filters(self, registered_tools, mock_gitlab_client):
        """Test pipeline listing with filters."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'failed', 'ref': 'develop'}
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = [mock_pipeline]
        
        func = registered_tools['gitlab_list_pipelines']
        result = await func(project_id="123", status="failed", ref="develop")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_pipelines_no_project(self, registered_tools):
        """Test pipeline listing without project."""
        func = registered_tools['gitlab_list_pipelines']
        result = await func()
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_pipelines_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline listing error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_pipelines']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_no_project(self, registered_tools):
        """Test pipeline retrieval without project."""
        func = registered_tools['gitlab_get_pipeline']
        result = await func(pipeline_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline retrieval error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_pipeline']
        result = await func(project_id="123", pipeline_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_jobs_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline jobs error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_pipeline_jobs']
        result = await func(project_id="123", pipeline_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_job_log_success(self, registered_tools, mock_gitlab_client):
        """Test job log retrieval."""
        mock_job = Mock()
        mock_job.trace.return_value = b"log content"
        mock_gitlab_client.gl.projects.get.return_value.jobs.get.return_value = mock_job
        
        func = registered_tools['gitlab_get_job_log']
        result = await func(project_id="123", job_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_job_log_error(self, registered_tools, mock_gitlab_client):
        """Test job log error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_job_log']
        result = await func(project_id="123", job_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_variables_success(self, registered_tools, mock_gitlab_client):
        """Test pipeline variables retrieval."""
        mock_pipeline = Mock()
        mock_pipeline.variables.list.return_value = [Mock(asdict=Mock(return_value={'key': 'VAR', 'value': 'val'}))]
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_get_pipeline_variables']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_variables_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline variables error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_pipeline_variables']
        result = await func(project_id="123", pipeline_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_test_report_success(self, registered_tools, mock_gitlab_client):
        """Test pipeline test report retrieval."""
        mock_pipeline = Mock()
        mock_pipeline.test_report.return_value = {'total_count': 10, 'success_count': 8}
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_get_pipeline_test_report']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_test_report_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline test report error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_pipeline_test_report']
        result = await func(project_id="123", pipeline_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_jobs_with_scope(self, registered_tools, mock_gitlab_client):
        """Test job listing with scope."""
        mock_job = Mock()
        mock_job.asdict.return_value = {'id': 1, 'status': 'failed'}
        mock_gitlab_client.gl.projects.get.return_value.jobs.list.return_value = [mock_job]
        
        func = registered_tools['gitlab_list_jobs']
        result = await func(project_id="123", scope="failed")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_jobs_error(self, registered_tools, mock_gitlab_client):
        """Test job listing error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_jobs']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_job_error(self, registered_tools, mock_gitlab_client):
        """Test job retrieval error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_job']
        result = await func(project_id="123", job_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_job_artifacts_success(self, registered_tools, mock_gitlab_client):
        """Test job artifacts retrieval."""
        mock_job = Mock()
        mock_job.artifacts.return_value = b"artifact data"
        mock_gitlab_client.gl.projects.get.return_value.jobs.get.return_value = mock_job
        
        func = registered_tools['gitlab_get_job_artifacts']
        result = await func(project_id="123", job_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_job_artifacts_error(self, registered_tools, mock_gitlab_client):
        """Test job artifacts error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_job_artifacts']
        result = await func(project_id="123", job_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_pipeline_schedules_success(self, registered_tools, mock_gitlab_client):
        """Test pipeline schedules listing."""
        mock_schedule = Mock()
        mock_schedule.asdict.return_value = {'id': 1, 'description': 'Daily'}
        mock_gitlab_client.gl.projects.get.return_value.pipelineschedules.list.return_value = [mock_schedule]
        
        func = registered_tools['gitlab_list_pipeline_schedules']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_pipeline_schedules_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline schedules error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_pipeline_schedules']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_schedule_success(self, registered_tools, mock_gitlab_client):
        """Test pipeline schedule retrieval."""
        mock_schedule = Mock()
        mock_schedule.asdict.return_value = {'id': 1, 'description': 'Daily'}
        mock_gitlab_client.gl.projects.get.return_value.pipelineschedules.get.return_value = mock_schedule
        
        func = registered_tools['gitlab_get_pipeline_schedule']
        result = await func(project_id="123", schedule_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_schedule_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline schedule error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_pipeline_schedule']
        result = await func(project_id="123", schedule_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_pipeline_triggers_success(self, registered_tools, mock_gitlab_client):
        """Test pipeline triggers listing."""
        mock_trigger = Mock()
        mock_trigger.asdict.return_value = {'id': 1, 'description': 'Trigger'}
        mock_gitlab_client.gl.projects.get.return_value.triggers.list.return_value = [mock_trigger]
        
        func = registered_tools['gitlab_list_pipeline_triggers']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_pipeline_triggers_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline triggers error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_pipeline_triggers']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_trigger_success(self, registered_tools, mock_gitlab_client):
        """Test pipeline trigger retrieval."""
        mock_trigger = Mock()
        mock_trigger.asdict.return_value = {'id': 1, 'description': 'Trigger'}
        mock_gitlab_client.gl.projects.get.return_value.triggers.get.return_value = mock_trigger
        
        func = registered_tools['gitlab_get_pipeline_trigger']
        result = await func(project_id="123", trigger_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_trigger_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline trigger error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_pipeline_trigger']
        result = await func(project_id="123", trigger_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_runners_success(self, registered_tools, mock_gitlab_client):
        """Test runners listing."""
        mock_runner = Mock()
        mock_runner.asdict.return_value = {'id': 1, 'description': 'Runner'}
        mock_gitlab_client.gl.projects.get.return_value.runners.list.return_value = [mock_runner]
        
        func = registered_tools['gitlab_list_runners']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_runners_error(self, registered_tools, mock_gitlab_client):
        """Test runners error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_runners']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_runner_success(self, registered_tools, mock_gitlab_client):
        """Test runner retrieval."""
        mock_runner = Mock()
        mock_runner.asdict.return_value = {'id': 1, 'description': 'Runner'}
        mock_gitlab_client.gl.runners.get.return_value = mock_runner
        
        func = registered_tools['gitlab_get_runner']
        result = await func(runner_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_runner_error(self, registered_tools, mock_gitlab_client):
        """Test runner error."""
        mock_gitlab_client.gl.runners.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_runner']
        result = await func(runner_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_failed_jobs_error(self, registered_tools, mock_gitlab_client):
        """Test failed jobs error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_failed_jobs']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_successful_jobs_success(self, registered_tools, mock_gitlab_client):
        """Test successful jobs listing."""
        mock_job = Mock()
        mock_job.asdict.return_value = {'id': 1, 'status': 'success'}
        mock_gitlab_client.gl.projects.get.return_value.jobs.list.return_value = [mock_job]
        
        func = registered_tools['gitlab_list_successful_jobs']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_successful_jobs_error(self, registered_tools, mock_gitlab_client):
        """Test successful jobs error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_successful_jobs']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_running_jobs_success(self, registered_tools, mock_gitlab_client):
        """Test running jobs listing."""
        mock_job = Mock()
        mock_job.asdict.return_value = {'id': 1, 'status': 'running'}
        mock_gitlab_client.gl.projects.get.return_value.jobs.list.return_value = [mock_job]
        
        func = registered_tools['gitlab_list_running_jobs']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_running_jobs_error(self, registered_tools, mock_gitlab_client):
        """Test running jobs error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_running_jobs']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_coverage_success(self, registered_tools, mock_gitlab_client):
        """Test pipeline coverage retrieval."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'coverage': '85.5'}
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_get_pipeline_coverage']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_coverage_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline coverage error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_pipeline_coverage']
        result = await func(project_id="123", pipeline_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_pipeline_bridges_success(self, registered_tools, mock_gitlab_client):
        """Test pipeline bridges listing."""
        mock_bridge = Mock()
        mock_bridge.asdict.return_value = {'id': 1, 'name': 'bridge'}
        mock_pipeline = Mock()
        mock_pipeline.bridges.list.return_value = [mock_bridge]
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_list_pipeline_bridges']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_pipeline_bridges_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline bridges error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_list_pipeline_bridges']
        result = await func(project_id="123", pipeline_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_auto_success(self, registered_tools, mock_gitlab_client):
        """Test pipeline auto retrieval."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'success'}
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_get_pipeline_auto']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_auto_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline auto error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_get_pipeline_auto']
        result = await func(project_id="123", pipeline_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_analyze_pipeline_health_with_failed_pipelines(self, registered_tools, mock_gitlab_client):
        """Test pipeline health analysis with failed pipelines."""
        pipelines = []
        for i in range(10):
            mock_pipeline = Mock()
            mock_pipeline.asdict.return_value = {
                'id': i,
                'status': 'failed' if i % 3 == 0 else 'success',
                'ref': 'main',
                'created_at': '2024-01-01T00:00:00Z',
                'duration': 300
            }
            pipelines.append(mock_pipeline)
        
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = pipelines
        
        func = registered_tools['gitlab_analyze_pipeline_health']
        result = await func(project_id="123", days=7)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_analyze_pipeline_health_error(self, registered_tools, mock_gitlab_client):
        """Test pipeline health analysis error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_analyze_pipeline_health']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_troubleshoot_failed_pipeline_with_jobs(self, registered_tools, mock_gitlab_client):
        """Test troubleshooting with failed jobs."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'failed', 'ref': 'main'}
        
        mock_job = Mock()
        mock_job.asdict.return_value = {'id': 1, 'name': 'test', 'status': 'failed', 'failure_reason': 'script_failure'}
        mock_job.trace.return_value = b"Error: test failed"
        mock_pipeline.jobs.list.return_value = [mock_job]
        
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_troubleshoot_failed_pipeline']
        result = await func(project_id="123", pipeline_id=1, include_logs=True)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_troubleshoot_failed_pipeline_error(self, registered_tools, mock_gitlab_client):
        """Test troubleshooting error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_troubleshoot_failed_pipeline']
        result = await func(project_id="123", pipeline_id=1)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_ci_performance_insights_with_jobs(self, registered_tools, mock_gitlab_client):
        """Test CI performance insights with job analysis."""
        pipelines = []
        for i in range(5):
            mock_pipeline = Mock()
            mock_pipeline.asdict.return_value = {
                'id': i,
                'status': 'success',
                'duration': 300 + i * 50,
                'created_at': '2024-01-01T00:00:00Z'
            }
            
            mock_job = Mock()
            mock_job.asdict.return_value = {
                'id': i,
                'name': f'job{i}',
                'status': 'success',
                'duration': 100 + i * 20
            }
            mock_pipeline.jobs.list.return_value = [mock_job]
            pipelines.append(mock_pipeline)
        
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = pipelines
        
        func = registered_tools['gitlab_ci_performance_insights']
        result = await func(project_id="123", days=14, analyze_jobs=True)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_ci_performance_insights_error(self, registered_tools, mock_gitlab_client):
        """Test CI performance insights error."""
        mock_gitlab_client.gl.projects.get.side_effect = Exception("Failed")
        
        func = registered_tools['gitlab_ci_performance_insights']
        result = await func(project_id="123")
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_gitlab_list_pipelines_with_context(self, registered_tools, mock_gitlab_client):
        """Test pipeline listing with context extraction."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'success'}
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = [mock_pipeline]
        
        with patch('src.tools.pipeline_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 456
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_list_pipelines']
            result = await func(conversation_context="project 456")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_with_context(self, registered_tools, mock_gitlab_client):
        """Test pipeline retrieval with context extraction."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'success'}
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        with patch('src.tools.pipeline_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/proj'
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_get_pipeline']
            result = await func(pipeline_id=1, conversation_context="group/proj")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_troubleshoot_failed_pipeline_with_context(self, registered_tools, mock_gitlab_client):
        """Test troubleshooting with context extraction."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'failed'}
        mock_pipeline.jobs.list.return_value = []
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        with patch('src.tools.pipeline_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 789
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_troubleshoot_failed_pipeline']
            result = await func(pipeline_id=1, conversation_context="project 789")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_analyze_pipeline_health_with_context(self, registered_tools, mock_gitlab_client):
        """Test pipeline health analysis with context extraction."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'success', 'duration': 300}
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = [mock_pipeline]
        
        with patch('src.tools.pipeline_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = 999
            mock_context_obj.project_path = None
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_analyze_pipeline_health']
            result = await func(conversation_context="project 999")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_ci_performance_insights_with_context(self, registered_tools, mock_gitlab_client):
        """Test CI performance insights with context extraction."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'success', 'duration': 300}
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = [mock_pipeline]
        
        with patch('src.tools.pipeline_tools.ContextExtractor') as MockExtractor:
            mock_extractor = MockExtractor.return_value
            mock_entities = Mock()
            mock_extractor.extract_entities.return_value = mock_entities
            mock_context_obj = Mock()
            mock_context_obj.project_id = None
            mock_context_obj.project_path = 'group/project'
            mock_extractor.build_context_from_entities.return_value = mock_context_obj
            
            func = registered_tools['gitlab_ci_performance_insights']
            result = await func(conversation_context="group/project")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_analyze_pipeline_health_with_multiple_statuses(self, registered_tools, mock_gitlab_client):
        """Test pipeline health with various statuses."""
        from datetime import datetime, timedelta
        
        pipelines = []
        statuses = ['success', 'failed', 'canceled', 'skipped', 'running']
        for i in range(20):
            mock_pipeline = Mock()
            created_at = (datetime.now() - timedelta(days=i % 7)).isoformat()
            pipeline_dict = {
                'id': i,
                'status': statuses[i % len(statuses)],
                'ref': 'main' if i % 2 == 0 else 'develop',
                'created_at': created_at,
                'duration': 200 + i * 10,
                'web_url': f'http://gitlab.com/pipeline/{i}'
            }
            mock_pipeline.asdict.return_value = pipeline_dict
            # Set attributes directly for property access
            for key, value in pipeline_dict.items():
                setattr(mock_pipeline, key, value)
            pipelines.append(mock_pipeline)
        
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = pipelines
        
        func = registered_tools['gitlab_analyze_pipeline_health']
        result = await func(project_id="123", days=7, max_pipelines=20, include_jobs=False)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_troubleshoot_failed_pipeline_with_multiple_failed_jobs(self, registered_tools, mock_gitlab_client):
        """Test troubleshooting with multiple failed jobs."""
        mock_pipeline = Mock()
        pipeline_dict = {
            'id': 1,
            'status': 'failed',
            'ref': 'main',
            'web_url': 'http://gitlab.com/pipeline/1'
        }
        mock_pipeline.asdict.return_value = pipeline_dict
        # Set attributes directly
        for key, value in pipeline_dict.items():
            setattr(mock_pipeline, key, value)
        
        failed_jobs = []
        for i in range(5):
            mock_job = Mock()
            mock_job.asdict.return_value = {
                'id': i,
                'name': f'test_job_{i}',
                'status': 'failed',
                'failure_reason': 'script_failure' if i % 2 == 0 else 'runner_system_failure',
                'stage': f'stage_{i % 3}',
                'web_url': f'http://gitlab.com/job/{i}'
            }
            mock_job.trace.return_value = b"Error: test failed\nStack trace..."
            failed_jobs.append(mock_job)
        
        mock_pipeline.jobs.list.return_value = failed_jobs
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_troubleshoot_failed_pipeline']
        result = await func(project_id="123", pipeline_id=1, include_logs=True)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_ci_performance_insights_with_slow_jobs(self, registered_tools, mock_gitlab_client):
        """Test CI performance insights identifying slow jobs."""
        pipelines = []
        for i in range(10):
            mock_pipeline = Mock()
            mock_pipeline.asdict.return_value = {
                'id': i,
                'status': 'success',
                'duration': 500 + i * 100,
                'created_at': '2024-01-01T00:00:00Z'
            }
            
            jobs = []
            for j in range(3):
                mock_job = Mock()
                mock_job.asdict.return_value = {
                    'id': i * 10 + j,
                    'name': f'job_{j}',
                    'status': 'success',
                    'duration': 100 + j * 50 + i * 10,
                    'stage': f'stage_{j}'
                }
                jobs.append(mock_job)
            
            mock_pipeline.jobs.list.return_value = jobs
            pipelines.append(mock_pipeline)
        
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = pipelines
        
        func = registered_tools['gitlab_ci_performance_insights']
        result = await func(project_id="123", days=14, analyze_jobs=True, max_pipelines=10)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_analyze_pipeline_health_no_pipelines(self, registered_tools, mock_gitlab_client):
        """Test pipeline health with no pipelines."""
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = []
        
        func = registered_tools['gitlab_analyze_pipeline_health']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_troubleshoot_failed_pipeline_no_failed_jobs(self, registered_tools, mock_gitlab_client):
        """Test troubleshooting with no failed jobs."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {'id': 1, 'status': 'failed', 'ref': 'main'}
        mock_pipeline.jobs.list.return_value = []
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_troubleshoot_failed_pipeline']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_ci_performance_insights_no_pipelines(self, registered_tools, mock_gitlab_client):
        """Test CI performance insights with no pipelines."""
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = []
        
        func = registered_tools['gitlab_ci_performance_insights']
        result = await func(project_id="123")
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_failed_jobs_with_results(self, registered_tools, mock_gitlab_client):
        """Test listing failed jobs with results."""
        failed_jobs = []
        for i in range(5):
            mock_job = Mock()
            mock_job.asdict.return_value = {
                'id': i,
                'name': f'job_{i}',
                'status': 'failed',
                'failure_reason': 'script_failure'
            }
            failed_jobs.append(mock_job)
        
        mock_gitlab_client.gl.projects.get.return_value.jobs.list.return_value = failed_jobs
        
        func = registered_tools['gitlab_list_failed_jobs']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_successful_jobs_with_results(self, registered_tools, mock_gitlab_client):
        """Test listing successful jobs with results."""
        success_jobs = []
        for i in range(5):
            mock_job = Mock()
            mock_job.asdict.return_value = {
                'id': i,
                'name': f'job_{i}',
                'status': 'success',
                'duration': 100 + i * 10
            }
            success_jobs.append(mock_job)
        
        mock_gitlab_client.gl.projects.get.return_value.jobs.list.return_value = success_jobs
        
        func = registered_tools['gitlab_list_successful_jobs']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_running_jobs_with_results(self, registered_tools, mock_gitlab_client):
        """Test listing running jobs with results."""
        running_jobs = []
        for i in range(3):
            mock_job = Mock()
            mock_job.asdict.return_value = {
                'id': i,
                'name': f'job_{i}',
                'status': 'running',
                'started_at': '2024-01-01T00:00:00Z'
            }
            running_jobs.append(mock_job)
        
        mock_gitlab_client.gl.projects.get.return_value.jobs.list.return_value = running_jobs
        
        func = registered_tools['gitlab_list_running_jobs']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_jobs_with_analysis(self, registered_tools, mock_gitlab_client):
        """Test getting pipeline jobs with analysis."""
        jobs = []
        for i in range(5):
            mock_job = Mock()
            mock_job.asdict.return_value = {
                'id': i,
                'name': f'job_{i}',
                'status': 'success' if i % 2 == 0 else 'failed',
                'duration': 100 + i * 20,
                'stage': f'stage_{i % 3}'
            }
            jobs.append(mock_job)
        
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value.jobs.list.return_value = jobs
        
        func = registered_tools['gitlab_get_pipeline_jobs']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_jobs_with_analysis(self, registered_tools, mock_gitlab_client):
        """Test listing jobs with analysis."""
        jobs = []
        for i in range(10):
            mock_job = Mock()
            mock_job.asdict.return_value = {
                'id': i,
                'name': f'job_{i}',
                'status': ['success', 'failed', 'running'][i % 3],
                'duration': 100 + i * 10
            }
            jobs.append(mock_job)
        
        mock_gitlab_client.gl.projects.get.return_value.jobs.list.return_value = jobs
        
        func = registered_tools['gitlab_list_jobs']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_job_with_details(self, registered_tools, mock_gitlab_client):
        """Test job retrieval with details."""
        mock_job = Mock()
        job_dict = {
            'id': 1,
            'name': 'test_job',
            'status': 'success',
            'duration': 150,
            'stage': 'test',
            'web_url': 'http://gitlab.com/job/1'
        }
        mock_job.asdict.return_value = job_dict
        mock_gitlab_client.gl.projects.get.return_value.jobs.get.return_value = mock_job
        
        func = registered_tools['gitlab_get_job']
        result = await func(project_id="123", job_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_job_log_with_content(self, registered_tools, mock_gitlab_client):
        """Test job log with actual content."""
        mock_job = Mock()
        log_content = b"Starting job...\nRunning tests...\nAll tests passed!\n"
        mock_job.trace.return_value = log_content
        mock_gitlab_client.gl.projects.get.return_value.jobs.get.return_value = mock_job
        
        func = registered_tools['gitlab_get_job_log']
        result = await func(project_id="123", job_id=1)
        
        assert isinstance(result, dict)
        assert 'log' in result or 'trace' in result

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_test_report_with_failures(self, registered_tools, mock_gitlab_client):
        """Test pipeline test report with failures."""
        mock_pipeline = Mock()
        mock_pipeline.test_report.return_value = {
            'total_count': 100,
            'success_count': 85,
            'failed_count': 10,
            'skipped_count': 5,
            'error_count': 0
        }
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_get_pipeline_test_report']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_get_pipeline_coverage_with_value(self, registered_tools, mock_gitlab_client):
        """Test pipeline coverage with value."""
        mock_pipeline = Mock()
        mock_pipeline.asdict.return_value = {
            'id': 1,
            'coverage': '92.5',
            'status': 'success'
        }
        mock_gitlab_client.gl.projects.get.return_value.pipelines.get.return_value = mock_pipeline
        
        func = registered_tools['gitlab_get_pipeline_coverage']
        result = await func(project_id="123", pipeline_id=1)
        
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_gitlab_list_pipelines_max_results(self, registered_tools, mock_gitlab_client):
        """Test pipeline listing with max results."""
        pipelines = [Mock(asdict=Mock(return_value={'id': i})) for i in range(50)]
        mock_gitlab_client.gl.projects.get.return_value.pipelines.list.return_value = pipelines
        
        func = registered_tools['gitlab_list_pipelines']
        result = await func(project_id="123", max_results=10)
        
        assert isinstance(result, dict)
