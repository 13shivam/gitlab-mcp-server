"""Unit tests for preprocessing pipeline."""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from src.preprocessing.pipeline import (
    ContentProcessor,
    GitLabURLProcessor,
    GitLabMentionProcessor,
    MarkdownProcessor,
    ContentPipeline,
    create_default_pipeline
)
from src.domain.models import ContentContext


class TestGitLabURLProcessor:
    """Test GitLab URL processor."""

    @pytest.fixture
    def processor(self):
        return GitLabURLProcessor()

    @pytest.fixture
    def context(self):
        return ContentContext()

    def test_name_property(self, processor):
        assert processor.name == "gitlab_url"

    def test_validate_project_path_valid(self, processor):
        assert processor._validate_project_path("group/project") == "group/project"
        assert processor._validate_project_path("  group/project  ") == "group/project"

    def test_validate_project_path_invalid(self, processor):
        assert processor._validate_project_path("") is None
        assert processor._validate_project_path("invalid") is None
        assert processor._validate_project_path("group/") is None
        assert processor._validate_project_path(None) is None

    def test_safe_int_conversion_valid(self, processor):
        assert processor._safe_int_conversion("123") == 123
        assert processor._safe_int_conversion("  456  ") == 456

    def test_safe_int_conversion_invalid(self, processor):
        assert processor._safe_int_conversion("") is None
        assert processor._safe_int_conversion("abc") is None
        assert processor._safe_int_conversion("0") is None
        assert processor._safe_int_conversion("1000001") is None
        assert processor._safe_int_conversion(None) is None

    def test_validate_commit_sha_valid(self, processor):
        assert processor._validate_commit_sha("abc123f") == "abc123f"
        assert processor._validate_commit_sha("ABC123F") == "abc123f"

    def test_validate_commit_sha_invalid(self, processor):
        assert processor._validate_commit_sha("") is None
        assert processor._validate_commit_sha("123") is None
        assert processor._validate_commit_sha("g" * 40) is None
        assert processor._validate_commit_sha(None) is None

    @pytest.mark.asyncio
    async def test_process_empty_content(self, processor, context):
        result_content, result_context = await processor.process("", context)
        assert result_content == ""
        assert isinstance(result_context, ContentContext)

    @pytest.mark.asyncio
    async def test_process_project_url(self, processor, context):
        content = "Check https://gitlab.com/group/project/-/issues"
        result_content, result_context = await processor.process(content, context)
        assert result_context.project_path == "group/project"

    @pytest.mark.asyncio
    async def test_process_issue_url(self, processor, context):
        content = "See https://gitlab.com/group/project/-/issues/123"
        result_content, result_context = await processor.process(content, context)
        assert result_context.project_path == "group/project"
        assert result_context.issue_iid == 123
        assert "group/project#123" in result_context.issue_references

    @pytest.mark.asyncio
    async def test_process_long_content_truncation(self, processor, context):
        long_content = "x" * 200000
        with patch('src.preprocessing.pipeline.logger') as mock_logger:
            result_content, result_context = await processor.process(long_content, context)
            mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_process_error_handling(self, processor, context):
        with patch.object(processor, '_extract_project_paths', side_effect=Exception("Test error")):
            result_content, result_context = await processor.process("test", context)
            assert result_content == "test"
            assert result_context == context


class TestGitLabMentionProcessor:
    """Test GitLab mention processor."""

    @pytest.fixture
    def processor(self):
        return GitLabMentionProcessor()

    @pytest.fixture
    def context(self):
        return ContentContext()

    def test_name_property(self, processor):
        assert processor.name == "gitlab_mentions"

    def test_validate_username_valid(self, processor):
        assert processor._validate_username("user123") == "user123"
        assert processor._validate_username("user.name") == "user.name"

    def test_validate_username_invalid(self, processor):
        assert processor._validate_username("") is None
        assert processor._validate_username("user@domain") is None
        assert processor._validate_username("x" * 101) is None
        assert processor._validate_username(None) is None

    @pytest.mark.asyncio
    async def test_process_user_mentions(self, processor, context):
        content = "Thanks @user1 and @user2 for the review"
        result_content, result_context = await processor.process(content, context)
        assert "user1" in result_context.user_mentions
        assert "user2" in result_context.user_mentions

    @pytest.mark.asyncio
    async def test_deduplication(self, processor, context):
        content = "@user1 @user1 #123 #123 !456 !456"
        result_content, result_context = await processor.process(content, context)
        assert result_context.user_mentions.count("user1") == 1
        assert result_context.issue_references.count("#123") == 1
        assert result_context.mr_references.count("!456") == 1


