"""gitlab domain models"""

import re
from datetime import datetime, timezone
from typing import Any, Optional, List, Dict, Union

from pydantic import BaseModel, Field, computed_field


class GitLabUser(BaseModel):
    """Enhanced GitLab user model."""
    id: int
    username: str
    name: str
    email: Optional[str] = None
    avatar_url: Optional[str] = None
    web_url: str
    state: str

    @computed_field
    @property
    def display_name(self) -> str:
        """Get display name (name or username)."""
        return self.name or self.username

    @computed_field
    @property
    def is_active(self) -> bool:
        """Check if user is active."""
        return self.state == "active"


class GitLabProject(BaseModel):
    """Enhanced GitLab project model."""
    id: int
    name: str
    path: str
    path_with_namespace: str
    description: Optional[str] = None
    web_url: str
    visibility: str
    default_branch: Optional[str] = None
    created_at: datetime
    last_activity_at: Optional[datetime] = None
    star_count: int = 0
    forks_count: int = 0
    open_issues_count: int = 0

    @computed_field
    @property
    def namespace(self) -> str:
        """Extract namespace from path_with_namespace."""
        parts = self.path_with_namespace.split('/')
        return '/'.join(parts[:-1]) if len(parts) > 1 else ""

    @computed_field
    @property
    def is_public(self) -> bool:
        """Check if project is public."""
        return self.visibility == "public"

    @computed_field
    @property
    def activity_score(self) -> float:
        """Calculate activity score based on various metrics."""
        base_score = self.star_count * 2 + self.forks_count * 3 + self.open_issues_count

        # Boost for recent activity
        if self.last_activity_at:
            now = datetime.now(timezone.utc)
            last_activity = self.last_activity_at
            if last_activity.tzinfo is None:
                last_activity = last_activity.replace(tzinfo=timezone.utc)

            days_since_activity = (now - last_activity).days
            activity_multiplier = max(0.1, 1 - (days_since_activity / 365))
            base_score *= activity_multiplier

        return round(base_score, 2)

    @staticmethod
    def extract_project_id_from_url(url: str) -> Optional[int]:
        """Extract project ID from GitLab URL."""
        patterns = [
            r'/projects/(\d+)',
            r'/-/project/(\d+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return int(match.group(1))

        return None


class GitLabMergeRequest(BaseModel):
    """Enhanced GitLab merge request model."""
    id: int
    iid: int
    title: str
    description: Optional[str] = None
    state: str
    web_url: str
    source_branch: str
    target_branch: str
    author: GitLabUser
    assignee: Optional[GitLabUser] = None
    created_at: datetime
    updated_at: datetime
    merged_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    merge_status: str
    draft: bool = False
    work_in_progress: bool = False
    upvotes: int = 0
    downvotes: int = 0
    user_notes_count: int = 0
    changes_count: Optional[str] = None

    @computed_field
    @property
    def is_mergeable(self) -> bool:
        """Check if MR is in mergeable state."""
        return (
                self.state == "opened" and
                self.merge_status == "can_be_merged" and
                not self.draft and
                not self.work_in_progress
        )

    @computed_field
    @property
    def age_days(self) -> int:
        """Get age of MR in days."""
        now = datetime.now(timezone.utc)
        created = self.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        return (now - created).days

    @computed_field
    @property
    def engagement_score(self) -> float:
        """Calculate engagement score."""
        return float(self.upvotes + self.user_notes_count - self.downvotes)

    @staticmethod
    def extract_mr_info_from_url(url: str) -> Optional[Dict[str, Union[int, str]]]:
        """Extract MR info from GitLab URL."""
        pattern = r'/([^/]+/[^/]+)/-/merge_requests/(\d+)'
        match = re.search(pattern, url)

        if match:
            return {
                'project_path': match.group(1),
                'mr_iid': int(match.group(2))
            }

        return None


class GitLabIssue(BaseModel):
    """Enhanced GitLab issue model."""
    id: int
    iid: int
    title: str
    description: Optional[str] = None
    state: str
    web_url: str
    author: GitLabUser
    assignee: Optional[GitLabUser] = None
    created_at: datetime
    updated_at: datetime
    closed_at: Optional[datetime] = None
    due_date: Optional[str] = None
    labels: List[str] = Field(default_factory=list)
    upvotes: int = 0
    downvotes: int = 0
    user_notes_count: int = 0

    @computed_field
    @property
    def is_overdue(self) -> bool:
        """Check if issue is overdue."""
        if not self.due_date or self.state == "closed":
            return False

        try:
            due = datetime.fromisoformat(self.due_date.replace('Z', '+00:00'))
            now = datetime.now(timezone.utc)
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
            return now > due
        except (ValueError, TypeError):
            return False

    @computed_field
    @property
    def priority_labels(self) -> List[str]:
        """Extract priority-related labels."""
        priority_keywords = ['priority', 'urgent', 'critical', 'high', 'low', 'medium']
        return [label for label in self.labels
                if any(keyword in label.lower() for keyword in priority_keywords)]

    @computed_field
    @property
    def type_labels(self) -> List[str]:
        """Extract type-related labels."""
        type_keywords = ['bug', 'feature', 'enhancement', 'task', 'epic']
        return [label for label in self.labels
                if any(keyword in label.lower() for keyword in type_keywords)]


class GitLabCommit(BaseModel):
    """Enhanced GitLab commit model."""
    id: str
    short_id: str
    title: str
    message: str
    author_name: str
    author_email: str
    authored_date: datetime
    committer_name: str
    committer_email: str
    committed_date: datetime
    web_url: str
    stats: Optional[Dict[str, Any]] = None

    @computed_field
    @property
    def is_merge_commit(self) -> bool:
        """Check if this is a merge commit."""
        return "merge" in self.title.lower() or "Merge branch" in self.message

    @computed_field
    @property
    def referenced_issues(self) -> List[str]:
        """Extract issue references from commit message."""
        # Pattern for issue references: #123, fixes #123, closes #456
        pattern = r'(?:fixes?|closes?|resolves?)\s*#(\d+)|#(\d+)'
        matches = re.findall(pattern, self.message, re.IGNORECASE)

        issues = []
        for match in matches:
            issue_num = match[0] or match[1]
            if issue_num:
                issues.append(f"#{issue_num}")

        return list(set(issues))


class GitLabBranch(BaseModel):
    """Enhanced GitLab branch model."""
    name: str
    commit: GitLabCommit
    merged: bool = False
    protected: bool = False
    default: bool = False
    developers_can_push: bool = False
    developers_can_merge: bool = False
    can_push: bool = False
    web_url: Optional[str] = None

    @computed_field
    @property
    def is_feature_branch(self) -> bool:
        """Check if this is a feature branch."""
        feature_patterns = ['feature/', 'feat/', 'dev/', 'develop']
        return any(self.name.startswith(pattern) for pattern in feature_patterns)

    @computed_field
    @property
    def is_release_branch(self) -> bool:
        """Check if this is a release branch."""
        release_patterns = ['release/', 'rel/', 'hotfix/']
        return any(self.name.startswith(pattern) for pattern in release_patterns)


class ContentContext(BaseModel):
    """Context information for content processing."""
    project_id: Optional[int] = None
    project_path: Optional[str] = None
    issue_iid: Optional[int] = None
    mr_iid: Optional[int] = None
    branch_name: Optional[str] = None
    commit_sha: Optional[str] = None
    user_mentions: List[str] = Field(default_factory=list)
    issue_references: List[str] = Field(default_factory=list)
    mr_references: List[str] = Field(default_factory=list)

    def merge_context(self, other: 'ContentContext') -> 'ContentContext':
        """Merge with another context, preferring non-None values."""
        return ContentContext(
            project_id=self.project_id or other.project_id,
            project_path=self.project_path or other.project_path,
            issue_iid=self.issue_iid or other.issue_iid,
            mr_iid=self.mr_iid or other.mr_iid,
            branch_name=self.branch_name or other.branch_name,
            commit_sha=self.commit_sha or other.commit_sha,
            user_mentions=list(set(self.user_mentions + other.user_mentions)),
            issue_references=list(set(self.issue_references + other.issue_references)),
            mr_references=list(set(self.mr_references + other.mr_references)),
        )
