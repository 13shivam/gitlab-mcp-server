"""Unit tests for domain models."""

import pytest
from datetime import datetime, timezone
from src.domain.models import (
    GitLabUser,
    GitLabProject,
    GitLabMergeRequest,
    GitLabIssue,
    GitLabCommit,
    GitLabBranch,
    ContentContext
)


class TestGitLabUser:
    """Test GitLabUser model."""

    @pytest.fixture
    def user_data(self):
        return {
            "id": 123,
            "username": "testuser",
            "name": "Test User",
            "email": "test@example.com",
            "avatar_url": "https://example.com/avatar.jpg",
            "web_url": "https://gitlab.com/testuser",
            "state": "active"
        }

    def test_display_name_with_name(self, user_data):
        user = GitLabUser(**user_data)
        assert user.display_name == "Test User"

    def test_display_name_without_name(self, user_data):
        user_data["name"] = ""
        user = GitLabUser(**user_data)
        assert user.display_name == "testuser"

    def test_is_active_true(self, user_data):
        user = GitLabUser(**user_data)
        assert user.is_active is True

    def test_is_active_false(self, user_data):
        user_data["state"] = "blocked"
        user = GitLabUser(**user_data)
        assert user.is_active is False


class TestGitLabProject:
    """Test GitLabProject model."""

    @pytest.fixture
    def project_data(self):
        return {
            "id": 456,
            "name": "test-project",
            "path": "test-project",
            "path_with_namespace": "group/test-project",
            "description": "Test project",
            "web_url": "https://gitlab.com/group/test-project",
            "visibility": "public",
            "default_branch": "main",
            "created_at": datetime(2023, 1, 1, tzinfo=timezone.utc),
            "last_activity_at": datetime(2023, 12, 1, tzinfo=timezone.utc),
            "star_count": 10,
            "forks_count": 5,
            "open_issues_count": 3
        }

    def test_namespace_extraction(self, project_data):
        project = GitLabProject(**project_data)
        assert project.namespace == "group"

    def test_namespace_no_namespace(self, project_data):
        project_data["path_with_namespace"] = "standalone-project"
        project = GitLabProject(**project_data)
        assert project.namespace == ""

    def test_is_public_true(self, project_data):
        project = GitLabProject(**project_data)
        assert project.is_public is True

    def test_is_public_false(self, project_data):
        project_data["visibility"] = "private"
        project = GitLabProject(**project_data)
        assert project.is_public is False

    def test_activity_score_calculation(self, project_data):
        project = GitLabProject(**project_data)
        # Base: 10*2 + 5*3 + 3 = 38
        # Recent activity should boost score
        assert project.activity_score > 0

    def test_activity_score_no_activity(self, project_data):
        project_data["last_activity_at"] = None
        project = GitLabProject(**project_data)
        expected = 10 * 2 + 5 * 3 + 3  # 38
        assert project.activity_score == expected

    def test_extract_project_id_from_url_valid(self):
        url = "https://gitlab.com/projects/123"
        assert GitLabProject.extract_project_id_from_url(url) == 123

    def test_extract_project_id_from_url_invalid(self):
        url = "https://gitlab.com/group/project"
        assert GitLabProject.extract_project_id_from_url(url) is None


