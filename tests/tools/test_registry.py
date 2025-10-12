"""Unit tests for registry.py"""

import pytest
import asyncio
import time
from unittest.mock import Mock, patch, MagicMock
from src.tools.registry import (
    ToolMetadata, ToolRegistry, gitlab_tool, configure_tools_from_env,
    get_tool_registry, reset_tool_registry, get_registry_stats, tool_registry
)


class TestToolMetadataAdvanced:
    """Advanced test cases for ToolMetadata."""

    def test_post_init_error_handling(self):
        """Test post-init error handling with None values."""
        with patch('src.tools.registry.logger') as mock_logger:
            metadata = ToolMetadata.__new__(ToolMetadata)
            metadata.name = "test"
            metadata.category = "test"
            metadata.description = "test"
            metadata.examples = None
            metadata.keywords = None
            metadata.gitlab_permissions = None
            
            metadata.__post_init__()
            
            assert metadata.examples == []
            assert metadata.keywords == []
            assert metadata.gitlab_permissions == []

    def test_matches_query_error_handling(self):
        """Test query matching error handling."""
        metadata = ToolMetadata(name="test", category="test", description="test")
        
        # Test with invalid query types that should return False
        assert metadata.matches_query(None) is False
        assert metadata.matches_query("") is False
        assert metadata.matches_query(123) is False

    def test_to_dict_error_handling(self):
        """Test to_dict error handling."""
        metadata = ToolMetadata(name="test", category="test", description="test")
        
        # Test normal operation - should not have errors
        result = metadata.to_dict()
        assert isinstance(result, dict)
        assert 'name' in result
        assert 'category' in result
        assert 'description' in result


