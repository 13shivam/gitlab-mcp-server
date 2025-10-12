"""Pytest configuration and fixtures."""

import pytest
from unittest.mock import Mock, MagicMock
from src.core.container import Container


@pytest.fixture
def mock_gitlab_client():
    """Mock GitLab client."""
    client = Mock()
    client.projects = Mock()
    client.users = Mock()
    return client


@pytest.fixture
def mock_project():
    """Mock GitLab project."""
    project = Mock()
    project.id = 123
    project.name = "test-project"
    project.path_with_namespace = "group/test-project"
    return project


@pytest.fixture
def mock_container():
    """Mock DI container."""
    container = Mock(spec=Container)
    container.gitlab_client = Mock()
    container.context_extractor = Mock()
    container.url_deducer = Mock()
    return container


@pytest.fixture
def mock_fastmcp_context():
    """Mock FastMCP context."""
    ctx = Mock()
    ctx.container = Mock()
    return ctx
