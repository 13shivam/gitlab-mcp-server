"""Merge request tools configuration."""
from ..fixtures import FIXTURES

TOOLS = [
    {"name": "gitlab_list_merge_requests", "arguments": {"project_id": FIXTURES.project_id, "state": "opened", "author_username": FIXTURES.author_username, "assignee_username": FIXTURES.assignee_username, "max_results": 20}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_merge_request", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_changes", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_commits", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_discussions", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_approvals", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_pipelines", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_diff_versions", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_participants", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_time_stats", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_resource_label_events", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_resource_milestone_events", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_resource_state_events", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_list_mr_by_milestone", "arguments": {"milestone": FIXTURES.milestone, "project_id": FIXTURES.project_id, "max_results": 20}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_list_mr_by_labels", "arguments": {"labels": FIXTURES.labels, "project_id": FIXTURES.project_id, "max_results": 20}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_list_mr_by_target_branch", "arguments": {"target_branch": FIXTURES.branch_name, "project_id": FIXTURES.project_id, "max_results": 20}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_list_mr_by_source_branch", "arguments": {"source_branch": FIXTURES.branch_name, "project_id": FIXTURES.project_id, "max_results": 20}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_closes_issues", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_list_draft_mrs", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "merge_requests", "enabled": True},
    {"name": "gitlab_get_mr_merge_status", "arguments": {"mr_iid": FIXTURES.mr_iid, "project_id": FIXTURES.project_id}, "category": "merge_requests", "enabled": True},
]