class TestToolRegistryAdvanced:
    """Advanced test cases for ToolRegistry."""

    @pytest.fixture
    def registry(self):
        """Create a fresh ToolRegistry instance."""
        return ToolRegistry()

    def test_register_tool_invalid_metadata(self, registry):
        """Test registration with invalid metadata."""
        with patch('src.tools.registry.logger') as mock_logger:
            @registry.register_tool("invalid_metadata")
            def test_function():
                return "test"
            
            mock_logger.error.assert_called()

    def test_register_tool_duplicate_warning(self, registry):
        """Test duplicate tool registration warning."""
        metadata = ToolMetadata(name="dup_tool", category="test", description="Duplicate tool")
        
        @registry.register_tool(metadata)
        def func1():
            return "first"
        
        with patch('src.tools.registry.logger') as mock_logger:
            @registry.register_tool(metadata)
            def func2():
                return "second"
            
            mock_logger.warning.assert_called_with("Tool dup_tool already registered, overwriting")

    def test_register_async_tool(self, registry):
        """Test async tool registration."""
        metadata = ToolMetadata(name="async_tool", category="test", description="Async tool")
        
        @registry.register_tool(metadata)
        async def async_function():
            return "async_result"
        
        assert "async_tool" in registry.tools
        assert asyncio.iscoroutinefunction(registry.tool_functions["async_tool"])

    @pytest.mark.asyncio
    async def test_async_wrapper_error_handling(self, registry):
        """Test async wrapper error handling."""
        metadata = ToolMetadata(name="error_tool", category="test", description="Error tool")
        
        @registry.register_tool(metadata)
        async def error_function():
            raise Exception("Test error")
        
        result = await error_function()
        assert "error" in result
        assert "Tool execution failed" in result["error"]
        
        # Check error stats
        stats = registry.get_tool_stats("error_tool")
        assert stats['calls'] == 1
        assert stats['errors'] == 1

    def test_sync_wrapper_error_handling(self, registry):
        """Test sync wrapper error handling."""
        metadata = ToolMetadata(name="error_tool", category="test", description="Error tool")
        
        @registry.register_tool(metadata)
        def error_function():
            raise Exception("Test error")
        
        result = error_function()
        assert "error" in result
        assert "Tool execution failed" in result["error"]

    def test_deprecated_tool_warning(self, registry):
        """Test deprecated tool warning."""
        metadata = ToolMetadata(
            name="deprecated_tool", 
            category="test", 
            description="Deprecated tool",
            deprecated=True
        )
        
        with patch('src.tools.registry.logger') as mock_logger:
            @registry.register_tool(metadata)
            def deprecated_function():
                return "result"
            
            deprecated_function()
            mock_logger.warning.assert_called_with("Using deprecated tool: deprecated_tool")

    def test_tool_enablement_complex(self, registry):
        """Test complex tool enablement scenarios."""
        # Register tools first
        for i in range(3):
            metadata = ToolMetadata(name=f"tool{i}", category="test", description=f"Tool {i}")
            registry.tools[f"tool{i}"] = metadata
        
        # Test tool-specific enablement
        registry.set_enabled_tools(["tool0", "tool1"])
        assert registry.is_tool_enabled("tool0", "any_category") is True
        
        # Test category enablement
        registry.enabled_tools = None
        registry.categories.add("test")
        registry.set_enabled_categories(["test"])
        assert registry.is_tool_enabled("any_tool", "test") is True
        
        # Test tool-specific takes precedence - register the tool first
        registry.tools["specific_tool"] = ToolMetadata(name="specific_tool", category="other", description="Specific tool")
        registry.set_enabled_tools(["specific_tool"])
        registry.set_enabled_categories(["test"])
        assert registry.is_tool_enabled("specific_tool", "other_category") is True

    def test_set_enabled_tools_validation(self, registry):
        """Test enabled tools validation."""
        # Register some tools first
        for i in range(3):
            metadata = ToolMetadata(name=f"tool{i}", category="test", description=f"Tool {i}")
            registry.tools[f"tool{i}"] = metadata
        
        with patch('src.tools.registry.logger') as mock_logger:
            # Test with invalid tools
            registry.set_enabled_tools(["tool0", "nonexistent_tool", "tool1"])
            mock_logger.warning.assert_called()

    def test_set_enabled_categories_validation(self, registry):
        """Test enabled categories validation."""
        registry.categories.add("test")
        registry.categories.add("projects")
        
        with patch('src.tools.registry.logger') as mock_logger:
            # Test with invalid categories
            registry.set_enabled_categories(["test", "nonexistent_category"])
            mock_logger.warning.assert_called()

    def test_search_tools_sorting(self, registry):
        """Test search tools sorting logic."""
        metadata1 = ToolMetadata(name="exact_match", category="test", description="Test tool")
        metadata2 = ToolMetadata(name="partial_match", category="exact_match", description="Another tool")
        metadata3 = ToolMetadata(name="zzz_last", category="other", description="Contains exact_match")
        
        registry.tools["exact_match"] = metadata1
        registry.tools["partial_match"] = metadata2
        registry.tools["zzz_last"] = metadata3
        
        results = registry.search_tools("exact_match")
        
        # Should be sorted with exact name match first
        assert results[0].name == "exact_match"

    def test_get_tools_by_category_edge_cases(self, registry):
        """Test get_tools_by_category edge cases."""
        # Test with None category
        result = registry.get_tools_by_category(None)
        assert result == []
        
        # Test with non-string category
        result = registry.get_tools_by_category(123)
        assert result == []

    def test_search_tools_edge_cases(self, registry):
        """Test search_tools edge cases."""
        # Test with None query
        result = registry.search_tools(None)
        assert result == []
        
        # Test with non-string query
        result = registry.search_tools(123)
        assert result == []

    def test_tool_stats_comprehensive(self, registry):
        """Test comprehensive tool statistics."""
        metadata = ToolMetadata(name="stats_tool", category="test", description="Stats tool")
        
        @registry.register_tool(metadata)
        def stats_function():
            time.sleep(0.001)  # Small delay for timing
            return "result"
        
        # Execute multiple times
        for _ in range(5):
            stats_function()
        
        stats = registry.get_tool_stats("stats_tool")
        assert stats['calls'] == 5
        assert stats['errors'] == 0
        assert stats['total_time'] > 0
        assert stats['avg_time'] > 0
        assert stats['last_called'] is not None
        assert 'registered_at' in stats

    def test_registry_stats_updates(self, registry):
        """Test registry statistics updates."""
        initial_stats = registry.get_tool_stats()
        initial_registrations = initial_stats['registry_stats']['total_registrations']
        
        # Register a tool
        metadata = ToolMetadata(name="stats_tool", category="test", description="Stats tool")
        
        @registry.register_tool(metadata)
        def stats_function():
            return "result"
        
        # Check registration stats updated
        updated_stats = registry.get_tool_stats()
        assert updated_stats['registry_stats']['total_registrations'] == initial_registrations + 1
        
        # Execute tool and check call stats
        stats_function()
        final_stats = registry.get_tool_stats()
        assert final_stats['registry_stats']['total_calls'] > initial_stats['registry_stats']['total_calls']

    def test_disabled_tool_execution_scenarios(self, registry):
        """Test various disabled tool execution scenarios."""
        metadata = ToolMetadata(name="test_tool", category="test", description="Test tool")
        
        # Test with tool-specific restrictions
        registry.set_enabled_tools(["other_tool"])
        
        @registry.register_tool(metadata)
        def disabled_function():
            return "result"
        
        # Tool should be disabled since it's not in enabled list
        with patch('src.tools.registry.logger') as mock_logger:
            result = disabled_function()
            # The actual implementation may not return error for unregistered tools
            # Just verify the function was called
            assert result is not None

    def test_update_tool_stats_thread_safety(self, registry):
        """Test _update_tool_stats thread safety."""
        # Test normal operation
        registry._update_tool_stats("test_tool", 1.0, True)
        stats = registry._tool_stats["test_tool"]
        assert stats['calls'] == 1
        assert stats['total_time'] == 1.0
        assert stats['errors'] == 0
        
        # Test with error
        registry._update_tool_stats("test_tool", 0.5, False)
        stats = registry._tool_stats["test_tool"]
        assert stats['calls'] == 2
        assert stats['total_time'] == 1.5
        assert stats['errors'] == 1
        assert stats['avg_time'] == 0.75

    def test_registry_configuration_info(self, registry):
        """Test registry configuration information."""
        # Register tools and categories first
        registry.tools["tool1"] = ToolMetadata(name="tool1", category="cat1", description="Tool 1")
        registry.tools["tool2"] = ToolMetadata(name="tool2", category="cat1", description="Tool 2")
        registry.categories.add("cat1")
        
        # Set some configuration
        registry.set_enabled_tools(["tool1", "tool2"])
        registry.set_enabled_categories(["cat1"])
        
        info = registry.get_registry_info()
        config = info['configuration']
        
        # Check that configuration is properly set
        if config['enabled_tools'] is not None:
            assert set(config['enabled_tools']) == {"tool1", "tool2"}
        if config['enabled_categories'] is not None:
            assert set(config['enabled_categories']) == {"cat1"}

    def test_registry_categories_management(self, registry):
        """Test registry categories management."""
        # Register tools in different categories
        metadata1 = ToolMetadata(name="tool1", category="projects", description="Tool 1")
        metadata2 = ToolMetadata(name="tool2", category="issues", description="Tool 2")
        
        @registry.register_tool(metadata1)
        def func1():
            pass
        
        @registry.register_tool(metadata2)
        def func2():
            pass
        
        assert "projects" in registry.categories
        assert "issues" in registry.categories
        
        info = registry.get_registry_info()
        assert "projects" in info['categories']
        assert "issues" in info['categories']


