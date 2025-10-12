"""Repository tools configuration."""
from ..fixtures import FIXTURES

TOOLS = [
    {"name": "gitlab_list_branches", "arguments": {"project_id": FIXTURES.project_id, "search": FIXTURES.search, "max_results": 20}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_commit", "arguments": {"commit_sha": FIXTURES.commit_sha, "project_id": FIXTURES.project_id, "include_stats": True}, "category": "repository", "enabled": True},
    {"name": "gitlab_list_commits", "arguments": {"project_id": FIXTURES.project_id, "ref_name": "develop", "since": FIXTURES.since, "until": FIXTURES.until, "author": FIXTURES.author_username, "max_results": 20}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_file_content", "arguments": {"file_path": FIXTURES.file_path, "project_id": FIXTURES.project_id, "ref": FIXTURES.branch_name}, "category": "repository", "enabled": True},
    {"name": "gitlab_list_repository_tree", "arguments": {"project_id": FIXTURES.project_id, "path": "", "ref": FIXTURES.branch_name, "recursive": False, "max_results": 100}, "category": "repository", "enabled": True},
    {"name": "gitlab_list_tags", "arguments": {"project_id": FIXTURES.project_id, "search": FIXTURES.search, "max_results": 20}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_tag", "arguments": {"project_id": FIXTURES.project_id, "tag_name": FIXTURES.tag_name}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_branch", "arguments": {"project_id": FIXTURES.project_id, "branch_name": FIXTURES.branch_name}, "category": "repository", "enabled": True},
    {"name": "gitlab_compare_branches", "arguments": {"project_id": FIXTURES.project_id, "from_ref": FIXTURES.branch_name, "to_ref": FIXTURES.branch_name}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_commit_diff", "arguments": {"project_id": FIXTURES.project_id, "commit_sha": FIXTURES.commit_sha}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_commit_comments", "arguments": {"project_id": FIXTURES.project_id, "commit_sha": FIXTURES.commit_sha}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_commit_statuses", "arguments": {"project_id": FIXTURES.project_id, "commit_sha": FIXTURES.commit_sha}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_file_blame", "arguments": {"project_id": FIXTURES.project_id, "file_path": FIXTURES.file_path, "ref": FIXTURES.branch_name}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_repository_contributors", "arguments": {"project_id": FIXTURES.project_id, "max_results": 50}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_repository_archive", "arguments": {"project_id": FIXTURES.project_id, "ref": FIXTURES.branch_name, "format": "tar.gz"}, "category": "repository", "enabled": True},
    {"name": "gitlab_list_commit_refs", "arguments": {"project_id": FIXTURES.project_id, "commit_sha": FIXTURES.commit_sha}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_file_history", "arguments": {"project_id": FIXTURES.project_id, "file_path": FIXTURES.file_path, "ref": FIXTURES.branch_name, "max_results": 20}, "category": "repository", "enabled": True},
    {"name": "gitlab_search_repository_files", "arguments": {"project_id": FIXTURES.project_id, "query": FIXTURES.query, "ref": FIXTURES.branch_name, "max_results": 20}, "category": "repository", "enabled": True},
    {"name": "gitlab_get_repository_size", "arguments": {"project_id": FIXTURES.project_id}, "category": "repository", "enabled": True},
    {"name": "gitlab_list_submodules", "arguments": {"project_id": FIXTURES.project_id, "ref": FIXTURES.branch_name}, "category": "repository", "enabled": True},
]
