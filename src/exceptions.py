"""Custom exceptions for GitLab MCP Server."""


class GitLabError(Exception):
    """Base exception for GitLab operations."""
    pass


class GitLabAuthenticationError(GitLabError):
    """Authentication failed."""
    pass


class GitLabNotFoundError(GitLabError):
    """Resource not found."""
    pass


class GitLabPermissionError(GitLabError):
    """Permission denied."""
    pass


class GitLabRateLimitError(GitLabError):
    """Rate limit exceeded."""
    pass


class GitLabServerError(GitLabError):
    """Server error."""
    pass


class GitLabTimeoutError(GitLabError):
    """Request timeout."""
    pass
