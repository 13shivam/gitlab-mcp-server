"""Projects tools configuration."""
from ..fixtures import FIXTURES

TOOLS =  [
    {"name": "gitlab_list_projects", "arguments": {"owned": FIXTURES.owned, "starred": FIXTURES.starred, "visibility": FIXTURES.visibility, "search": FIXTURES.search, "max_results": 20}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_search_projects_smart", "arguments": {"query": FIXTURES.query, "max_results": 10, "include_archived": False}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_members", "arguments": {"project_id": FIXTURES.project_id, "max_results": 50}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_variables", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_statistics", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_languages", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_list_project_forks", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_hooks", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_deploy_keys", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_labels", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_milestones", "arguments": {"project_id": FIXTURES.project_id, "state": "active"}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_environments", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_releases", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_snippets", "arguments": {"project_id": FIXTURES.project_id, "max_results": 20}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_access_tokens", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_badges", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_protected_branches", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_protected_tags", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
    {"name": "gitlab_get_project_push_rules", "arguments": {"project_id": FIXTURES.project_id}, "category": "projects", "enabled": True},
]