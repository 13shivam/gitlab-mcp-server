"""Search tools configuration."""
from ..fixtures import FIXTURES

TOOLS = [
    {"name": "gitlab_search_projects", "arguments": {"query": FIXTURES.query, "max_results": 10}, "category": "search", "enabled": True},
    {"name": "gitlab_search_code", "arguments": {"query": FIXTURES.query, "project_id": FIXTURES.project_id, "ref": FIXTURES.branch_name, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_commits", "arguments": {"query": FIXTURES.query, "project_id": FIXTURES.project_id, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_users", "arguments": {"query": FIXTURES.query, "max_results": 20, "active_only": True}, "category": "search", "enabled": True},
    {"name": "gitlab_global_search", "arguments": {"query": FIXTURES.query, "scope": "all", "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_issues", "arguments": {"project_id": FIXTURES.project_id, "query": FIXTURES.query, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_merge_requests", "arguments": {"project_id": FIXTURES.project_id, "query": FIXTURES.query, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_milestones", "arguments": {"project_id": FIXTURES.project_id, "query": FIXTURES.query, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_notes", "arguments": {"project_id": FIXTURES.project_id, "query": FIXTURES.query, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_wiki_blobs", "arguments": {"project_id": FIXTURES.project_id, "query": FIXTURES.query, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_groups", "arguments": {"query": FIXTURES.query, "max_results": 10}, "category": "search", "enabled": True},
    {"name": "gitlab_search_snippets", "arguments": {"query": FIXTURES.query, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_by_filename", "arguments": {"project_id": FIXTURES.project_id, "filename": FIXTURES.filename, "ref": FIXTURES.branch_name, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_by_file_extension", "arguments": {"project_id": FIXTURES.project_id, "extension": FIXTURES.extension, "ref": FIXTURES.branch_name, "max_results": 50}, "category": "search", "enabled": True},
    {"name": "gitlab_search_projects_by_language", "arguments": {"language": FIXTURES.language, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_projects_by_topic", "arguments": {"topic": FIXTURES.topic, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_recent_activity", "arguments": {"project_id": FIXTURES.project_id, "action": FIXTURES.action, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_project_members_by_role", "arguments": {"project_id": FIXTURES.project_id, "access_level": FIXTURES.access_level, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_labels_by_color", "arguments": {"project_id": FIXTURES.project_id, "color": FIXTURES.color, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_environments_by_state", "arguments": {"project_id": FIXTURES.project_id, "state": FIXTURES.state, "max_results": 20}, "category": "search", "enabled": True},
    {"name": "gitlab_search_releases_by_tag_pattern", "arguments": {"project_id": FIXTURES.project_id, "pattern": "v*", "max_results": 20}, "category": "search", "enabled": True},
]