class TestGitLabMergeRequest:
    """Test GitLabMergeRequest model."""

    @pytest.fixture
    def user_data(self):
        return {
            "id": 1,
            "username": "author",
            "name": "Author",
            "web_url": "https://gitlab.com/author",
            "state": "active"
        }

    @pytest.fixture
    def mr_data(self, user_data):
        return {
            "id": 789,
            "iid": 1,
            "title": "Test MR",
            "description": "Test merge request",
            "state": "opened",
            "web_url": "https://gitlab.com/group/project/-/merge_requests/1",
            "source_branch": "feature",
            "target_branch": "main",
            "author": GitLabUser(**user_data),
            "created_at": datetime(2023, 1, 1, tzinfo=timezone.utc),
            "updated_at": datetime(2023, 1, 2, tzinfo=timezone.utc),
            "merge_status": "can_be_merged",
            "draft": False,
            "work_in_progress": False,
            "upvotes": 5,
            "downvotes": 1,
            "user_notes_count": 3
        }

    def test_is_mergeable_true(self, mr_data):
        mr = GitLabMergeRequest(**mr_data)
        assert mr.is_mergeable is True

    def test_is_mergeable_draft(self, mr_data):
        mr_data["draft"] = True
        mr = GitLabMergeRequest(**mr_data)
        assert mr.is_mergeable is False

    def test_is_mergeable_wip(self, mr_data):
        mr_data["work_in_progress"] = True
        mr = GitLabMergeRequest(**mr_data)
        assert mr.is_mergeable is False

    def test_is_mergeable_closed(self, mr_data):
        mr_data["state"] = "closed"
        mr = GitLabMergeRequest(**mr_data)
        assert mr.is_mergeable is False

    def test_age_days(self, mr_data):
        mr = GitLabMergeRequest(**mr_data)
        assert mr.age_days > 0

    def test_engagement_score(self, mr_data):
        mr = GitLabMergeRequest(**mr_data)
        # 5 upvotes + 3 notes - 1 downvote = 7
        assert mr.engagement_score == 7.0

    def test_extract_mr_info_from_url_valid(self):
        url = "https://gitlab.com/group/project/-/merge_requests/123"
        info = GitLabMergeRequest.extract_mr_info_from_url(url)
        assert info == {"project_path": "group/project", "mr_iid": 123}

    def test_extract_mr_info_from_url_invalid(self):
        url = "https://gitlab.com/group/project"
        assert GitLabMergeRequest.extract_mr_info_from_url(url) is None


class TestGitLabIssue:
    """Test GitLabIssue model."""

    @pytest.fixture
    def user_data(self):
        return {
            "id": 1,
            "username": "author",
            "name": "Author",
            "web_url": "https://gitlab.com/author",
            "state": "active"
        }

    @pytest.fixture
    def issue_data(self, user_data):
        return {
            "id": 101,
            "iid": 1,
            "title": "Test Issue",
            "description": "Test issue description",
            "state": "opened",
            "web_url": "https://gitlab.com/group/project/-/issues/1",
            "author": GitLabUser(**user_data),
            "created_at": datetime(2023, 1, 1, tzinfo=timezone.utc),
            "updated_at": datetime(2023, 1, 2, tzinfo=timezone.utc),
            "due_date": "2023-01-15T00:00:00Z",
            "labels": ["bug", "priority::high", "frontend", "critical"],
            "upvotes": 2,
            "downvotes": 0,
            "user_notes_count": 5
        }

    def test_is_overdue_true(self, issue_data):
        # Set due date in the past
        issue_data["due_date"] = "2020-01-01T00:00:00Z"
        issue = GitLabIssue(**issue_data)
        assert issue.is_overdue is True

    def test_is_overdue_false_future(self, issue_data):
        # Set due date in the future
        issue_data["due_date"] = "2030-01-01T00:00:00Z"
        issue = GitLabIssue(**issue_data)
        assert issue.is_overdue is False

    def test_is_overdue_false_closed(self, issue_data):
        issue_data["state"] = "closed"
        issue_data["due_date"] = "2020-01-01T00:00:00Z"
        issue = GitLabIssue(**issue_data)
        assert issue.is_overdue is False

    def test_is_overdue_no_due_date(self, issue_data):
        issue_data["due_date"] = None
        issue = GitLabIssue(**issue_data)
        assert issue.is_overdue is False

    def test_is_overdue_invalid_date(self, issue_data):
        issue_data["due_date"] = "invalid-date"
        issue = GitLabIssue(**issue_data)
        assert issue.is_overdue is False

    def test_priority_labels(self, issue_data):
        issue = GitLabIssue(**issue_data)
        priority_labels = issue.priority_labels
        assert "priority::high" in priority_labels
        assert "critical" in priority_labels
        assert len(priority_labels) == 2

    def test_type_labels(self, issue_data):
        issue = GitLabIssue(**issue_data)
        type_labels = issue.type_labels
        assert "bug" in type_labels
        assert len(type_labels) == 1


