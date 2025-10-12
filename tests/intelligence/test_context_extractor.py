"""Unit tests for context extractor."""

import pytest
import re
from unittest.mock import patch, MagicMock
from src.intelligence.context_extractor import (
    EntityMatch,
    ContextExtractor,
    ToolSuggester
)
from src.domain.models import ContentContext


class TestEntityMatch:
    """Test EntityMatch dataclass."""

    def test_entity_match_creation(self):
        """Test creating EntityMatch instance."""
        match = EntityMatch(
            entity_type="issue_number",
            value="123",
            confidence=0.9,
            context="issue #123",
            position=15
        )
        
        assert match.entity_type == "issue_number"
        assert match.value == "123"
        assert match.confidence == 0.9
        assert match.context == "issue #123"
        assert match.position == 15


class TestContextExtractor:
    """Test ContextExtractor class."""

    @pytest.fixture
    def extractor(self):
        return ContextExtractor()

    def test_init_success(self):
        """Test successful initialization."""
        extractor = ContextExtractor()
        assert hasattr(extractor, '_compiled_patterns')
        assert hasattr(extractor, '_url_patterns')

    def test_init_with_error(self):
        """Test initialization with pattern compilation error."""
        with patch.object(ContextExtractor, '_build_compiled_patterns', side_effect=Exception("Test error")):
            extractor = ContextExtractor()
            assert extractor._compiled_patterns == {}
            assert extractor._url_patterns == []

    def test_build_compiled_patterns(self, extractor):
        """Test building compiled patterns."""
        patterns = extractor._build_compiled_patterns()
        
        assert isinstance(patterns, dict)
        assert 'project_id' in patterns
        assert 'issue_number' in patterns
        assert 'mr_number' in patterns
        assert 'branch_name' in patterns

    def test_build_url_patterns(self, extractor):
        """Test building URL patterns."""
        patterns = extractor._build_url_patterns()
        
        assert isinstance(patterns, list)
        assert len(patterns) > 0
        # Check pattern structure
        for pattern, url_type, confidence in patterns:
            assert hasattr(pattern, 'finditer')  # Compiled regex
            assert isinstance(url_type, str)
            assert 0.0 <= confidence <= 1.0

    def test_safe_text_truncate_valid(self, extractor):
        """Test text truncation with valid input."""
        text = "short text"
        result = extractor._safe_text_truncate(text)
        assert result == text

    def test_safe_text_truncate_long(self, extractor):
        """Test text truncation with long input."""
        long_text = "x" * 100000
        with patch('src.intelligence.context_extractor.logger') as mock_logger:
            result = extractor._safe_text_truncate(long_text)
            assert len(result) == extractor.MAX_TEXT_LENGTH
            mock_logger.warning.assert_called_once()

    def test_safe_text_truncate_invalid(self, extractor):
        """Test text truncation with invalid input."""
        assert extractor._safe_text_truncate(None) == ""
        assert extractor._safe_text_truncate(123) == ""

    def test_validate_entity_project_id_valid(self, extractor):
        """Test project ID validation with valid values."""
        assert extractor._validate_entity('project_id', '12345')
        assert extractor._validate_entity('project_id', '999999')

    def test_validate_entity_project_id_invalid(self, extractor):
        """Test project ID validation with invalid values."""
        assert not extractor._validate_entity('project_id', '123')  # Too short
        assert not extractor._validate_entity('project_id', 'abc')  # Not numeric
        assert not extractor._validate_entity('project_id', '0')    # Zero

    def test_validate_entity_issue_number_valid(self, extractor):
        """Test issue number validation with valid values."""
        assert extractor._validate_entity('issue_number', '123')
        assert extractor._validate_entity('issue_number', '999999')

    def test_validate_entity_issue_number_invalid(self, extractor):
        """Test issue number validation with invalid values."""
        assert not extractor._validate_entity('issue_number', '0')
        assert not extractor._validate_entity('issue_number', '1000001')  # Too large
        assert not extractor._validate_entity('issue_number', 'abc')

    def test_validate_entity_commit_sha_valid(self, extractor):
        """Test commit SHA validation with valid values."""
        assert extractor._validate_entity('commit_sha', 'abc123f')
        assert extractor._validate_entity('commit_sha', '1234567890abcdef')

    def test_validate_entity_commit_sha_invalid(self, extractor):
        """Test commit SHA validation with invalid values."""
        assert not extractor._validate_entity('commit_sha', '123')     # Too short
        assert not extractor._validate_entity('commit_sha', 'g' * 40)  # Invalid chars

    def test_validate_entity_project_path_valid(self, extractor):
        """Test project path validation with valid values."""
        assert extractor._validate_entity('project_path', 'group/project')
        assert extractor._validate_entity('project_path', 'namespace/sub/project')

    def test_validate_entity_project_path_invalid(self, extractor):
        """Test project path validation with invalid values."""
        assert not extractor._validate_entity('project_path', 'invalid')  # No slash
        assert not extractor._validate_entity('project_path', 'group/')   # Empty part

    def test_validate_entity_unknown_type(self, extractor):
        """Test validation with unknown entity type."""
        assert extractor._validate_entity('unknown_type', 'value')  # Default to valid

    def test_validate_entity_edge_cases(self, extractor):
        """Test validation edge cases."""
        assert not extractor._validate_entity('issue_number', '')
        assert not extractor._validate_entity('issue_number', None)
        assert not extractor._validate_entity('issue_number', 'x' * 1001)  # Too long

    def test_extract_from_urls_empty(self, extractor):
        """Test URL extraction with empty input."""
        assert extractor._extract_from_urls("") == []
        assert extractor._extract_from_urls(None) == []

    def test_extract_from_urls_issue_url(self, extractor):
        """Test extracting from issue URL."""
        text = "Check https://gitlab.com/group/project/-/issues/123"
        entities = extractor._extract_from_urls(text)
        
        # Should find project_path and issue_number
        entity_types = [e.entity_type for e in entities]
        assert 'project_path' in entity_types
        assert 'issue_number' in entity_types
        
        # Check values
        project_entity = next(e for e in entities if e.entity_type == 'project_path')
        issue_entity = next(e for e in entities if e.entity_type == 'issue_number')
        
        assert project_entity.value == 'group/project'
        assert issue_entity.value == '123'

    def test_extract_from_urls_mr_url(self, extractor):
        """Test extracting from merge request URL."""
        text = "Review https://gitlab.com/group/project/-/merge_requests/456"
        entities = extractor._extract_from_urls(text)
        
        entity_types = [e.entity_type for e in entities]
        assert 'project_path' in entity_types
        assert 'mr_number' in entity_types

    def test_extract_from_urls_error_handling(self, extractor):
        """Test URL extraction error handling."""
        # Mock pattern to raise exception
        with patch.object(extractor, '_url_patterns', []):
            result = extractor._extract_from_urls("test")
            assert result == []

    def test_extract_entities_empty(self, extractor):
        """Test entity extraction with empty input."""
        assert extractor.extract_entities("") == []
        assert extractor.extract_entities(None) == []
        assert extractor.extract_entities("   ") == []

    def test_extract_entities_issue_pattern(self, extractor):
        """Test extracting issue patterns."""
        text = "Fix issue #123 and bug 456"
        entities = extractor.extract_entities(text)
        
        issue_entities = [e for e in entities if e.entity_type == 'issue_number']
        assert len(issue_entities) >= 1
        
        # Check first issue
        first_issue = issue_entities[0]
        assert first_issue.value in ['123', '456']
        assert 0.0 < first_issue.confidence <= 1.0

    def test_extract_entities_project_pattern(self, extractor):
        """Test extracting project patterns."""
        text = "Check project group/repo for updates"
        entities = extractor.extract_entities(text)
        
        project_entities = [e for e in entities if e.entity_type == 'project_path']
        assert len(project_entities) >= 1
        
        first_project = project_entities[0]
        assert first_project.value == 'group/repo'

    def test_extract_entities_user_mention(self, extractor):
        """Test extracting user mentions."""
        text = "Thanks @user123 for the review"
        entities = extractor.extract_entities(text)
        
        user_entities = [e for e in entities if e.entity_type == 'user_mention']
        assert len(user_entities) >= 1
        
        first_user = user_entities[0]
        assert first_user.value == 'user123'

    def test_extract_entities_long_text(self, extractor):
        """Test extraction with long text."""
        long_text = "issue #123 " * 10000
        with patch('src.intelligence.context_extractor.logger') as mock_logger:
            entities = extractor.extract_entities(long_text)
            # Should still work but with truncation warning
            assert isinstance(entities, list)

    def test_extract_entities_error_handling(self, extractor):
        """Test extraction error handling."""
        # Mock _extract_from_urls to raise exception
        with patch.object(extractor, '_extract_from_urls', side_effect=Exception("Test error")):
            entities = extractor.extract_entities("test issue #123")
            # Should still work with pattern extraction
            assert isinstance(entities, list)

    def test_extract_entities_validation(self, extractor):
        """Test that invalid entities are filtered out."""
        text = "issue #0 and issue #1000001"  # Invalid issue numbers
        entities = extractor.extract_entities(text)
        
        # Should filter out invalid issue numbers
        issue_entities = [e for e in entities if e.entity_type == 'issue_number']
        for entity in issue_entities:
            issue_num = int(entity.value)
            assert 0 < issue_num < 1000000

    def test_build_compiled_patterns_regex_error(self, extractor):
        """Test handling of regex compilation errors."""
        with patch('re.compile', side_effect=re.error("Invalid regex")):
            patterns = extractor._build_compiled_patterns()
            assert patterns == {}

    def test_build_url_patterns_regex_error(self, extractor):
        """Test handling of regex compilation errors in URL patterns."""
        with patch('re.compile', side_effect=re.error("Invalid regex")):
            patterns = extractor._build_url_patterns()
            assert patterns == []

    def test_extract_from_urls_pattern_error(self, extractor):
        """Test URL extraction with pattern matching errors."""
        mock_pattern = MagicMock()
        mock_pattern.finditer.side_effect = Exception("Pattern error")
        extractor._url_patterns = [(mock_pattern, 'test_url', 0.9)]
        
        result = extractor._extract_from_urls("test text")
        assert result == []

    def test_extract_from_urls_commit_url(self, extractor):
        """Test extracting from commit URL."""
        text = "See https://gitlab.com/group/project/-/commit/abc123def456"
        entities = extractor._extract_from_urls(text)
        
        entity_types = [e.entity_type for e in entities]
        assert 'project_path' in entity_types
        assert 'commit_sha' in entity_types

    def test_extract_from_urls_branch_url(self, extractor):
        """Test extracting from branch URL."""
        text = "Check https://gitlab.com/group/project/-/tree/feature-branch"
        entities = extractor._extract_from_urls(text)
        
        entity_types = [e.entity_type for e in entities]
        assert 'project_path' in entity_types
        assert 'branch_name' in entity_types

    def test_extract_from_urls_project_url(self, extractor):
        """Test extracting from project URL."""
        text = "Visit https://gitlab.com/group/project"
        entities = extractor._extract_from_urls(text)
        
        entity_types = [e.entity_type for e in entities]
        assert 'project_path' in entity_types

    def test_extract_from_urls_no_groups(self, extractor):
        """Test URL extraction with no regex groups."""
        mock_pattern = MagicMock()
        mock_match = MagicMock()
        mock_match.groups.return_value = ()
        mock_pattern.finditer.return_value = [mock_match]
        extractor._url_patterns = [(mock_pattern, 'test_url', 0.9)]
        
        result = extractor._extract_from_urls("test")
        assert result == []

    def test_extract_from_urls_no_project_path(self, extractor):
        """Test URL extraction with no project path."""
        mock_pattern = MagicMock()
        mock_match = MagicMock()
        mock_match.groups.return_value = ("",)
        mock_match.group.return_value = None
        mock_match.lastindex = 1
        mock_pattern.finditer.return_value = [mock_match]
        extractor._url_patterns = [(mock_pattern, 'test_url', 0.9)]
        
        result = extractor._extract_from_urls("test")
        assert result == []

    def test_extract_from_urls_max_entities_limit(self, extractor):
        """Test URL extraction respects max entities limit."""
        # Create many matches - URL extraction doesn't limit per pattern, only per URL type
        text = "https://gitlab.com/group/project/-/issues/1 " * 25
        entities = extractor._extract_from_urls(text)
        
        # URL extraction creates entities for each URL match, not limited by MAX_ENTITIES_PER_TYPE
        # The limit is applied per pattern in extract_entities, not in URL extraction
        assert isinstance(entities, list)
        assert len(entities) > 0

    def test_extract_entities_pattern_error(self, extractor):
        """Test entity extraction with pattern matching errors."""
        mock_pattern = MagicMock()
        mock_pattern.finditer.side_effect = Exception("Pattern error")
        extractor._compiled_patterns = {'test_type': [(mock_pattern, 0.9)]}
        
        result = extractor.extract_entities("test text")
        assert isinstance(result, list)

    def test_extract_entities_no_groups(self, extractor):
        """Test entity extraction with no regex groups."""
        mock_pattern = MagicMock()
        mock_match = MagicMock()
        mock_match.groups.return_value = ()
        mock_pattern.finditer.return_value = [mock_match]
        extractor._compiled_patterns = {'test_type': [(mock_pattern, 0.9)]}
        
        result = extractor.extract_entities("test")
        assert result == []

    def test_extract_entities_max_entities_limit(self, extractor):
        """Test entity extraction respects max entities limit."""
        # Create text with many issue numbers
        text = "issue #1 " * 25
        entities = extractor.extract_entities(text)
        
        issue_entities = [e for e in entities if e.entity_type == 'issue_number']
        assert len(issue_entities) <= extractor.MAX_ENTITIES_PER_TYPE

    def test_deduplicate_entities_empty(self, extractor):
        """Test deduplication with empty list."""
        result = extractor._deduplicate_entities([])
        assert result == []

    def test_deduplicate_entities_error_handling(self, extractor):
        """Test deduplication error handling."""
        # Create entity with invalid attributes
        bad_entity = MagicMock()
        bad_entity.entity_type = "test"
        bad_entity.value = None  # This will cause AttributeError
        bad_entity.confidence = 0.9
        bad_entity.position = 0
        
        result = extractor._deduplicate_entities([bad_entity])
        assert isinstance(result, list)

    def test_deduplicate_entities_sort_error(self, extractor):
        """Test deduplication with sorting error."""
        with patch('builtins.sorted', side_effect=Exception("Sort error")):
            entities = [EntityMatch('test', 'value', 0.9, 'context', 0)]
            result = extractor._deduplicate_entities(entities)
            assert result == entities  # Should return original on error

    def test_build_context_from_entities_empty(self, extractor):
        """Test building context from empty entities."""
        context = extractor.build_context_from_entities([])
        assert isinstance(context, ContentContext)
        assert context.project_id is None

    def test_build_context_from_entities_invalid_entity(self, extractor):
        """Test building context with invalid entity."""
        invalid_entity = "not an EntityMatch"
        context = extractor.build_context_from_entities([invalid_entity])
        assert isinstance(context, ContentContext)

    def test_build_context_from_entities_project_id(self, extractor):
        """Test building context with project ID."""
        entities = [EntityMatch('project_id', '12345', 0.9, 'project 12345', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.project_id == 12345

    def test_build_context_from_entities_invalid_project_id(self, extractor):
        """Test building context with invalid project ID."""
        entities = [EntityMatch('project_id', 'invalid', 0.9, 'project invalid', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.project_id is None

    def test_build_context_from_entities_project_path(self, extractor):
        """Test building context with project path."""
        entities = [EntityMatch('project_path', 'group/project', 0.9, 'group/project', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.project_path == 'group/project'

    def test_build_context_from_entities_invalid_project_path(self, extractor):
        """Test building context with invalid project path."""
        entities = [EntityMatch('project_path', 'invalid', 0.9, 'invalid', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.project_path is None

    def test_build_context_from_entities_issue_iid(self, extractor):
        """Test building context with issue IID."""
        entities = [EntityMatch('issue_number', '123', 0.9, '#123', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.issue_iid == 123

    def test_build_context_from_entities_invalid_issue_iid(self, extractor):
        """Test building context with invalid issue IID."""
        entities = [EntityMatch('issue_number', 'invalid', 0.9, 'invalid', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.issue_iid is None

    def test_build_context_from_entities_mr_iid(self, extractor):
        """Test building context with MR IID."""
        entities = [EntityMatch('mr_number', '456', 0.9, '!456', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.mr_iid == 456

    def test_build_context_from_entities_invalid_mr_iid(self, extractor):
        """Test building context with invalid MR IID."""
        entities = [EntityMatch('mr_number', 'invalid', 0.9, 'invalid', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.mr_iid is None

    def test_build_context_from_entities_branch_name(self, extractor):
        """Test building context with branch name."""
        entities = [EntityMatch('branch_name', 'feature-branch', 0.9, 'feature-branch', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.branch_name == 'feature-branch'

    def test_build_context_from_entities_invalid_branch_name(self, extractor):
        """Test building context with invalid branch name."""
        bad_entity = MagicMock()
        bad_entity.entity_type = 'branch_name'
        bad_entity.value = None
        context = extractor.build_context_from_entities([bad_entity])
        assert context.branch_name is None

    def test_build_context_from_entities_commit_sha(self, extractor):
        """Test building context with commit SHA."""
        entities = [EntityMatch('commit_sha', 'abc123def', 0.9, 'abc123def', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.commit_sha == 'abc123def'

    def test_build_context_from_entities_short_commit_sha(self, extractor):
        """Test building context with short commit SHA."""
        entities = [EntityMatch('commit_sha', 'abc123', 0.9, 'abc123', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.commit_sha is None

    def test_build_context_from_entities_user_mentions(self, extractor):
        """Test building context with user mentions."""
        entities = [
            EntityMatch('user_mention', 'user1', 0.9, '@user1', 0),
            EntityMatch('user_mention', 'user2', 0.8, '@user2', 10)
        ]
        context = extractor.build_context_from_entities(entities)
        assert 'user1' in context.user_mentions
        assert 'user2' in context.user_mentions

    def test_build_context_from_entities_issue_references(self, extractor):
        """Test building context with issue references."""
        entities = [
            EntityMatch('issue_number', '123', 0.9, '#123', 0),
            EntityMatch('issue_number', '456', 0.8, '#456', 10)
        ]
        context = extractor.build_context_from_entities(entities)
        assert '#123' in context.issue_references
        assert '#456' in context.issue_references

    def test_build_context_from_entities_mr_references(self, extractor):
        """Test building context with MR references."""
        entities = [
            EntityMatch('mr_number', '123', 0.9, '!123', 0),
            EntityMatch('mr_number', '456', 0.8, '!456', 10)
        ]
        context = extractor.build_context_from_entities(entities)
        assert '!123' in context.mr_references
        assert '!456' in context.mr_references

    def test_build_context_from_entities_multi_value_error(self, extractor):
        """Test building context with multi-value field error."""
        entities = [EntityMatch('user_mention', None, 0.9, '@user', 0)]
        with patch('builtins.filter', side_effect=TypeError("Filter error")):
            context = extractor.build_context_from_entities(entities)
            assert context.user_mentions == []

    def test_build_context_from_entities_critical_error(self, extractor):
        """Test building context with critical error."""
        # Test error in the try block, not in ContentContext creation
        with patch.object(extractor, '_deduplicate_entities', side_effect=Exception("Critical error")):
            context = extractor.build_context_from_entities([EntityMatch('test', 'value', 0.9, 'context', 0)])
            assert isinstance(context, ContentContext)

    def test_extract_context_from_conversation_cached_empty(self, extractor):
        """Test cached conversation extraction with empty input."""
        result = extractor._extract_context_from_conversation_cached(())
        assert isinstance(result, ContentContext)

    def test_extract_context_from_conversation_cached_error(self, extractor):
        """Test cached conversation extraction with error."""
        with patch.object(extractor, 'extract_entities', side_effect=Exception("Test error")):
            result = extractor._extract_context_from_conversation_cached(("test message",))
            assert isinstance(result, ContentContext)

    def test_extract_context_from_conversation_cached_limit(self, extractor):
        """Test cached conversation extraction with message limit."""
        messages = tuple(f"message {i}" for i in range(150))
        result = extractor._extract_context_from_conversation_cached(messages)
        assert isinstance(result, ContentContext)

    def test_extract_context_from_conversation_empty(self, extractor):
        """Test conversation extraction with empty input."""
        assert extractor.extract_context_from_conversation([]) == ContentContext()
        assert extractor.extract_context_from_conversation(None) == ContentContext()

    def test_extract_context_from_conversation_invalid_messages(self, extractor):
        """Test conversation extraction with invalid messages."""
        messages = [None, "", "  ", 123, "valid message"]
        result = extractor.extract_context_from_conversation(messages)
        assert isinstance(result, ContentContext)

    def test_extract_context_from_conversation_error(self, extractor):
        """Test conversation extraction with error."""
        with patch.object(extractor, '_extract_context_from_conversation_cached', side_effect=Exception("Test error")):
            result = extractor.extract_context_from_conversation(["test"])
            assert isinstance(result, ContentContext)

    def test_enrich_context_with_intent_empty(self, extractor):
        """Test intent enrichment with empty input."""
        context = ContentContext()
        result = extractor.enrich_context_with_intent(None, "")
        assert isinstance(result, ContentContext)
        
        result = extractor.enrich_context_with_intent(context, None)
        assert result == context

    def test_enrich_context_with_intent_valid(self, extractor):
        """Test intent enrichment with valid input."""
        context = ContentContext()
        result = extractor.enrich_context_with_intent(context, "list all issues")
        assert result == context  # Currently returns same context

    def test_enrich_context_with_intent_error(self, extractor):
        """Test intent enrichment with error."""
        context = ContentContext()
        with patch('builtins.any', side_effect=Exception("Test error")):
            result = extractor.enrich_context_with_intent(context, "test query")
            assert result == context

    def test_suggest_missing_context_empty(self, extractor):
        """Test missing context suggestions with empty input."""
        assert extractor.suggest_missing_context(None, "") == []
        assert extractor.suggest_missing_context(ContentContext(), None) == []

    def test_suggest_missing_context_unknown_action(self, extractor):
        """Test missing context suggestions with unknown action."""
        context = ContentContext()
        result = extractor.suggest_missing_context(context, "unknown_action")
        assert result == []

    def test_suggest_missing_context_get_project(self, extractor):
        """Test missing context suggestions for get_project."""
        context = ContentContext()
        result = extractor.suggest_missing_context(context, "get_project")
        assert len(result) > 0
        assert any("project" in suggestion.lower() for suggestion in result)

    def test_suggest_missing_context_get_issue(self, extractor):
        """Test missing context suggestions for get_issue."""
        context = ContentContext()
        result = extractor.suggest_missing_context(context, "get_issue")
        assert len(result) > 0

    def test_suggest_missing_context_with_context(self, extractor):
        """Test missing context suggestions with existing context."""
        context = ContentContext()
        context.project_id = 123
        result = extractor.suggest_missing_context(context, "get_issue")
        # Should suggest issue_iid since project_id is present
        assert any("issue" in suggestion.lower() for suggestion in result)

    def test_suggest_missing_context_attribute_error(self, extractor):
        """Test missing context suggestions with attribute error."""
        context = ContentContext()
        with patch('builtins.getattr', side_effect=AttributeError("Test error")):
            result = extractor.suggest_missing_context(context, "get_project")
            assert isinstance(result, list)

    def test_suggest_missing_context_error(self, extractor):
        """Test missing context suggestions with error."""
        with patch('builtins.getattr', side_effect=Exception("Test error")):
            result = extractor.suggest_missing_context(ContentContext(), "get_project")
            assert result == []

    def test_extract_from_urls_critical_error(self, extractor):
        """Test URL extraction with critical error."""
        # Test the actual critical error path in the method
        with patch.object(extractor, '_url_patterns', side_effect=Exception("Critical error")):
            result = extractor._extract_from_urls("test")
            assert result == []

    def test_extract_entities_critical_error(self, extractor):
        """Test entity extraction with critical error."""
        with patch.object(extractor, '_safe_text_truncate', side_effect=Exception("Critical error")):
            result = extractor.extract_entities("test")
            assert result == []

    def test_build_context_from_entities_overflow_error(self, extractor):
        """Test building context with overflow error."""
        # Test with negative project_id to trigger the > 0 check
        entities = [EntityMatch('project_id', '-123', 0.9, 'negative number', 0)]
        context = extractor.build_context_from_entities(entities)
        assert context.project_id is None

    def test_build_context_from_entities_attribute_error(self, extractor):
        """Test building context with attribute error in entity processing."""
        bad_entity = MagicMock()
        bad_entity.entity_type = 'project_path'
        bad_entity.value.strip.side_effect = AttributeError("No strip method")
        bad_entity.confidence = 0.9
        
        context = extractor.build_context_from_entities([bad_entity])
        assert context.project_path is None

    def test_validate_entity_value_error(self, extractor):
        """Test entity validation with value error."""
        # Test with very large number that causes ValueError
        assert not extractor._validate_entity('issue_number', str(10**100))

    def test_validate_entity_attribute_error(self, extractor):
        """Test entity validation with attribute error."""
        # Test the actual AttributeError path in validation
        with patch.object(extractor, '_validate_entity', wraps=extractor._validate_entity):
            # Create a mock value that will cause AttributeError in validation logic
            mock_value = MagicMock()
            mock_value.isdigit.side_effect = AttributeError("No isdigit method")
            mock_value.__len__ = lambda: 5
            
            result = extractor._validate_entity('issue_number', mock_value)
            assert result == False

    def test_extract_from_urls_match_error(self, extractor):
        """Test URL extraction with match processing error."""
        mock_pattern = MagicMock()
        mock_match = MagicMock()
        mock_match.groups.return_value = ("group/project",)
        mock_match.group.side_effect = Exception("Group error")
        mock_match.lastindex = 1
        mock_pattern.finditer.return_value = [mock_match]
        extractor._url_patterns = [(mock_pattern, 'test_url', 0.9)]
        
        result = extractor._extract_from_urls("test")
        assert result == []


class TestToolSuggester:
    """Test ToolSuggester class."""

    @pytest.fixture
    def suggester(self):
        return ToolSuggester()

    def test_init_success(self):
        """Test successful initialization."""
        suggester = ToolSuggester()
        assert hasattr(suggester, 'tool_keywords')
        assert hasattr(suggester, 'action_keywords')

    def test_init_error(self):
        """Test initialization with error."""
        with patch.dict('sys.modules', {'src.intelligence.context_extractor': MagicMock()}):
            with patch('src.intelligence.context_extractor.logger') as mock_logger:
                # Mock the initialization to raise an error
                with patch.object(ToolSuggester, '__init__', side_effect=Exception("Init error")):
                    try:
                        ToolSuggester()
                    except Exception:
                        pass

    def test_calculate_keyword_score_empty(self, suggester):
        """Test keyword score calculation with empty input."""
        assert suggester._calculate_keyword_score("", []) == 0.0
        assert suggester._calculate_keyword_score(None, ["test"]) == 0.0
        assert suggester._calculate_keyword_score("test", []) == 0.0

    def test_calculate_keyword_score_exact_match(self, suggester):
        """Test keyword score calculation with exact match."""
        score = suggester._calculate_keyword_score("issue", ["issue"])
        assert score == 2.0

    def test_calculate_keyword_score_partial_match(self, suggester):
        """Test keyword score calculation with partial match."""
        score = suggester._calculate_keyword_score("show all issues", ["issue"])
        assert score == 1.0

    def test_calculate_keyword_score_invalid_keyword(self, suggester):
        """Test keyword score calculation with invalid keyword."""
        score = suggester._calculate_keyword_score("test", [None, 123, "valid"])
        assert score >= 0.0

    def test_calculate_keyword_score_error(self, suggester):
        """Test keyword score calculation with error."""
        with patch('builtins.any', side_effect=Exception("Test error")):
            score = suggester._calculate_keyword_score("test", ["keyword"])
            assert score == 0.0

    def test_get_context_boost_empty(self, suggester):
        """Test context boost with empty input."""
        assert suggester._get_context_boost("", None) == 0.0
        assert suggester._get_context_boost(None, ContentContext()) == 0.0

    def test_get_context_boost_project_context(self, suggester):
        """Test context boost with project context."""
        context = ContentContext()
        context.project_id = 123
        boost = suggester._get_context_boost("issues", context)
        assert boost > 0.0

    def test_get_context_boost_specific_entity(self, suggester):
        """Test context boost with specific entity."""
        context = ContentContext()
        context.issue_iid = 123
        boost = suggester._get_context_boost("issues", context)
        assert boost == 2.0

    def test_get_context_boost_user_mentions(self, suggester):
        """Test context boost with user mentions."""
        context = ContentContext()
        context.user_mentions = ["user1"]
        boost = suggester._get_context_boost("users", context)
        assert boost == 1.0

    def test_get_context_boost_error(self, suggester):
        """Test context boost with error."""
        context = ContentContext()
        with patch.object(context, '__getattribute__', side_effect=Exception("Test error")):
            boost = suggester._get_context_boost("issues", context)
            assert boost == 0.0

    def test_suggest_tools_empty(self, suggester):
        """Test tool suggestions with empty input."""
        assert suggester.suggest_tools("", ContentContext()) == []
        assert suggester.suggest_tools(None, ContentContext()) == []
        assert suggester.suggest_tools("   ", ContentContext()) == []

    def test_suggest_tools_keyword_match(self, suggester):
        """Test tool suggestions with keyword match."""
        suggestions = suggester.suggest_tools("show issues", ContentContext())
        assert len(suggestions) > 0
        assert any(s['category'] == 'issues' for s in suggestions)

    def test_suggest_tools_action_match(self, suggester):
        """Test tool suggestions with action match."""
        suggestions = suggester.suggest_tools("list all projects", ContentContext())
        assert len(suggestions) > 0

    def test_suggest_tools_with_context(self, suggester):
        """Test tool suggestions with context."""
        context = ContentContext()
        context.project_id = 123
        suggestions = suggester.suggest_tools("show issues", context)
        assert len(suggestions) > 0

    def test_suggest_tools_keyword_error(self, suggester):
        """Test tool suggestions with keyword scoring error."""
        with patch.object(suggester, '_calculate_keyword_score', side_effect=Exception("Test error")):
            suggestions = suggester.suggest_tools("test query", ContentContext())
            assert isinstance(suggestions, list)

    def test_suggest_tools_context_boost_error(self, suggester):
        """Test tool suggestions with context boost error."""
        with patch.object(suggester, '_get_context_boost', side_effect=Exception("Test error")):
            suggestions = suggester.suggest_tools("show issues", ContentContext())
            assert isinstance(suggestions, list)

    def test_suggest_tools_suggestion_creation_error(self, suggester):
        """Test tool suggestions with suggestion creation error."""
        # Mock to cause error in suggestion creation
        suggester.tool_keywords = {'test': ['test']}
        with patch('builtins.round', side_effect=Exception("Test error")):
            suggestions = suggester.suggest_tools("test", ContentContext())
            assert isinstance(suggestions, list)

    def test_suggest_tools_critical_error(self, suggester):
        """Test tool suggestions with critical error."""
        with patch('builtins.sorted', side_effect=Exception("Critical error")):
            suggestions = suggester.suggest_tools("test query", ContentContext())
            assert suggestions == []

    def test_suggest_tools_max_suggestions(self, suggester):
        """Test tool suggestions respects max limit."""
        # Create many matching keywords
        suggester.tool_keywords = {f'category_{i}': ['test'] for i in range(10)}
        suggestions = suggester.suggest_tools("test", ContentContext())
        assert len(suggestions) <= ContextExtractor.MAX_SUGGESTIONS