class TestMarkdownProcessor:
    """Test Markdown processor."""

    @pytest.fixture
    def processor(self):
        return MarkdownProcessor()

    @pytest.fixture
    def context(self):
        return ContentContext()

    def test_name_property(self, processor):
        assert processor.name == "markdown"

    @pytest.mark.asyncio
    async def test_process_basic_content(self, processor, context):
        content = "# Header\n\nSome **bold** text"
        result_content, result_context = await processor.process(content, context)
        assert result_content == content
        assert isinstance(result_context, ContentContext)

    @pytest.mark.asyncio
    async def test_process_long_content_truncation(self, processor, context):
        long_content = "x" * 600000
        with patch('src.preprocessing.pipeline.logger') as mock_logger:
            result_content, result_context = await processor.process(long_content, context)
            mock_logger.warning.assert_called_once()


class TestContentPipeline:
    """Test ContentPipeline class."""

    @pytest.fixture
    def pipeline(self):
        return ContentPipeline()

    @pytest.fixture
    def mock_processor(self):
        processor = Mock(spec=ContentProcessor)
        processor.name = "test_processor"
        processor.process = AsyncMock(return_value=("processed", ContentContext()))
        return processor

    def test_init(self, pipeline):
        assert len(pipeline.processors) == 0
        assert pipeline.enabled_processors is None

    def test_add_processor_valid(self, pipeline, mock_processor):
        pipeline.add_processor(mock_processor)
        assert len(pipeline.processors) == 1
        assert "test_processor" in pipeline._processor_stats

    def test_add_processor_invalid(self, pipeline):
        pipeline.add_processor(None)
        pipeline.add_processor("not_a_processor")
        assert len(pipeline.processors) == 0

    @pytest.mark.asyncio
    async def test_process_with_processors(self, pipeline, mock_processor):
        mock_processor.process = AsyncMock(return_value=("modified", ContentContext(project_path="test")))
        pipeline.add_processor(mock_processor)
        result_content, result_context = await pipeline.process("original", ContentContext())
        assert result_content == "modified"
        assert result_context.project_path == "test"

    @pytest.mark.asyncio
    async def test_process_processor_error(self, pipeline, mock_processor):
        mock_processor.process.side_effect = Exception("Test error")
        pipeline.add_processor(mock_processor)
        result_content, result_context = await pipeline.process("test", ContentContext())
        assert result_content == "test"
        assert pipeline._processor_stats["test_processor"]["errors"] == 1

    @pytest.mark.asyncio
    async def test_process_invalid_content(self, pipeline):
        result_content, result_context = await pipeline.process(None, None)
        assert result_content == ""
        assert isinstance(result_context, ContentContext)


class TestCreateDefaultPipeline:
    """Test create_default_pipeline function."""

    def test_create_default_pipeline_basic(self):
        pipeline = create_default_pipeline()
        assert isinstance(pipeline, ContentPipeline)
        assert len(pipeline) == 3

    @patch.dict('os.environ', {'ENABLED_PROCESSORS': 'gitlab_url,gitlab_mentions'})
    def test_create_default_pipeline_with_enabled_processors(self):
        pipeline = create_default_pipeline()
        assert pipeline.enabled_processors == {"gitlab_url", "gitlab_mentions"}

    @patch.dict('os.environ', {'ENABLED_PROCESSORS': ''})
    def test_create_default_pipeline_empty_enabled_processors(self):
        pipeline = create_default_pipeline()
        assert pipeline.enabled_processors is None