class TestGitLabCommit:
    """Test GitLabCommit model."""

    @pytest.fixture
    def commit_data(self):
        return {
            "id": "abc123def456",
            "short_id": "abc123d",
            "title": "Fix bug in authentication",
            "message": "Fix bug in authentication\n\nFixes #123\nCloses #456",
            "author_name": "Test Author",
            "author_email": "author@example.com",
            "authored_date": datetime(2023, 1, 1, tzinfo=timezone.utc),
            "committer_name": "Test Committer",
            "committer_email": "committer@example.com",
            "committed_date": datetime(2023, 1, 1, tzinfo=timezone.utc),
            "web_url": "https://gitlab.com/group/project/-/commit/abc123def456"
        }

    def test_is_merge_commit_true(self, commit_data):
        commit_data["title"] = "Merge branch 'feature' into 'main'"
        commit = GitLabCommit(**commit_data)
        assert commit.is_merge_commit is True

    def test_is_merge_commit_false(self, commit_data):
        commit = GitLabCommit(**commit_data)
        assert commit.is_merge_commit is False

    def test_referenced_issues(self, commit_data):
        commit = GitLabCommit(**commit_data)
        issues = commit.referenced_issues
        assert "#123" in issues
        assert "#456" in issues
        assert len(issues) == 2

    def test_referenced_issues_none(self, commit_data):
        commit_data["message"] = "Simple commit message"
        commit = GitLabCommit(**commit_data)
        assert commit.referenced_issues == []


class TestGitLabBranch:
    """Test GitLabBranch model."""

    @pytest.fixture
    def commit_data(self):
        return {
            "id": "abc123",
            "short_id": "abc123",
            "title": "Test commit",
            "message": "Test commit message",
            "author_name": "Author",
            "author_email": "author@example.com",
            "authored_date": datetime(2023, 1, 1, tzinfo=timezone.utc),
            "committer_name": "Committer",
            "committer_email": "committer@example.com",
            "committed_date": datetime(2023, 1, 1, tzinfo=timezone.utc),
            "web_url": "https://gitlab.com/group/project/-/commit/abc123"
        }

    @pytest.fixture
    def branch_data(self, commit_data):
        return {
            "name": "feature/new-feature",
            "commit": GitLabCommit(**commit_data),
            "merged": False,
            "protected": False,
            "default": False
        }

    def test_is_feature_branch_true(self, branch_data):
        branch = GitLabBranch(**branch_data)
        assert branch.is_feature_branch is True

    def test_is_feature_branch_false(self, branch_data):
        branch_data["name"] = "main"
        branch = GitLabBranch(**branch_data)
        assert branch.is_feature_branch is False

    def test_is_release_branch_true(self, branch_data):
        branch_data["name"] = "release/v1.0.0"
        branch = GitLabBranch(**branch_data)
        assert branch.is_release_branch is True

    def test_is_release_branch_false(self, branch_data):
        branch = GitLabBranch(**branch_data)
        assert branch.is_release_branch is False


class TestContentContext:
    """Test ContentContext model."""

    def test_merge_context_basic(self):
        context1 = ContentContext(project_id=123, issue_iid=456)
        context2 = ContentContext(project_path="group/project", mr_iid=789)
        
        merged = context1.merge_context(context2)
        
        assert merged.project_id == 123
        assert merged.project_path == "group/project"
        assert merged.issue_iid == 456
        assert merged.mr_iid == 789

    def test_merge_context_prefer_first(self):
        context1 = ContentContext(project_id=123, project_path="first/project")
        context2 = ContentContext(project_id=456, project_path="second/project")
        
        merged = context1.merge_context(context2)
        
        assert merged.project_id == 123
        assert merged.project_path == "first/project"

    def test_merge_context_lists(self):
        context1 = ContentContext(
            user_mentions=["user1", "user2"],
            issue_references=["#123"]
        )
        context2 = ContentContext(
            user_mentions=["user2", "user3"],
            issue_references=["#456"]
        )
        
        merged = context1.merge_context(context2)
        
        assert set(merged.user_mentions) == {"user1", "user2", "user3"}
        assert set(merged.issue_references) == {"#123", "#456"}

    def test_merge_context_deduplication(self):
        context1 = ContentContext(user_mentions=["user1", "user1"])
        context2 = ContentContext(user_mentions=["user1", "user2"])
        
        merged = context1.merge_context(context2)
        
        # Should deduplicate
        assert len(merged.user_mentions) == 2
        assert set(merged.user_mentions) == {"user1", "user2"}
