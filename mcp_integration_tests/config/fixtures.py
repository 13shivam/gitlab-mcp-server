"""Test fixtures"""
from dataclasses import dataclass


@dataclass
class TestFixtures:
    """Shared test data across all tool tests."""
    project_id: str = "demo-base/group/team1/demo-project-app"
    issue_ref: str = "demo-project-app#1"
    assignee_username: str = ""
    author_username: str = ""
    branch_name: str = "develop"
    issue_iid: int = 1
    query: str = "demo-project-app"
    labels: str = "demo-project-app"
    mr_iid: int = 3
    schedule_id: int = 1
    runner_id: int = 1
    trigger_id: int = 1
    pipeline_id: int = 1
    pipeline_id_str: str = "1"
    job_id: int = 1
    file_path: str = "CODEOWNERS"
    commit_sha: str = "b6700a70904dsjdsad2e8294e0381310asda"
    owned: bool = False
    starred: bool = True
    visibility: str = "private"
    search: str = "demo-project-app"
    since: str = "2025-01-01"
    until: str = "2025-12-31"
    created_after: str = "2023-01-01"
    created_before: str = "2024-12-31"
    milestone: str = "1"
    weight: int = 1
    epic_id: int = 1
    tag_name: str = "v0.0.1"
    filename: str = "README.md"
    extension: str = "java"
    language: str = "Java"
    topic: str = "demo-project-app"
    action: str = "pushed"
    access_level: int = 30
    color: str = "#FF0000"
    state: str = "available"


FIXTURES = TestFixtures()