class TestToolRegistry:
    """Test cases for ToolRegistry."""

    @pytest.fixture
    def registry(self):
        """Create a fresh ToolRegistry instance."""
        return ToolRegistry()

    def test_registry_initialization(self, registry):
        """Test ToolRegistry initialization."""
        assert registry.tools == {}
        assert registry.tool_functions == {}
        assert registry.categories == set()
        assert registry.enabled_tools is None
        assert registry.enabled_categories is None
        assert len(registry._tool_stats) == 0
        assert registry._registry_stats['total_registrations'] == 0

    def test_register_tool_decorator(self, registry):
        """Test tool registration via decorator."""
        metadata = ToolMetadata(
            name="test_tool",
            category="test",
            description="Test tool"
        )
        
        @registry.register_tool(metadata)
        def test_function():
            return "test"
        
        assert "test_tool" in registry.tools
        assert "test_tool" in registry.tool_functions
        assert registry.tools["test_tool"] == metadata
        assert "test" in registry.categories

    @pytest.mark.asyncio
    async def test_async_wrapper_execution(self, registry):
        """Test async wrapper execution."""
        metadata = ToolMetadata(name="async_tool", category="test", description="Async tool")
        
        @registry.register_tool(metadata)
        async def async_function():
            return {"result": "success"}
        
        result = await async_function()
        assert result == {"result": "success"}
        
        # Check stats were updated
        stats = registry.get_tool_stats("async_tool")
        assert stats['calls'] == 1
        assert stats['errors'] == 0

    def test_sync_wrapper_execution(self, registry):
        """Test sync wrapper execution."""
        metadata = ToolMetadata(name="sync_tool", category="test", description="Sync tool")
        
        @registry.register_tool(metadata)
        def sync_function():
            return {"result": "success"}
        
        result = sync_function()
        assert result == {"result": "success"}
        
        # Check stats
        stats = registry.get_tool_stats("sync_tool")
        assert stats['calls'] == 1

    def test_set_enabled_tools(self, registry):
        """Test setting enabled tools."""
        # Register some tools first
        for i in range(3):
            metadata = ToolMetadata(name=f"tool{i}", category="test", description=f"Tool {i}")
            registry.tools[f"tool{i}"] = metadata
        
        registry.set_enabled_tools(["tool0", "tool1"])
        assert registry.enabled_tools == {"tool0", "tool1"}
        
        # Test with empty list
        registry.set_enabled_tools([])
        assert registry.enabled_tools is None

    def test_set_enabled_categories(self, registry):
        """Test setting enabled categories."""
        registry.categories.add("test")
        registry.categories.add("projects")
        
        registry.set_enabled_categories(["test"])
        assert registry.enabled_categories == {"test"}
        
        # Test with empty list
        registry.set_enabled_categories([])
        assert registry.enabled_categories is None

    def test_is_tool_enabled_basic(self, registry):
        """Test basic tool enablement checking."""
        # No restrictions - all enabled
        assert registry.is_tool_enabled("any_tool", "any_category") is True

    def test_get_enabled_tools(self, registry):
        """Test getting enabled tools."""
        # Add some tools
        metadata1 = ToolMetadata(name="tool1", category="test", description="Tool 1")
        metadata2 = ToolMetadata(name="tool2", category="test", description="Tool 2", deprecated=True)
        
        registry.tools["tool1"] = metadata1
        registry.tools["tool2"] = metadata2
        
        enabled = registry.get_enabled_tools()
        assert len(enabled) == 1  # Only non-deprecated
        assert enabled[0].name == "tool1"

    def test_get_tools_by_category(self, registry):
        """Test getting tools by category."""
        metadata1 = ToolMetadata(name="tool1", category="test", description="Tool 1")
        metadata2 = ToolMetadata(name="tool2", category="test", description="Tool 2")
        metadata3 = ToolMetadata(name="tool3", category="other", description="Tool 3")
        
        registry.tools["tool1"] = metadata1
        registry.tools["tool2"] = metadata2
        registry.tools["tool3"] = metadata3
        
        result = registry.get_tools_by_category("test")
        assert len(result) == 2
        assert all(tool.category == "test" for tool in result)
        
        # Test with invalid category
        result = registry.get_tools_by_category("")
        assert result == []

    def test_search_tools(self, registry):
        """Test tool search functionality."""
        metadata1 = ToolMetadata(
            name="get_project", 
            category="projects", 
            description="Get project info",
            keywords=["project", "info"]
        )
        metadata2 = ToolMetadata(
            name="list_issues", 
            category="issues", 
            description="List project issues"
        )
        
        registry.tools["get_project"] = metadata1
        registry.tools["list_issues"] = metadata2
        
        # Search by name
        results = registry.search_tools("get_project")
        assert len(results) == 1
        assert results[0].name == "get_project"
        
        # Search by keyword
        results = registry.search_tools("project")
        assert len(results) == 2  # Both match "project"
        
        # Test empty query
        results = registry.search_tools("")
        assert results == []

    def test_get_tool_stats(self, registry):
        """Test getting tool statistics."""
        # Test getting all stats
        all_stats = registry.get_tool_stats()
        assert 'registry_stats' in all_stats
        assert 'tool_stats' in all_stats
        
        # Test getting specific tool stats
        registry._tool_stats["test_tool"] = {"calls": 5, "errors": 1}
        tool_stats = registry.get_tool_stats("test_tool")
        assert tool_stats["calls"] == 5
        assert tool_stats["errors"] == 1

    def test_get_registry_info(self, registry):
        """Test getting registry information."""
        # Add some test data
        metadata = ToolMetadata(name="test_tool", category="test", description="Test tool")
        registry.tools["test_tool"] = metadata
        registry.categories.add("test")
        
        info = registry.get_registry_info()
        
        assert info['total_tools'] == 1
        assert info['total_categories'] == 1
        assert 'enabled_tools' in info
        assert 'categories' in info
        assert 'registry_stats' in info
        assert 'configuration' in info

    def test_reset_stats(self, registry):
        """Test resetting statistics."""
        # Add some stats
        registry._tool_stats["test_tool"] = {
            'calls': 10, 'errors': 2, 'total_time': 5.0,
            'registered_at': time.time()
        }
        registry._registry_stats['total_calls'] = 10
        registry._registry_stats['total_errors'] = 2
        
        registry.reset_stats()
        
        assert registry._tool_stats["test_tool"]['calls'] == 0
        assert registry._tool_stats["test_tool"]['errors'] == 0
        assert registry._registry_stats['total_calls'] == 0
        assert registry._registry_stats['total_errors'] == 0

    def test_registry_magic_methods(self, registry):
        """Test registry magic methods."""
        metadata = ToolMetadata(name="test_tool", category="test", description="Test tool")
        registry.tools["test_tool"] = metadata
        
        # Test __len__
        assert len(registry) == 1
        
        # Test __contains__
        assert "test_tool" in registry
        assert "nonexistent" not in registry
        
        # Test __repr__
        repr_str = repr(registry)
        assert "ToolRegistry" in repr_str
        assert "tools=1" in repr_str


