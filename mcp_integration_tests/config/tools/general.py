from ..fixtures import FIXTURES

"""General tools configuration."""

TOOLS = [
    {"name": "gitlab_get_current_user", "arguments": {}, "category": "general", "enabled": True},
    {"name": "gitlab_get_server_version", "arguments": {}, "category": "general", "enabled": True},
    {"name": "gitlab_list_projects_general", "arguments": {"owned": FIXTURES.owned, "starred": FIXTURES.starred, "visibility": FIXTURES.visibility, "search": FIXTURES.search, "max_results": 20}, "category": "general", "enabled": True},
    {"name": "gitlab_get_project_general", "arguments": {"project_id": FIXTURES.project_id}, "category": "general", "enabled": True},
    {"name": "gitlab_search_projects_general", "arguments": {"query": FIXTURES.query, "max_results": 10}, "category": "general", "enabled": True},
    {"name": "gitlab_list_merge_requests_general", "arguments": {"project_id": FIXTURES.project_id, "state": "opened", "assignee_username": FIXTURES.assignee_username, "author_username": FIXTURES.author_username, "max_results": 20}, "category": "general", "enabled": True},
    {"name": "gitlab_get_merge_request_general", "arguments": {"project_id": FIXTURES.project_id, "mr_iid": FIXTURES.mr_iid}, "category": "general", "enabled": True},
    {"name": "gitlab_get_mr_changes_general", "arguments": {"project_id": FIXTURES.project_id, "mr_iid": FIXTURES.mr_iid}, "category": "general", "enabled": True},
    {"name": "gitlab_get_mr_commits_general", "arguments": {"project_id": FIXTURES.project_id, "mr_iid": FIXTURES.mr_iid}, "category": "general", "enabled": True},
    {"name": "gitlab_get_mr_discussions_general", "arguments": {"project_id": FIXTURES.project_id, "mr_iid": FIXTURES.mr_iid}, "category": "general", "enabled": True},
    {"name": "gitlab_get_mr_pipelines_general", "arguments": {"project_id": FIXTURES.project_id, "mr_iid": FIXTURES.mr_iid}, "category": "general", "enabled": True},
    {"name": "gitlab_get_mr_closes_issues_general", "arguments": {"project_id": FIXTURES.project_id, "mr_iid": FIXTURES.mr_iid}, "category": "general", "enabled": True},
    {"name": "gitlab_list_branches_general", "arguments": {"project_id": FIXTURES.project_id, "search": FIXTURES.search, "max_results": 20}, "category": "general", "enabled": True},
    {"name": "gitlab_get_file_content_general", "arguments": {"project_id": FIXTURES.project_id, "file_path": FIXTURES.file_path, "ref": "develop"}, "category": "general", "enabled": True},
    {"name": "gitlab_list_commits_general", "arguments": {"project_id": FIXTURES.project_id, "ref_name": "develop", "since": FIXTURES.since, "until": FIXTURES.until, "max_results": 20}, "category": "general", "enabled": True},
    {"name": "gitlab_search_users_general", "arguments": {"query": FIXTURES.query, "max_results": 10}, "category": "general", "enabled": True},
]


