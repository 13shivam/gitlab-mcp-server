"""
preprocessing pipeline with middleware-style chain

provides a flexible, extensible pipeline for processing GitLab content with middleware-style processors. It supports URL extraction, mention parsing,
markdown processing, and other content enhancement operations.

Classes:
    ContentProcessor: Abstract base class for all content processors
    GitLabURLProcessor: Extracts GitLab URLs and entity references
    GitLabMentionProcessor: Extracts user mentions and issue/MR references
    MarkdownProcessor: Processes markdown content and extracts metadata
    ContentPipeline: Main pipeline orchestrator with middleware-style processing
"""

import logging
import os
import re
from abc import ABC, abstractmethod
from functools import lru_cache
from typing import Any, Dict, List, Optional, Set

from ..domain.models import ContentContext

logger = logging.getLogger(__name__)


class ContentProcessor(ABC):
    """
    Abstract base class for content processors in the pipeline.
    
    Content processors implement the middleware pattern, where each processor
    can modify content and context before passing it to the next processor.
    Processors should be stateless and thread-safe.
    
    All processors must implement the process method and provide a unique name
    for identification and debugging purposes.
    """

    @abstractmethod
    async def process(self, content: str, context: ContentContext) -> tuple[str, ContentContext]:
        """
        Process content and return enhanced content with updated context.
        
        This method should be implemented by all concrete processors to perform
        their specific content processing logic. Processors should handle errors
        gracefully and never raise exceptions that would break the pipeline.
        
        Args:
            content (str): Raw content to process
            context (ContentContext): Current context information
            
        Returns:
            tuple[str, ContentContext]: Tuple of (processed_content, updated_context)
        """

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Unique processor name for logging and debugging.
        
        Returns:
            str: Unique identifier for this processor type
        """
        pass

    def _safe_copy_context(self, context: ContentContext) -> ContentContext:
        """
        Safely create a copy of the context to avoid mutations.
        
        Args:
            context (ContentContext): Original context to copy
            
        Returns:
            ContentContext: New context instance with copied data
        """
        try:
            return ContentContext(**context.model_dump())
        except Exception as e:
            logger.warning(f"Error copying context in {self.name}: {e}")
            return ContentContext()


class GitLabURLProcessor(ContentProcessor):
    """
    Extract GitLab URLs and entity references with pattern matching.
    
    This processor identifies GitLab URLs in content and extracts relevant entity
    information such as project paths, issue numbers, merge request IDs, and
    commit SHAs. It uses optimized regex patterns with caching for performance.
    
    Features:
        - Project path extraction from various URL formats
        - Issue and merge request ID extraction
        - Commit SHA extraction with validation
        - Branch and file path extraction
        - Comprehensive error handling and validation
    """

    # Class constants for performance and security
    MAX_CONTENT_LENGTH = 100000  # Prevent memory exhaustion
    MAX_MATCHES_PER_PATTERN = 50  # Limit processing per pattern

    def __init__(self):
        """Initialize the processor with compiled regex patterns."""
        self._compiled_patterns = self._build_compiled_patterns()

    @property
    def name(self) -> str:
        """Return processor name."""
        return "gitlab_url"

    @lru_cache(maxsize=1)
    def _build_compiled_patterns(self) -> Dict[str, re.Pattern]:
        """
        Build and compile regex patterns for GitLab URL parsing.
        
        Returns:
            Dict[str, re.Pattern]: Dictionary of compiled regex patterns
        """
        try:
            patterns = {
                'project': re.compile(
                    r'/([^/\s]+/[^/\s]+)/-/(?:issues|merge_requests|commits|tree|blob)',
                    re.IGNORECASE
                ),
                'issue': re.compile(
                    r'/([^/\s]+/[^/\s]+)/-/issues/(\d+)',
                    re.IGNORECASE
                ),
                'merge_request': re.compile(
                    r'/([^/\s]+/[^/\s]+)/-/merge_requests/(\d+)',
                    re.IGNORECASE
                ),
                'commit': re.compile(
                    r'/([^/\s]+/[^/\s]+)/-/commit/([a-f0-9]{7,40})',
                    re.IGNORECASE
                ),
                'file': re.compile(
                    r'/([^/\s]+/[^/\s]+)/-/blob/([^/\s]+)/([^?\s#]+)',
                    re.IGNORECASE
                ),
                'branch': re.compile(
                    r'/([^/\s]+/[^/\s]+)/-/tree/([^/\s?#]+)',
                    re.IGNORECASE
                )
            }
            return patterns
        except re.error as e:
            logger.error(f"Failed to compile GitLab URL patterns: {e}")
            return {}

    def _validate_project_path(self, path: str) -> Optional[str]:
        """Validate and clean project path."""
        if not path or not isinstance(path, str):
            return None

        clean_path = path.strip()
        if not clean_path or '/' not in clean_path:
            return None

        # Basic validation
        parts = clean_path.split('/')
        if len(parts) < 2 or not all(part.strip() for part in parts):
            return None

        return clean_path

    def _safe_int_conversion(self, value: str, max_value: int = 1000000) -> Optional[int]:
        """Safely convert string to integer with validation."""
        try:
            if not value or not isinstance(value, str):
                return None

            converted = int(value.strip())
            if converted <= 0 or converted > max_value:
                return None

            return converted
        except (ValueError, TypeError, OverflowError):
            return None

    def _validate_commit_sha(self, sha: str) -> Optional[str]:
        """Validate and clean commit SHA."""
        if not sha or not isinstance(sha, str):
            return None

        clean_sha = sha.strip().lower()
        if not (7 <= len(clean_sha) <= 40) or not all(c in '0123456789abcdef' for c in clean_sha):
            return None

        return clean_sha

    async def process(self, content: str, context: ContentContext) -> tuple[str, ContentContext]:
        """
        Extract GitLab URLs and update context with error handling.
        
        Args:
            content (str): Content to process for GitLab URLs
            context (ContentContext): Current context to enhance
            
        Returns:
            tuple[str, ContentContext]: Original content and enhanced context
        """
        if not content or not isinstance(content, str):
            return content or "", context

        # Truncate content if too long
        if len(content) > self.MAX_CONTENT_LENGTH:
            logger.warning(f"Content truncated from {len(content)} to {self.MAX_CONTENT_LENGTH} characters")
            content = content[:self.MAX_CONTENT_LENGTH]

        try:
            new_context = self._safe_copy_context(context)

            # Process each pattern type
            await self._extract_project_paths(content, new_context)
            await self._extract_issue_references(content, new_context)
            await self._extract_mr_references(content, new_context)
            await self._extract_commit_references(content, new_context)
            await self._extract_file_references(content, new_context)
            await self._extract_branch_references(content, new_context)

            return content, new_context

        except Exception as e:
            logger.error(f"Error in GitLabURLProcessor: {e}")
            return content, context

    async def _extract_project_paths(self, content: str, context: ContentContext) -> None:
        """Extract project paths from content."""
        try:
            pattern = self._compiled_patterns.get('project')
            if not pattern:
                return

            matches = list(pattern.finditer(content))[:self.MAX_MATCHES_PER_PATTERN]

            for match in matches:
                project_path = self._validate_project_path(match.group(1))
                if project_path and not context.project_path:
                    context.project_path = project_path
                    break  # Use first valid match

        except Exception as e:
            logger.debug(f"Error extracting project paths: {e}")

    async def _extract_issue_references(self, content: str, context: ContentContext) -> None:
        """Extract issue references from content."""
        try:
            pattern = self._compiled_patterns.get('issue')
            if not pattern:
                return

            matches = list(pattern.finditer(content))[:self.MAX_MATCHES_PER_PATTERN]

            for match in matches:
                project_path = self._validate_project_path(match.group(1))
                issue_iid = self._safe_int_conversion(match.group(2))

                if project_path and issue_iid:
                    if not context.project_path:
                        context.project_path = project_path
                    if not context.issue_iid:
                        context.issue_iid = issue_iid

                    # Add to references list
                    ref = f"{project_path}#{issue_iid}"
                    if ref not in context.issue_references:
                        context.issue_references.append(ref)

        except Exception as e:
            logger.debug(f"Error extracting issue references: {e}")

    async def _extract_mr_references(self, content: str, context: ContentContext) -> None:
        """Extract merge request references from content."""
        try:
            pattern = self._compiled_patterns.get('merge_request')
            if not pattern:
                return

            matches = list(pattern.finditer(content))[:self.MAX_MATCHES_PER_PATTERN]

            for match in matches:
                project_path = self._validate_project_path(match.group(1))
                mr_iid = self._safe_int_conversion(match.group(2))

                if project_path and mr_iid:
                    if not context.project_path:
                        context.project_path = project_path
                    if not context.mr_iid:
                        context.mr_iid = mr_iid

                    # Add to references list
                    ref = f"{project_path}!{mr_iid}"
                    if ref not in context.mr_references:
                        context.mr_references.append(ref)

        except Exception as e:
            logger.debug(f"Error extracting MR references: {e}")

    async def _extract_commit_references(self, content: str, context: ContentContext) -> None:
        """Extract commit references from content."""
        try:
            pattern = self._compiled_patterns.get('commit')
            if not pattern:
                return

            matches = list(pattern.finditer(content))[:self.MAX_MATCHES_PER_PATTERN]

            for match in matches:
                project_path = self._validate_project_path(match.group(1))
                commit_sha = self._validate_commit_sha(match.group(2))

                if project_path and commit_sha:
                    if not context.project_path:
                        context.project_path = project_path
                    if not context.commit_sha:
                        context.commit_sha = commit_sha
                    break  # Use first valid match

        except Exception as e:
            logger.debug(f"Error extracting commit references: {e}")

    async def _extract_file_references(self, content: str, context: ContentContext) -> None:
        """Extract file references from content."""
        try:
            pattern = self._compiled_patterns.get('file')
            if not pattern:
                return

            matches = list(pattern.finditer(content))[:self.MAX_MATCHES_PER_PATTERN]

            for match in matches:
                project_path = self._validate_project_path(match.group(1))
                branch_name = match.group(2).strip() if match.group(2) else None
                file_path = match.group(3).strip() if match.group(3) else None

                if project_path:
                    if not context.project_path:
                        context.project_path = project_path
                    if branch_name and not context.branch_name:
                        context.branch_name = branch_name
                    break  # Use first valid match

        except Exception as e:
            logger.debug(f"Error extracting file references: {e}")

    async def _extract_branch_references(self, content: str, context: ContentContext) -> None:
        """Extract branch references from content."""
        try:
            pattern = self._compiled_patterns.get('branch')
            if not pattern:
                return

            matches = list(pattern.finditer(content))[:self.MAX_MATCHES_PER_PATTERN]

            for match in matches:
                project_path = self._validate_project_path(match.group(1))
                branch_name = match.group(2).strip() if match.group(2) else None

                if project_path and branch_name:
                    if not context.project_path:
                        context.project_path = project_path
                    if not context.branch_name:
                        context.branch_name = branch_name
                    break  # Use first valid match

        except Exception as e:
            logger.debug(f"Error extracting branch references: {e}")


class GitLabMentionProcessor(ContentProcessor):
    """
    Extract user mentions and issue/MR references with intelligent parsing.
    
    This processor identifies user mentions (@username), issue references (#123),
    and merge request references (!456) in content. It provides deduplication
    and validation to ensure high-quality reference extraction.
    
    Features:
        - User mention extraction with validation
        - Issue and MR reference parsing
        - Intelligent deduplication
        - Performance optimization with limits
        - Comprehensive error handling
    """

    # Class constants for performance and security
    MAX_CONTENT_LENGTH = 100000
    MAX_MENTIONS_PER_TYPE = 100

    def __init__(self):
        """Initialize the processor with compiled regex patterns."""
        self._compiled_patterns = self._build_compiled_patterns()

    @property
    def name(self) -> str:
        """Return processor name."""
        return "gitlab_mentions"

    @lru_cache(maxsize=1)
    def _build_compiled_patterns(self) -> Dict[str, re.Pattern]:
        """
        Build and compile regex patterns for mention extraction.
        
        Returns:
            Dict[str, re.Pattern]: Dictionary of compiled regex patterns
        """
        try:
            patterns = {
                'user_mentions': re.compile(r'@([a-zA-Z0-9_.-]+)', re.IGNORECASE),
                'issue_refs': re.compile(r'#(\d+)', re.IGNORECASE),
                'mr_refs': re.compile(r'!(\d+)', re.IGNORECASE),
                # Additional patterns for more context
                'issue_keywords': re.compile(r'\b(?:issue|bug|ticket)\s+#?(\d+)', re.IGNORECASE),
                'mr_keywords': re.compile(r'\b(?:mr|merge\s+request|pull\s+request)\s+!?(\d+)', re.IGNORECASE),
            }
            return patterns
        except re.error as e:
            logger.error(f"Failed to compile mention patterns: {e}")
            return {}

    def _validate_username(self, username: str) -> Optional[str]:
        """Validate and clean username."""
        if not username or not isinstance(username, str):
            return None

        clean_username = username.strip()
        if not clean_username or len(clean_username) > 100:
            return None

        # Basic validation for GitLab usernames
        if not re.match(r'^[a-zA-Z0-9_.-]+$', clean_username):
            return None

        return clean_username

    def _safe_int_conversion(self, value: str, max_value: int = 1000000) -> Optional[int]:
        """Safely convert string to integer with validation."""
        try:
            if not value or not isinstance(value, str):
                return None

            converted = int(value.strip())
            if converted <= 0 or converted > max_value:
                return None

            return converted
        except (ValueError, TypeError, OverflowError):
            return None

    async def process(self, content: str, context: ContentContext) -> tuple[str, ContentContext]:
        """
        Extract mentions and references with error handling.
        
        Args:
            content (str): Content to process for mentions and references
            context (ContentContext): Current context to enhance
            
        Returns:
            tuple[str, ContentContext]: Original content and enhanced context
        """
        if not content or not isinstance(content, str):
            return content or "", context

        # Truncate content if too long
        if len(content) > self.MAX_CONTENT_LENGTH:
            logger.warning(f"Content truncated from {len(content)} to {self.MAX_CONTENT_LENGTH} characters")
            content = content[:self.MAX_CONTENT_LENGTH]

        try:
            new_context = self._safe_copy_context(context)

            # Extract different types of mentions and references
            await self._extract_user_mentions(content, new_context)
            await self._extract_issue_references(content, new_context)
            await self._extract_mr_references(content, new_context)

            # Deduplicate all lists
            self._deduplicate_context_lists(new_context)

            return content, new_context

        except Exception as e:
            logger.error(f"Error in GitLabMentionProcessor: {e}")
            return content, context

    async def _extract_user_mentions(self, content: str, context: ContentContext) -> None:
        """Extract user mentions from content."""
        try:
            pattern = self._compiled_patterns.get('user_mentions')
            if not pattern:
                return

            matches = pattern.findall(content)[:self.MAX_MENTIONS_PER_TYPE]

            for username in matches:
                validated_username = self._validate_username(username)
                if validated_username:
                    context.user_mentions.append(validated_username)

        except Exception as e:
            logger.debug(f"Error extracting user mentions: {e}")

    async def _extract_issue_references(self, content: str, context: ContentContext) -> None:
        """Extract issue references from content."""
        try:
            # Extract simple #123 references
            pattern = self._compiled_patterns.get('issue_refs')
            if pattern:
                matches = pattern.findall(content)[:self.MAX_MENTIONS_PER_TYPE]
                for issue_id in matches:
                    validated_id = self._safe_int_conversion(issue_id)
                    if validated_id:
                        context.issue_references.append(f"#{validated_id}")
                        # Set context issue_iid if not already set
                        if not context.issue_iid:
                            context.issue_iid = validated_id

            # Extract keyword-based references (issue 123, bug 456)
            keyword_pattern = self._compiled_patterns.get('issue_keywords')
            if keyword_pattern:
                matches = keyword_pattern.findall(content)[:self.MAX_MENTIONS_PER_TYPE]
                for issue_id in matches:
                    validated_id = self._safe_int_conversion(issue_id)
                    if validated_id:
                        ref = f"#{validated_id}"
                        if ref not in context.issue_references:
                            context.issue_references.append(ref)
                        # Set context issue_iid if not already set
                        if not context.issue_iid:
                            context.issue_iid = validated_id

        except Exception as e:
            logger.debug(f"Error extracting issue references: {e}")

    async def _extract_mr_references(self, content: str, context: ContentContext) -> None:
        """Extract merge request references from content."""
        try:
            # Extract simple !123 references
            pattern = self._compiled_patterns.get('mr_refs')
            if pattern:
                matches = pattern.findall(content)[:self.MAX_MENTIONS_PER_TYPE]
                for mr_id in matches:
                    validated_id = self._safe_int_conversion(mr_id)
                    if validated_id:
                        context.mr_references.append(f"!{validated_id}")
                        # Set context mr_iid if not already set
                        if not context.mr_iid:
                            context.mr_iid = validated_id

            # Extract keyword-based references (MR 123, merge request 456)
            keyword_pattern = self._compiled_patterns.get('mr_keywords')
            if keyword_pattern:
                matches = keyword_pattern.findall(content)[:self.MAX_MENTIONS_PER_TYPE]
                for mr_id in matches:
                    validated_id = self._safe_int_conversion(mr_id)
                    if validated_id:
                        ref = f"!{validated_id}"
                        if ref not in context.mr_references:
                            context.mr_references.append(ref)
                        # Set context mr_iid if not already set
                        if not context.mr_iid:
                            context.mr_iid = validated_id

        except Exception as e:
            logger.debug(f"Error extracting MR references: {e}")

    def _deduplicate_context_lists(self, context: ContentContext) -> None:
        """Remove duplicates from context lists while preserving order."""
        try:
            # Deduplicate user mentions
            seen_users = set()
            unique_users = []
            for user in context.user_mentions:
                if user and user not in seen_users:
                    seen_users.add(user)
                    unique_users.append(user)
            context.user_mentions = unique_users

            # Deduplicate issue references
            seen_issues = set()
            unique_issues = []
            for issue in context.issue_references:
                if issue and issue not in seen_issues:
                    seen_issues.add(issue)
                    unique_issues.append(issue)
            context.issue_references = unique_issues

            # Deduplicate MR references
            seen_mrs = set()
            unique_mrs = []
            for mr in context.mr_references:
                if mr and mr not in seen_mrs:
                    seen_mrs.add(mr)
                    unique_mrs.append(mr)
            context.mr_references = unique_mrs

        except Exception as e:
            logger.debug(f"Error deduplicating context lists: {e}")


class MarkdownProcessor(ContentProcessor):
    """
    Process markdown content and extract structured information.
    
    This processor analyzes markdown content to extract headers, links,
    code blocks, and other structured elements. It can be extended to
    provide rich content analysis and metadata extraction.
    
    Features:
        - Header extraction and hierarchy analysis
        - Link extraction and validation
        - Code block identification
        - Task list parsing
        - Extensible for future markdown features
    """

    # Class constants
    MAX_CONTENT_LENGTH = 500000  # Larger limit for markdown content
    MAX_HEADERS = 100
    MAX_LINKS = 200

    def __init__(self):
        """Initialize the processor with compiled regex patterns."""
        self._compiled_patterns = self._build_compiled_patterns()

    @property
    def name(self) -> str:
        """Return processor name."""
        return "markdown"

    @lru_cache(maxsize=1)
    def _build_compiled_patterns(self) -> Dict[str, re.Pattern]:
        """
        Build and compile regex patterns for markdown parsing.
        
        Returns:
            Dict[str, re.Pattern]: Dictionary of compiled regex patterns
        """
        try:
            patterns = {
                'headers': re.compile(r'^(#{1,6})\s+(.+)$', re.MULTILINE),
                'links': re.compile(r'\[([^\]]+)\]\(([^)]+)\)', re.IGNORECASE),
                'code_blocks': re.compile(r'```(\w+)?\n(.*?)\n```', re.DOTALL | re.IGNORECASE),
                'inline_code': re.compile(r'`([^`]+)`'),
                'task_lists': re.compile(r'^[-*+]\s+\[([x\s])\]\s+(.+)$', re.MULTILINE | re.IGNORECASE),
                'emphasis': re.compile(r'\*\*([^*]+)\*\*|__([^_]+)__'),  # Bold
                'italic': re.compile(r'\*([^*]+)\*|_([^_]+)_'),  # Italic
            }
            return patterns
        except re.error as e:
            logger.error(f"Failed to compile markdown patterns: {e}")
            return {}

    async def process(self, content: str, context: ContentContext) -> tuple[str, ContentContext]:
        """
        Process markdown content and extract metadata.
        
        Args:
            content (str): Markdown content to process
            context (ContentContext): Current context to enhance
            
        Returns:
            tuple[str, ContentContext]: Original content and enhanced context
        """

        # Truncate content if too long
        if len(content) > self.MAX_CONTENT_LENGTH:
            logger.warning(f"Markdown content truncated from {len(content)} to {self.MAX_CONTENT_LENGTH} characters")
            content = content[:self.MAX_CONTENT_LENGTH]

        try:
            new_context = self._safe_copy_context(context)

            # Future: Extract markdown metadata
            # await self._extract_headers(content, new_context)
            # await self._extract_links(content, new_context)
            # await self._extract_code_blocks(content, new_context)

            # For now, just return as-is to maintain compatibility
            return content, new_context

        except Exception as e:
            logger.error(f"Error in MarkdownProcessor: {e}")
            return content, context

    # Future methods for markdown processing (commented out for compatibility)
    # async def _extract_headers(self, content: str, context: ContentContext) -> None:
    #     '''Extract headers from markdown content.'''
    #     pass
    # 
    # async def _extract_links(self, content: str, context: ContentContext) -> None:
    #     '''Extract links from markdown content.'''
    #     pass


class ContentPipeline:
    """
    Middleware-style content processing pipeline with error handling.
    
    This class orchestrates the execution of multiple content processors in a
    pipeline fashion, where each processor can modify content and context before
    passing it to the next processor.
    
    Features:
        - Middleware-style processor chaining
        - Selective processor enabling/disabling
        - Comprehensive error handling and recovery
        - Performance monitoring and logging
        - Thread-safe operation
        - Graceful degradation on processor failures
    """

    def __init__(self):
        """
        Initialize an empty content processing pipeline.
        
        The pipeline starts with no processors and no restrictions on which
        processors are enabled. Processors must be added explicitly using
        add_processor().
        """
        self.processors: List[ContentProcessor] = []
        self.enabled_processors: Optional[Set[str]] = None
        self._processor_stats: Dict[str, Dict[str, Any]] = {}

    def add_processor(self, processor: ContentProcessor) -> None:
        """
        Add a processor to the pipeline.
        
        Processors are executed in the order they are added. Each processor
        receives the output of the previous processor as its input.
        
        Args:
            processor (ContentProcessor): Processor instance to add to the pipeline
        """
        if not processor or not isinstance(processor, ContentProcessor):
            logger.warning("Invalid processor provided to pipeline")
            return

        try:
            # Validate processor has required methods
            if not hasattr(processor, 'name') or not hasattr(processor, 'process'):
                logger.warning(f"Processor {type(processor)} missing required methods")
                return

            self.processors.append(processor)
            self._processor_stats[processor.name] = {
                'calls': 0,
                'errors': 0,
                'total_time': 0.0
            }
            logger.debug(f"Added processor: {processor.name}")

        except Exception as e:
            logger.error(f"Error adding processor: {e}")

    def set_enabled_processors(self, processor_names: List[str]) -> None:
        """
        Set which processors are enabled for execution.
        
        Only processors with names in the provided list will be executed
        during pipeline processing. This allows for selective processor
        execution without removing processors from the pipeline.
        
        Args:
            processor_names (List[str]): List of processor names to enable
        """
        try:
            if processor_names:
                self.enabled_processors = set(name.strip() for name in processor_names if name and name.strip())
                logger.debug(f"Enabled processors: {self.enabled_processors}")
            else:
                self.enabled_processors = None
                logger.debug("All processors enabled")
        except Exception as e:
            logger.error(f"Error setting enabled processors: {e}")
            self.enabled_processors = None

    def get_processor_stats(self) -> Dict[str, Dict[str, Any]]:
        """
        Get performance statistics for all processors.
        
        Returns:
            Dict[str, Dict[str, Any]]: Statistics for each processor including
            call count, error count, and total processing time
        """
        return self._processor_stats.copy()

    def reset_stats(self) -> None:
        """Reset all processor statistics."""
        try:
            for processor_name in self._processor_stats:
                self._processor_stats[processor_name] = {
                    'calls': 0,
                    'errors': 0,
                    'total_time': 0.0
                }
            logger.debug("Pipeline statistics reset")
        except Exception as e:
            logger.error(f"Error resetting stats: {e}")

    async def process(self, content: str, initial_context: Optional[ContentContext] = None) -> tuple[
        str, ContentContext]:
        """
        Process content through the pipeline with error handling.
        
        Executes all enabled processors in sequence, where each processor
        receives the output of the previous processor. Provides robust error
        handling to ensure pipeline continues even if individual processors fail.
        
        Args:
            content (str): Raw content to process through the pipeline
            initial_context (Optional[ContentContext]): Initial context information,
                defaults to empty ContentContext if not provided
                
        Returns:
            tuple[str, ContentContext]: Tuple of (processed_content, final_context)
            after all enabled processors have been applied
        """
        import time

        # Input validation and initialization
        if not isinstance(content, str):
            content = str(content) if content is not None else ""

        if initial_context is None:
            initial_context = ContentContext()
        elif not isinstance(initial_context, ContentContext):
            logger.warning("Invalid initial context provided, using empty context")
            initial_context = ContentContext()

        current_content = content
        current_context = initial_context
        processed_count = 0

        try:
            for processor in self.processors:
                # Skip if processor not enabled
                if (self.enabled_processors is not None and
                        processor.name not in self.enabled_processors):
                    logger.debug(f"Skipping disabled processor: {processor.name}")
                    continue

                # Process with individual processor
                try:
                    start_time = time.time()

                    # Update stats
                    if processor.name in self._processor_stats:
                        self._processor_stats[processor.name]['calls'] += 1

                    # Execute processor
                    current_content, current_context = await processor.process(
                        current_content, current_context
                    )

                    # Update timing stats
                    processing_time = time.time() - start_time
                    if processor.name in self._processor_stats:
                        self._processor_stats[processor.name]['total_time'] += processing_time

                    processed_count += 1
                    logger.debug(f"Processed with {processor.name} in {processing_time:.3f}s")

                except Exception as e:
                    # Update error stats
                    if processor.name in self._processor_stats:
                        self._processor_stats[processor.name]['errors'] += 1

                    logger.error(f"Error in processor {processor.name}: {e}")
                    # Continue with other processors - don't let one failure stop the pipeline
                    continue

            logger.debug(f"Pipeline completed: {processed_count}/{len(self.processors)} processors executed")
            return current_content, current_context

        except Exception as e:
            logger.error(f"Critical error in pipeline processing: {e}")
            # Return original content and context on critical failure
            return content, initial_context

    def __len__(self) -> int:
        """Return the number of processors in the pipeline."""
        return len(self.processors)

    def __repr__(self) -> str:
        """Return string representation of the pipeline."""
        enabled_count = len(self.enabled_processors) if self.enabled_processors else len(self.processors)
        return f"ContentPipeline(processors={len(self.processors)}, enabled={enabled_count})"


def create_default_pipeline() -> ContentPipeline:
    """
    Create a pipeline with default processors and configuration.
    
    Creates a standard content processing pipeline with GitLab URL extraction,
    mention processing, and markdown handling. Processor restrictions are only
    applied if explicitly configured via environment variables.
    
    Returns:
        ContentPipeline: Configured pipeline ready for content processing
        
    Environment Variables:
        ENABLED_PROCESSORS: Comma-separated list of processor names to enable.
                          If empty or not set, all processors are enabled.
    """
    try:
        pipeline = ContentPipeline()

        # Add all default processors
        pipeline.add_processor(GitLabURLProcessor())
        pipeline.add_processor(GitLabMentionProcessor())
        pipeline.add_processor(MarkdownProcessor())

        # Only apply processor restrictions if explicitly set and non-empty
        enabled_processors_env = os.getenv('ENABLED_PROCESSORS', '').strip()
        if enabled_processors_env:
            processors = [p.strip() for p in enabled_processors_env.split(',') if p.strip()]
            if processors:  # Only apply if we have actual processors after parsing
                pipeline.set_enabled_processors(processors)
                logger.info(f"Pipeline created with enabled processors: {processors}")
            else:
                logger.info("Pipeline created with all processors enabled (empty ENABLED_PROCESSORS)")
        else:
            logger.info("Pipeline created with all processors enabled (no ENABLED_PROCESSORS)")

        return pipeline

    except Exception as e:
        logger.error(f"Error creating default pipeline: {e}")
        # Return minimal pipeline on error
        fallback_pipeline = ContentPipeline()
        try:
            fallback_pipeline.add_processor(GitLabURLProcessor())
            fallback_pipeline.add_processor(GitLabMentionProcessor())
        except Exception:
            pass  # Even fallback failed, return empty pipeline

        return fallback_pipeline