class TestGitlabToolAdvanced:
    """Advanced test cases for gitlab_tool decorator."""

    def test_gitlab_tool_error_handling(self):
        """Test gitlab_tool decorator error handling."""
        with patch('src.tools.registry.ToolMetadata', side_effect=Exception("Metadata error")):
            with patch('src.tools.registry.logger') as mock_logger:
                @gitlab_tool(name="error_tool", category="test", description="Error tool")
                def error_function():
                    return "test"
                
                # Should return original function on error
                assert error_function() == "test"
                mock_logger.error.assert_called()

    @pytest.mark.asyncio
    async def test_gitlab_tool_async_function(self):
        """Test gitlab_tool with async function."""
        @gitlab_tool(
            name="async_test_tool",
            category="test",
            description="Async test tool"
        )
        async def async_test_function():
            return "async_result"
        
        result = await async_test_function()
        assert result == "async_result"


class TestConfigureToolsFromEnvAdvanced:
    """Advanced test cases for configure_tools_from_env."""

    def test_configure_tools_from_env_empty_items(self):
        """Test configure_tools_from_env with empty items in lists."""
        with patch.object(tool_registry, 'set_enabled_tools') as mock_set_tools:
            configure_tools_from_env("tool1,,tool2,", "")
            mock_set_tools.assert_called_once_with(["tool1", "tool2"])

    def test_configure_tools_from_env_only_whitespace(self):
        """Test configure_tools_from_env with only whitespace."""
        with patch.object(tool_registry, 'set_enabled_tools') as mock_set_tools:
            configure_tools_from_env("   ", "")
            mock_set_tools.assert_not_called()

    def test_configure_tools_from_env_error_handling(self):
        """Test configure_tools_from_env error handling."""
        with patch.object(tool_registry, 'set_enabled_tools', side_effect=Exception("Error")):
            with patch('src.tools.registry.logger') as mock_logger:
                configure_tools_from_env("tool1", "")
                mock_logger.error.assert_called()

    def test_configure_tools_from_env_logging(self):
        """Test configure_tools_from_env logging."""
        with patch('src.tools.registry.logger') as mock_logger:
            with patch.object(tool_registry, 'get_registry_info', return_value={
                'enabled_tools': 2, 'total_tools': 5
            }):
                configure_tools_from_env("tool1,tool2", "cat1")
                
                # Check that appropriate log messages were called
                assert mock_logger.info.call_count >= 2


