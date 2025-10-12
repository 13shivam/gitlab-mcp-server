"""Unit tests for decorators."""

import pytest
from unittest.mock import patch
from src.core.decorators import (
    gitlab_error_handler,
    read_only_protection,
    tool_access_control
)
from src.exceptions import GitLabError, GitLabAuthenticationError, GitLabNotFoundError


class TestGitLabErrorHandler:
    """Test gitlab_error_handler decorator."""

    def test_no_error(self):
        @gitlab_error_handler()
        def test_func():
            return "success"
        
        assert test_func() == "success"

    def test_gitlab_auth_error(self):
        @gitlab_error_handler()
        def test_func():
            raise GitLabAuthenticationError("Auth failed")
        
        result = test_func()
        assert "error" in result
        assert "Authentication failed" in result["error"]

    def test_gitlab_not_found_error(self):
        @gitlab_error_handler()
        def test_func():
            raise GitLabNotFoundError("Not found")
        
        result = test_func()
        assert "error" in result
        assert "Resource not found" in result["error"]

    def test_gitlab_error(self):
        @gitlab_error_handler()
        def test_func():
            raise GitLabError("API error")
        
        result = test_func()
        assert "error" in result
        assert "GitLab API error" in result["error"]

    def test_unexpected_error(self):
        @gitlab_error_handler()
        def test_func():
            raise ValueError("Unexpected")
        
        result = test_func()
        assert "error" in result
        assert "Unexpected error" in result["error"]

    def test_return_none_on_error(self):
        @gitlab_error_handler(return_error_dict=False)
        def test_func():
            raise GitLabError("Error")
        
        assert test_func() is None

    @pytest.mark.asyncio
    async def test_async_function(self):
        @gitlab_error_handler()
        async def test_func():
            return "success"
        
        result = await test_func()
        assert result == "success"

    @pytest.mark.asyncio
    async def test_async_function_error(self):
        @gitlab_error_handler()
        async def test_func():
            raise GitLabError("Error")
        
        result = await test_func()
        assert "error" in result


class TestReadOnlyProtection:
    """Test read_only_protection decorator."""

    @patch.dict('os.environ', {'READ_ONLY_MODE': 'true'})
    def test_blocks_write_operation(self):
        @read_only_protection(operation_type="write")
        def test_func():
            return "executed"
        
        result = test_func()
        assert "error" in result
        assert "read-only mode" in result["error"]

    @patch.dict('os.environ', {'READ_ONLY_MODE': 'false'})
    def test_allows_write_when_disabled(self):
        @read_only_protection(operation_type="write")
        def test_func():
            return "executed"
        
        assert test_func() == "executed"

    @patch.dict('os.environ', {'READ_ONLY_MODE': 'true'})
    def test_allows_read_operation(self):
        @read_only_protection(operation_type="read")
        def test_func():
            return "executed"
        
        assert test_func() == "executed"

    @patch.dict('os.environ', {'READ_ONLY_MODE': 'true'})
    def test_blocks_admin_operation(self):
        @read_only_protection(operation_type="admin")
        def test_func():
            return "executed"
        
        result = test_func()
        assert "error" in result


class TestToolAccessControl:
    """Test tool_access_control decorator."""

    @patch.dict('os.environ', {'ENABLED_TOOLS': ''})
    def test_allows_all_when_empty(self):
        @tool_access_control(required_tools=["tool1"])
        def test_func():
            return "executed"
        
        assert test_func() == "executed"

    @patch.dict('os.environ', {'ENABLED_TOOLS': 'tool1,tool2'})
    def test_allows_enabled_tool(self):
        @tool_access_control(required_tools=["tool1"])
        def test_func():
            return "executed"
        
        assert test_func() == "executed"

    @patch.dict('os.environ', {'ENABLED_TOOLS': 'tool1,tool2'})
    def test_blocks_disabled_tool(self):
        @tool_access_control(required_tools=["tool3"])
        def test_func():
            return "executed"
        
        result = test_func()
        assert "error" in result
        assert "not enabled" in result["error"]

    @patch.dict('os.environ', {'ENABLED_TOOLS': 'tool1'})
    @pytest.mark.asyncio
    async def test_async_function(self):
        @tool_access_control(required_tools=["tool1"])
        async def test_func():
            return "executed"
        
        result = await test_func()
        assert result == "executed"
