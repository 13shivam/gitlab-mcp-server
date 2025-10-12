"""Pipeline tools configuration."""
from ..fixtures import FIXTURES

TOOLS = [
    {"name": "gitlab_analyze_pipeline_health", "arguments": {"project_id": FIXTURES.project_id, "days": 7, "max_pipelines": 50, "include_jobs": False}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_troubleshoot_failed_pipeline", "arguments": {"pipeline_ref": None, "project_id": FIXTURES.project_id, "pipeline_id": FIXTURES.pipeline_id, "include_logs": False}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_ci_performance_insights", "arguments": {"project_id": FIXTURES.project_id, "days": 14, "analyze_jobs": True, "max_pipelines": 100}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_list_pipelines", "arguments": {"project_id": FIXTURES.project_id, "status": None, "ref": "develop", "max_results": 20}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_pipeline", "arguments": {"pipeline_id": FIXTURES.pipeline_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_pipeline_jobs", "arguments": {"pipeline_id": FIXTURES.pipeline_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_job_log", "arguments": {"job_id": FIXTURES.job_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_pipeline_variables", "arguments": {"pipeline_id": FIXTURES.pipeline_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_pipeline_test_report", "arguments": {"pipeline_id": FIXTURES.pipeline_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_list_jobs", "arguments": {"project_id": FIXTURES.project_id, "scope": None, "max_results": 20}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_job", "arguments": {"job_id": FIXTURES.job_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_job_artifacts", "arguments": {"job_id": FIXTURES.job_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_list_pipeline_schedules", "arguments": {"project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_pipeline_schedule", "arguments": {"schedule_id": FIXTURES.schedule_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_list_pipeline_triggers", "arguments": {"project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_pipeline_trigger", "arguments": {"trigger_id": FIXTURES.trigger_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_list_runners", "arguments": {"project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_runner", "arguments": {"runner_id": FIXTURES.runner_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_list_failed_jobs", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_list_successful_jobs", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_list_running_jobs", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_pipeline_coverage", "arguments": {"pipeline_id": FIXTURES.pipeline_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_list_pipeline_bridges", "arguments": {"pipeline_id": FIXTURES.pipeline_id, "project_id": FIXTURES.project_id}, "category": "pipelines", "enabled": True},
    {"name": "gitlab_get_pipeline_smart", "arguments": {"project_id": FIXTURES.project_id, "pipeline_id": FIXTURES.pipeline_id}, "category": "pipelines", "enabled": True},
]