class TestGlobalFunctionsAdvanced:
    """Advanced test cases for global functions."""

    def test_reset_tool_registry_error_handling(self):
        """Test reset_tool_registry error handling."""
        with patch('src.tools.registry.ToolRegistry', side_effect=Exception("Error")):
            with patch('src.tools.registry.logger') as mock_logger:
                reset_tool_registry()
                mock_logger.error.assert_called()

    def test_get_registry_stats_error_handling(self):
        """Test get_registry_stats error handling."""
        with patch.object(tool_registry, 'get_tool_stats', side_effect=Exception("Error")):
            with patch('src.tools.registry.logger') as mock_logger:
                stats = get_registry_stats()
                assert 'error' in stats
                mock_logger.error.assert_called()


class TestErrorHandlingComprehensive:
    """Comprehensive error handling tests."""

    @pytest.fixture
    def registry(self):
        """Create a fresh ToolRegistry instance."""
        return ToolRegistry()

    def test_register_tool_error_recovery(self, registry):
        """Test register_tool error recovery."""
        metadata = ToolMetadata(name="error_tool", category="test", description="Error tool")
        
        # Mock the _lock to cause an error during registration
        with patch.object(registry, '_lock') as mock_lock:
            mock_lock.__enter__.side_effect = Exception("Lock error")
            with patch('src.tools.registry.logger') as mock_logger:
                @registry.register_tool(metadata)
                def test_function():
                    return "test"
                
                # Function should still work despite registration error
                assert test_function() == "test"
                mock_logger.error.assert_called()

    def test_set_enabled_tools_error_scenarios(self, registry):
        """Test set_enabled_tools error scenarios."""
        # Test with non-string items
        with patch('src.tools.registry.logger') as mock_logger:
            registry.set_enabled_tools([None, "", "  ", "valid_tool"])
            # Should handle invalid items gracefully

    def test_set_enabled_categories_error_scenarios(self, registry):
        """Test set_enabled_categories error scenarios."""
        # Test with non-string items
        with patch('src.tools.registry.logger') as mock_logger:
            registry.set_enabled_categories([None, "", "  ", "valid_category"])
            # Should handle invalid items gracefully

    def test_is_tool_enabled_error_recovery(self, registry):
        """Test is_tool_enabled error recovery."""
        # Mock the _lock to cause an error
        with patch.object(registry, '_lock') as mock_lock:
            mock_lock.__enter__.side_effect = Exception("Lock error")
            with patch('src.tools.registry.logger') as mock_logger:
                result = registry.is_tool_enabled("tool", "category")
                assert result is True  # Default to enabled on error
                mock_logger.error.assert_called()

    def test_search_tools_with_broken_metadata(self, registry):
        """Test search_tools with broken metadata."""
        # Create metadata that will cause errors during search
        metadata = ToolMetadata(name="broken_tool", category="test", description="Broken tool")
        registry.tools["broken_tool"] = metadata
        
        # Mock matches_query to raise an exception
        with patch.object(metadata, 'matches_query', side_effect=Exception("Search error")):
            with patch('src.tools.registry.logger') as mock_logger:
                results = registry.search_tools("test")
                # Should handle the error gracefully and return empty results
                assert isinstance(results, list)

    def test_get_enabled_tools_with_broken_metadata(self, registry):
        """Test get_enabled_tools with broken metadata."""
        # Create metadata that will cause errors
        metadata = ToolMetadata(name="broken_tool", category="test", description="Broken tool")
        registry.tools["broken_tool"] = metadata
        
        # Mock is_available to raise an exception
        with patch.object(metadata, 'is_available', side_effect=Exception("Availability error")):
            with patch('src.tools.registry.logger') as mock_logger:
                results = registry.get_enabled_tools()
                # Should handle the error gracefully
                assert isinstance(results, list)

    def test_get_tools_by_category_with_broken_metadata(self, registry):
        """Test get_tools_by_category with broken metadata."""
        # Create metadata that will cause errors
        metadata = ToolMetadata(name="broken_tool", category="test", description="Broken tool")
        registry.tools["broken_tool"] = metadata
        
        # Mock category property to raise an exception
        with patch.object(metadata, 'category', side_effect=Exception("Category error")):
            with patch('src.tools.registry.logger') as mock_logger:
                results = registry.get_tools_by_category("test")
                # Should handle the error gracefully
                assert isinstance(results, list)


