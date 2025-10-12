"""Issues tools configuration."""
from ..fixtures import FIXTURES

TOOLS = [
    {"name": "gitlab_list_issues_smart", "arguments": {"project_id": FIXTURES.project_id, "state": "opened", "labels": FIXTURES.labels, "assignee_username": FIXTURES.assignee_username, "author_username": FIXTURES.author_username, "search": FIXTURES.search, "created_after": FIXTURES.created_after, "created_before": FIXTURES.created_before, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_get_issue_smart", "arguments": {"issue_ref": FIXTURES.issue_ref, "project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_search_issues_contextual", "arguments": {"query": FIXTURES.query, "project_id": FIXTURES.project_id, "scope": "all", "max_results": 15}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_issues", "arguments": {"project_id": FIXTURES.project_id, "state": "opened", "assignee_username": FIXTURES.assignee_username, "author_username": FIXTURES.author_username, "labels": FIXTURES.labels, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_get_issue", "arguments": {"project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_get_issue_notes", "arguments": {"project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_get_issue_time_stats", "arguments": {"project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_get_issue_participants", "arguments": {"project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_issue_links", "arguments": {"project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_get_issue_resource_label_events", "arguments": {"project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_get_issue_resource_milestone_events", "arguments": {"project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_get_issue_resource_state_events", "arguments": {"project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_issues_by_milestone", "arguments": {"project_id": FIXTURES.project_id, "milestone": FIXTURES.milestone, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_issues_by_labels", "arguments": {"project_id": FIXTURES.project_id, "labels": FIXTURES.labels, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_overdue_issues", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_issues_without_assignee", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_issues_without_milestone", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_issues_without_labels", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_issues_by_weight", "arguments": {"project_id": FIXTURES.project_id, "weight": FIXTURES.weight, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_confidential_issues", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "issues", "enabled": True},
    {"name": "gitlab_get_issue_related_merge_requests", "arguments": {"project_id": FIXTURES.project_id, "issue_iid": FIXTURES.issue_iid}, "category": "issues", "enabled": True},
    {"name": "gitlab_list_issues_by_epic", "arguments": {"project_id": FIXTURES.project_id, "epic_id": FIXTURES.epic_id, "max_results": 20}, "category": "issues", "enabled": True},
]