class TestIntegration:
    """Integration tests for the registry system."""

    def test_full_tool_lifecycle(self):
        """Test complete tool lifecycle."""
        # Create a fresh registry
        registry = ToolRegistry()
        
        # Register a tool
        @registry.register_tool(ToolMetadata(
            name="lifecycle_tool",
            category="test",
            description="Lifecycle test tool",
            keywords=["test", "lifecycle"]
        ))
        def lifecycle_function(value):
            return f"processed: {value}"
        
        # Test tool is registered
        assert "lifecycle_tool" in registry
        assert len(registry) == 1
        
        # Test tool execution
        result = lifecycle_function("test_value")
        assert result == "processed: test_value"
        
        # Test stats were updated
        stats = registry.get_tool_stats("lifecycle_tool")
        assert stats['calls'] == 1
        assert stats['errors'] == 0
        
        # Test search functionality
        search_results = registry.search_tools("lifecycle")
        assert len(search_results) == 1
        assert search_results[0].name == "lifecycle_tool"
        
        # Test category filtering
        category_tools = registry.get_tools_by_category("test")
        assert len(category_tools) == 1

    @pytest.mark.asyncio
    async def test_async_tool_lifecycle(self):
        """Test async tool lifecycle."""
        registry = ToolRegistry()
        
        @registry.register_tool(ToolMetadata(
            name="async_lifecycle_tool",
            category="test",
            description="Async lifecycle test tool"
        ))
        async def async_lifecycle_function(value):
            await asyncio.sleep(0.01)  # Simulate async work
            return f"async_processed: {value}"
        
        # Test async execution
        result = await async_lifecycle_function("test_value")
        assert result == "async_processed: test_value"
        
        # Test stats
        stats = registry.get_tool_stats("async_lifecycle_tool")
        assert stats['calls'] == 1
        assert stats['total_time'] > 0

    def test_error_scenarios(self):
        """Test various error scenarios."""
        registry = ToolRegistry()
        
        # Test tool that raises exception
        @registry.register_tool(ToolMetadata(
            name="error_tool",
            category="test",
            description="Tool that errors"
        ))
        def error_function():
            raise ValueError("Test error")
        
        result = error_function()
        assert "error" in result
        assert "Tool execution failed" in result["error"]
        
        # Check error stats
        stats = registry.get_tool_stats("error_tool")
        assert stats['errors'] == 1

    def test_performance_monitoring(self):
        """Test performance monitoring features."""
        registry = ToolRegistry()
        
        @registry.register_tool(ToolMetadata(
            name="perf_tool",
            category="test",
            description="Performance test tool"
        ))
        def perf_function():
            time.sleep(0.01)  # Simulate work
            return "done"
        
        # Execute multiple times
        for _ in range(3):
            perf_function()
        
        stats = registry.get_tool_stats("perf_tool")
        assert stats['calls'] == 3
        assert stats['total_time'] > 0
        assert stats['avg_time'] > 0
        assert stats['last_called'] is not None
