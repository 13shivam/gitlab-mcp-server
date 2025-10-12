"""
context extraction from conversation and content.

provides intelligent extraction of GitLab-related entities from natural language
text, including project references, issue numbers, merge request IDs, and other contextual
information. Uses regex patterns and URL parsing to identify and validate entities with
confidence scoring.

Classes:
    EntityMatch: Represents an extracted entity with metadata
    ContextExtractor: Main extraction engine with NLP-like capabilities
    ToolSuggester: Suggests appropriate tools based on context and intent

Example:
    >>> extractor = ContextExtractor()
    >>> entities = extractor.extract_entities("Check issue #123 in project/repo")
    >>> context = extractor.build_context_from_entities(entities)
    >>> print(context.issue_iid)  # 123
"""

import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, Tuple, Any, Pattern

from ..domain.models import ContentContext

logger = logging.getLogger(__name__)


@dataclass
class EntityMatch:
    """
    Represents an extracted entity with confidence score and metadata.
    
    This class encapsulates information about a single entity extracted from text,
    including its type, value, confidence score, surrounding context, and position
    within the original text.
    
    Attributes:
        entity_type (str): Type of entity (e.g., 'project_id', 'issue_number')
        value (str): Extracted value of the entity
        confidence (float): Confidence score between 0.0 and 1.0
        context (str): Surrounding text context where entity was found
        position (int): Character position in original text
        
    Example:
        >>> match = EntityMatch(
        ...     entity_type='issue_number',
        ...     value='123',
        ...     confidence=0.9,
        ...     context='issue #123',
        ...     position=15
        ... )
    """
    entity_type: str
    value: str
    confidence: float
    context: str
    position: int


class ContextExtractor:
    """
    Advanced context extraction engine with synthetic NLP-like capabilities.
    
    provides intelligent extraction of GitLab-related entities from natural
    language text using regex patterns, URL parsing, and validation. It supports
    extraction of project IDs, issue numbers, merge request IDs, branch names,
    commit SHAs, and user mentions with confidence scoring.

    
    Attributes:
        MIN_PROJECT_ID_DIGITS (int): Minimum digits required for project ID recognition
        CONTEXT_BOOST_SCORE (float): Score boost for context-relevant matches
        MAX_CONFIDENCE_DIVISOR (float): Divisor for normalizing confidence scores
        MAX_SUGGESTIONS (int): Maximum number of tool suggestions to return
        MAX_TEXT_LENGTH (int): Maximum text length to prevent memory issues
        MAX_ENTITIES_PER_TYPE (int): Maximum entities to extract per type
        MAX_CONVERSATION_MESSAGES (int): Maximum conversation messages to process
        
    Example:
        >>> extractor = ContextExtractor()
        >>> entities = extractor.extract_entities("Fix issue #123 in project/repo")
        >>> context = extractor.build_context_from_entities(entities)
        >>> print(f"Project: {context.project_path}, Issue: {context.issue_iid}")
    """

    # Class constants for configuration and limits
    MIN_PROJECT_ID_DIGITS = 4
    CONTEXT_BOOST_SCORE = 0.5
    MAX_CONFIDENCE_DIVISOR = 3.0
    MAX_SUGGESTIONS = 5
    MAX_TEXT_LENGTH = 50000  # Prevent memory issues
    MAX_ENTITIES_PER_TYPE = 20  # Prevent excessive extraction
    MAX_CONVERSATION_MESSAGES = 100  # Limit conversation history

    def __init__(self):
        """
        Initialize the context extractor with compiled regex patterns.
        
        Builds and compiles all regex patterns for entity extraction, including
        URL patterns for GitLab-specific parsing. Handles compilation errors
        gracefully to prevent initialization failures.
        
        Raises:
            No exceptions are raised. Compilation errors are logged and handled
            by falling back to empty pattern sets.
            
        Example:
            >>> extractor = ContextExtractor()
            >>> # Extractor is ready for use even if some patterns fail to compile
        """
        try:
            self._compiled_patterns = self._build_compiled_patterns()
            self._url_patterns = self._build_url_patterns()
        except Exception as e:
            logger.error(f"Failed to initialize ContextExtractor: {e}")
            # Fallback to empty patterns to prevent server crash
            self._compiled_patterns = {}
            self._url_patterns = []

    def _build_compiled_patterns(self) -> Dict[str, List[Tuple[Pattern, float]]]:
        """
        Build and compile regex patterns for entity extraction.
        
        Creates a set of regex patterns for identifying different
        types of GitLab entities in natural language text. Each pattern is
        associated with a confidence score indicating its reliability.
        
        Returns:
            Dict[str, List[Tuple[Pattern, float]]]: Dictionary mapping entity types
            to lists of compiled regex patterns with confidence scores.
            
        Example:
            >>> patterns = extractor._build_compiled_patterns()
            >>> print(list(patterns.keys()))
            ['project_id', 'project_path', 'issue_number', ...]
        """
        raw_patterns = {
            'project_id': [
                (r'\bproject\s+(?:id\s+)?(\d+)\b', 0.9),
                (r'\bid\s*[:\-=]\s*(\d+)', 0.8),
                (rf'\b(\d{{{self.MIN_PROJECT_ID_DIGITS},}})\b', 0.6),
            ],
            'project_path': [
                (r'\b([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)\b', 0.8),
                (r'project\s+([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)', 0.9),
                (r'repo(?:sitory)?\s+([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)', 0.9),
            ],
            'issue_number': [
                (r'issue\s+#?(\d+)', 0.9),
                (r'#(\d+)', 0.7),
                (r'bug\s+(\d+)', 0.8),
                (r'ticket\s+(\d+)', 0.8),
            ],
            'mr_number': [
                (r'merge\s+request\s+!?(\d+)', 0.9),
                (r'MR\s+!?(\d+)', 0.9),
                (r'!(\d+)', 0.7),
                (r'pull\s+request\s+(\d+)', 0.8),
            ],
            'branch_name': [
                (r'branch\s+([a-zA-Z0-9_./\-]+)', 0.9),
                (r'on\s+([a-zA-Z0-9_./\-]+)\s+branch', 0.8),
                (r'feature/([a-zA-Z0-9_.\-]+)', 0.8),
                (r'bugfix/([a-zA-Z0-9_.\-]+)', 0.8),
                (r'hotfix/([a-zA-Z0-9_.\-]+)', 0.8),
                (r'release/([a-zA-Z0-9_.\-]+)', 0.8),
            ],
            'commit_sha': [
                (r'commit\s+([a-f0-9]{7,40})', 0.9),
                (r'\b([a-f0-9]{7,40})\b', 0.6),
            ],
            'user_mention': [
                (r'@([a-zA-Z0-9_.-]+)', 0.9),
                (r'user\s+([a-zA-Z0-9_.-]+)', 0.7),
                (r'assigned\s+to\s+([a-zA-Z0-9_.-]+)', 0.8),
                (r'author\s+([a-zA-Z0-9_.-]+)', 0.7),
                (r'reviewer\s+([a-zA-Z0-9_.-]+)', 0.8),
            ]
        }

        # Compile patterns with error handling
        compiled = {}
        for entity_type, patterns in raw_patterns.items():
            compiled_patterns = []
            for pattern, confidence in patterns:
                try:
                    compiled_pattern = re.compile(pattern, re.IGNORECASE)
                    compiled_patterns.append((compiled_pattern, confidence))
                except re.error as e:
                    logger.warning(f"Failed to compile pattern '{pattern}' for {entity_type}: {e}")
                    continue

            if compiled_patterns:  # Only add if we have valid patterns
                compiled[entity_type] = compiled_patterns

        return compiled

    def _build_url_patterns(self) -> List[Tuple[Pattern, str, float]]:
        """
        Build URL parsing patterns for GitLab-specific URLs.
        
        Creates regex patterns specifically designed to parse GitLab URLs and
        extract project paths, issue numbers, merge request IDs, commit SHAs,
        and branch names from various GitLab URL formats.
        
        Returns:
            List[Tuple[Pattern, str, float]]: List of tuples containing compiled
            regex patterns, URL type identifiers, and confidence scores.
            
        Example:
            >>> patterns = extractor._build_url_patterns()
            >>> # Patterns can parse URLs like:
            >>> # https://gitlab.com/namespace/project/-/issues/123
            >>> # https://gitlab.com/namespace/project/-/merge_requests/456
        """
        raw_patterns = [
            (r'https?://[^/\s]+/([^/\s]+/[^/\s]+)/-/issues/(\d+)', 'issue_url', 0.95),
            (r'https?://[^/\s]+/([^/\s]+/[^/\s]+)/-/merge_requests/(\d+)', 'mr_url', 0.95),
            (r'https?://[^/\s]+/([^/\s]+/[^/\s]+)/-/commit/([a-f0-9]{7,40})', 'commit_url', 0.95),
            (r'https?://[^/\s]+/([^/\s]+/[^/\s]+)/-/tree/([^/\s]+)', 'branch_url', 0.9),
            (r'https?://[^/\s]+/([^/\s]+/[^/\s]+)', 'project_url', 0.8),
        ]

        compiled_patterns = []
        for pattern, url_type, confidence in raw_patterns:
            try:
                compiled_pattern = re.compile(pattern, re.IGNORECASE)
                compiled_patterns.append((compiled_pattern, url_type, confidence))
            except re.error as e:
                logger.warning(f"Failed to compile URL pattern '{pattern}': {e}")
                continue

        return compiled_patterns

    def _safe_text_truncate(self, text: str) -> str:
        """
        Safely truncate text to prevent memory exhaustion attacks.
        
        Validates input text and truncates it to a safe length to prevent
        memory issues when processing extremely large inputs. Also handles
        type validation to ensure the input is a string.
        
        Args:
            text (str): Input text to truncate
            
        Returns:
            str: Truncated text or empty string if input is invalid
            
        Example:
            >>> extractor = ContextExtractor()
            >>> safe_text = extractor._safe_text_truncate("x" * 100000)
            >>> len(safe_text) <= extractor.MAX_TEXT_LENGTH
            True
        """
        if not isinstance(text, str):
            return ""

        if len(text) > self.MAX_TEXT_LENGTH:
            logger.warning(f"Text truncated from {len(text)} to {self.MAX_TEXT_LENGTH} characters")
            return text[:self.MAX_TEXT_LENGTH]

        return text

    def _extract_from_urls(self, text: str) -> List[EntityMatch]:
        """
        Extract entities from GitLab URLs with high confidence scoring.
        
        Parses GitLab URLs to extract project paths, issue numbers, merge request
        IDs, commit SHAs, and branch names. URL-based extraction typically has
        higher confidence than text-based extraction since URLs provide structured
        and unambiguous context.
        
        Args:
            text (str): Input text containing potential GitLab URLs
            
        Returns:
            List[EntityMatch]: List of entities extracted from URLs, each with
            high confidence scores (0.8-0.95)
            
            
        Example:
            >>> extractor = ContextExtractor()
            >>> text = "Check https://gitlab.com/namespace/project/-/issues/123"
            >>> entities = extractor._extract_from_urls(text)
            >>> len(entities)  # Should find project_path and issue_number
            2
        """
        if not text or not self._url_patterns:
            return []

        entities = []
        text = self._safe_text_truncate(text)

        try:
            for pattern, url_type, confidence in self._url_patterns:
                try:
                    matches = list(pattern.finditer(text))
                    # Limit matches to prevent excessive processing
                    for match in matches[:self.MAX_ENTITIES_PER_TYPE]:
                        if not match.groups():
                            continue

                        project_path = match.group(1) if match.lastindex >= 1 else None
                        if not project_path:
                            continue

                        entities.append(EntityMatch(
                            entity_type='project_path',
                            value=project_path,
                            confidence=confidence,
                            context=match.group(0),
                            position=match.start()
                        ))

                        # Extract additional entities based on URL type
                        if url_type == 'issue_url' and match.lastindex >= 2:
                            entities.append(EntityMatch(
                                entity_type='issue_number',
                                value=match.group(2),
                                confidence=confidence,
                                context=match.group(0),
                                position=match.start()
                            ))
                        elif url_type == 'mr_url' and match.lastindex >= 2:
                            entities.append(EntityMatch(
                                entity_type='mr_number',
                                value=match.group(2),
                                confidence=confidence,
                                context=match.group(0),
                                position=match.start()
                            ))
                        elif url_type == 'commit_url' and match.lastindex >= 2:
                            entities.append(EntityMatch(
                                entity_type='commit_sha',
                                value=match.group(2),
                                confidence=confidence,
                                context=match.group(0),
                                position=match.start()
                            ))
                        elif url_type == 'branch_url' and match.lastindex >= 2:
                            entities.append(EntityMatch(
                                entity_type='branch_name',
                                value=match.group(2),
                                confidence=confidence,
                                context=match.group(0),
                                position=match.start()
                            ))

                except Exception as e:
                    logger.warning(f"Error processing URL pattern {url_type}: {e}")
                    continue

        except Exception as e:
            logger.error(f"Critical error in URL extraction: {e}")
            return []

        return entities

    def _validate_entity(self, entity_type: str, value: str) -> bool:
        """
        Validate extracted entity values with checks.
        
        Performs type-specific validation on extracted entity values to ensure
        they conform to expected formats and ranges. This prevents invalid or
        malicious data from being processed further in the pipeline.
        
        Args:
            entity_type (str): Type of entity to validate
            value (str): Entity value to validate
            
        Returns:
            bool: True if entity is valid, False otherwise
            
            
        Example:
            >>> extractor = ContextExtractor()
            >>> extractor._validate_entity('issue_number', '123')
            True
            >>> extractor._validate_entity('issue_number', 'invalid')
            False
        """
        if not value or not isinstance(value, str):
            return False

        # Length checks to prevent abuse
        if len(value) > 1000:  # Reasonable max length
            return False

        try:
            validators = {
                'project_id': lambda v: v.isdigit() and len(v) >= self.MIN_PROJECT_ID_DIGITS and int(v) > 0,
                'issue_number': lambda v: v.isdigit() and 0 < int(v) < 1000000,  # Reasonable range
                'mr_number': lambda v: v.isdigit() and 0 < int(v) < 1000000,
                'commit_sha': lambda v: 7 <= len(v) <= 40 and all(c in '0123456789abcdef' for c in v.lower()),
                'project_path': lambda v: '/' in v and 2 <= len(v.split('/')) <= 10 and all(
                    part for part in v.split('/')),
                'branch_name': lambda v: 0 < len(v) <= 255 and not v.startswith('/') and not v.endswith('/'),
                'user_mention': lambda v: 0 < len(v) <= 100 and v.replace('_', '').replace('-', '').replace('.',
                                                                                                            '').isalnum(),
            }

            validator = validators.get(entity_type)
            if validator:
                return validator(value)

            return True  # Default to valid for unknown types

        except (ValueError, TypeError, AttributeError) as e:
            logger.debug(f"Validation error for {entity_type}='{value}': {e}")
            return False

    def extract_entities(self, text: str) -> List[EntityMatch]:
        """
        Extract all entities from text with confidence scores and validation.
        
        This is the main entry point for entity extraction. It combines URL-based
        extraction (high confidence) with pattern-based extraction (variable confidence)
        to identify GitLab-related entities in natural language text.
        
        The method implements error handling, input validation, and
        resource limits to ensure robust operation even with malformed or malicious input.
        
        Args:
            text (str): Input text to analyze for entities
            
        Returns:
            List[EntityMatch]: List of unique, validated entities sorted by confidence
            and position, with duplicates removed
            
            
        Example:
            >>> extractor = ContextExtractor()
            >>> text = "Fix issue #123 in project/repo on feature/branch"
            >>> entities = extractor.extract_entities(text)
            >>> for entity in entities:
            ...     print(f"{entity.entity_type}: {entity.value} ({entity.confidence})")
            issue_number: 123 (0.7)
            project_path: project/repo (0.8)
            branch_name: branch (0.8)
        """
        if not text or not isinstance(text, str) or not text.strip():
            return []

        try:
            text = self._safe_text_truncate(text)
            entities = []

            # First extract from URLs (highest confidence)
            try:
                url_entities = self._extract_from_urls(text)
                entities.extend(url_entities)
            except Exception as e:
                logger.warning(f"URL extraction failed: {e}")

            # Then extract from patterns
            for entity_type, patterns in self._compiled_patterns.items():
                entity_count = 0

                for pattern, confidence in patterns:
                    if entity_count >= self.MAX_ENTITIES_PER_TYPE:
                        break

                    try:
                        for match in pattern.finditer(text):
                            if entity_count >= self.MAX_ENTITIES_PER_TYPE:
                                break

                            if not match.groups():
                                continue

                            value = match.group(1)

                            # Validate entity
                            if not self._validate_entity(entity_type, value):
                                continue

                            entities.append(EntityMatch(
                                entity_type=entity_type,
                                value=value,
                                confidence=confidence,
                                context=match.group(0),
                                position=match.start()
                            ))
                            entity_count += 1

                    except Exception as e:
                        logger.warning(f"Pattern matching failed for {entity_type}: {e}")
                        continue

            # Remove duplicates and sort by confidence
            return self._deduplicate_entities(entities)

        except Exception as e:
            logger.error(f"Critical error in entity extraction: {e}")
            return []

    def _deduplicate_entities(self, entities: List[EntityMatch]) -> List[EntityMatch]:
        """
        Remove duplicate entities and sort by confidence and position.
        
        Processes a list of extracted entities to remove duplicates based on
        entity type and value (case-insensitive). Maintains the highest confidence
        entity when duplicates are found and sorts results for optimal processing.
        
        Args:
            entities (List[EntityMatch]): Raw list of extracted entities
            
        Returns:
            List[EntityMatch]: Deduplicated and sorted list of entities
            
            
        Example:
            >>> entities = [
            ...     EntityMatch('issue_number', '123', 0.7, '#123', 10),
            ...     EntityMatch('issue_number', '123', 0.9, 'issue 123', 5)
            ... ]
            >>> unique = extractor._deduplicate_entities(entities)
            >>> len(unique)  # Should be 1 (higher confidence kept)
            1
        """
        if not entities:
            return []

        try:
            seen = set()
            unique_entities = []

            # Sort by confidence first
            sorted_entities = sorted(entities, key=lambda x: (-x.confidence, x.position))

            for entity in sorted_entities:
                try:
                    key = (entity.entity_type, entity.value.lower())
                    if key not in seen:
                        seen.add(key)
                        unique_entities.append(entity)
                except (AttributeError, TypeError) as e:
                    logger.debug(f"Error processing entity {entity}: {e}")
                    continue

            return unique_entities

        except Exception as e:
            logger.error(f"Error in deduplication: {e}")
            return entities  # Return original if deduplication fails

    def build_context_from_entities(self, entities: List[EntityMatch]) -> ContentContext:
        """
        Build a ContentContext object from extracted entities.
        
        Converts a list of EntityMatch objects into a structured ContentContext
        that can be used by other components of the system. This method handles
        entity prioritization, type conversion, and error recovery to ensure
        a valid context is always returned.
        
        Args:
            entities (List[EntityMatch]): List of extracted entities to process
            
        Returns:
            ContentContext: Structured context object with populated fields,
            or empty context if no valid entities are provided
            
            
        Example:
            >>> entities = [
            ...     EntityMatch('project_path', 'ns/repo', 0.9, 'project ns/repo', 0),
            ...     EntityMatch('issue_number', '123', 0.8, '#123', 15)
            ... ]
            >>> context = extractor.build_context_from_entities(entities)
            >>> print(f"Project: {context.project_path}, Issue: {context.issue_iid}")
            Project: ns/repo, Issue: 123
        """
        if not entities:
            return ContentContext()

        try:
            context = ContentContext()

            # Use highest confidence entities, but collect all references
            entity_map = {}
            all_user_mentions = []
            all_issue_refs = []
            all_mr_refs = []

            for entity in entities:
                if not isinstance(entity, EntityMatch):
                    continue

                try:
                    # Keep highest confidence for single-value fields
                    if entity.entity_type not in entity_map or entity.confidence > entity_map[
                        entity.entity_type].confidence:
                        entity_map[entity.entity_type] = entity

                    # Collect all references for multi-value fields
                    if entity.entity_type == 'user_mention' and entity.value:
                        all_user_mentions.append(entity.value)
                    elif entity.entity_type == 'issue_number' and entity.value:
                        all_issue_refs.append(f"#{entity.value}")
                    elif entity.entity_type == 'mr_number' and entity.value:
                        all_mr_refs.append(f"!{entity.value}")

                except (AttributeError, TypeError) as e:
                    logger.debug(f"Error processing entity {entity}: {e}")
                    continue

            # Map entities to context fields with error handling
            if 'project_id' in entity_map:
                try:
                    project_id = int(entity_map['project_id'].value)
                    if project_id > 0:
                        context.project_id = project_id
                except (ValueError, TypeError, OverflowError) as e:
                    logger.warning(f"Invalid project_id: {entity_map['project_id'].value} - {e}")

            if 'project_path' in entity_map:
                try:
                    project_path = str(entity_map['project_path'].value).strip()
                    if project_path and '/' in project_path:
                        context.project_path = project_path
                except (AttributeError, TypeError) as e:
                    logger.warning(f"Invalid project_path: {entity_map['project_path'].value} - {e}")

            if 'issue_number' in entity_map:
                try:
                    issue_iid = int(entity_map['issue_number'].value)
                    if issue_iid > 0:
                        context.issue_iid = issue_iid
                except (ValueError, TypeError, OverflowError) as e:
                    logger.warning(f"Invalid issue_number: {entity_map['issue_number'].value} - {e}")

            if 'mr_number' in entity_map:
                try:
                    mr_iid = int(entity_map['mr_number'].value)
                    if mr_iid > 0:
                        context.mr_iid = mr_iid
                except (ValueError, TypeError, OverflowError) as e:
                    logger.warning(f"Invalid mr_number: {entity_map['mr_number'].value} - {e}")

            if 'branch_name' in entity_map:
                try:
                    branch_name = str(entity_map['branch_name'].value).strip()
                    if branch_name:
                        context.branch_name = branch_name
                except (AttributeError, TypeError) as e:
                    logger.warning(f"Invalid branch_name: {entity_map['branch_name'].value} - {e}")

            if 'commit_sha' in entity_map:
                try:
                    commit_sha = str(entity_map['commit_sha'].value).strip().lower()
                    if commit_sha and len(commit_sha) >= 7:
                        context.commit_sha = commit_sha
                except (AttributeError, TypeError) as e:
                    logger.warning(f"Invalid commit_sha: {entity_map['commit_sha'].value} - {e}")

            # Set multi-value fields (remove duplicates safely)
            try:
                context.user_mentions = list(dict.fromkeys(filter(None, all_user_mentions)))
                context.issue_references = list(dict.fromkeys(filter(None, all_issue_refs)))
                context.mr_references = list(dict.fromkeys(filter(None, all_mr_refs)))
            except (TypeError, AttributeError) as e:
                logger.warning(f"Error setting multi-value fields: {e}")
                context.user_mentions = []
                context.issue_references = []
                context.mr_references = []

            return context

        except Exception as e:
            logger.error(f"Critical error building context: {e}")
            return ContentContext()  # Return empty context instead of crashing

    @lru_cache(maxsize=128)
    def _extract_context_from_conversation_cached(self, messages_tuple: Tuple[str, ...]) -> ContentContext:
        """Extract context from a conversation history (cached implementation)."""
        try:
            if not messages_tuple:
                return ContentContext()

            # Limit message count to prevent memory issues
            limited_messages = messages_tuple[:self.MAX_CONVERSATION_MESSAGES]
            combined_text = " ".join(limited_messages)

            entities = self.extract_entities(combined_text)
            return self.build_context_from_entities(entities)

        except Exception as e:
            logger.error(f"Error in cached conversation extraction: {e}")
            return ContentContext()

    def extract_context_from_conversation(self, messages: List[str]) -> ContentContext:
        """Extract context from a conversation history."""
        if not messages or not isinstance(messages, list):
            return ContentContext()

        try:
            # Filter out None/empty messages and convert to strings
            valid_messages = []
            for msg in messages:
                if msg and isinstance(msg, str) and msg.strip():
                    valid_messages.append(str(msg).strip())

            if not valid_messages:
                return ContentContext()

            # Convert to tuple for caching
            return self._extract_context_from_conversation_cached(tuple(valid_messages))

        except Exception as e:
            logger.error(f"Error in conversation extraction: {e}")
            return ContentContext()

    def enrich_context_with_intent(self, context: ContentContext, query: str) -> ContentContext:
        """Enrich context by analyzing user intent."""
        if not context or not query or not isinstance(query, str):
            return context or ContentContext()

        try:
            query_lower = query.lower().strip()
            if not query_lower:
                return context

            # Detect action intent and boost relevant context
            action_indicators = {
                'list': ['list', 'show', 'get all', 'find all'],
                'get': ['get', 'show me', 'details', 'info'],
                'create': ['create', 'new', 'add', 'make'],
                'update': ['update', 'change', 'modify', 'edit'],
                'delete': ['delete', 'remove', 'close'],
            }

            detected_actions = []
            for action, indicators in action_indicators.items():
                if any(indicator in query_lower for indicator in indicators):
                    detected_actions.append(action)

            # Future enhancement: adjust context confidence based on detected actions
            # For now, just return the original context
            return context

        except Exception as e:
            logger.error(f"Error enriching context with intent: {e}")
            return context or ContentContext()

    def suggest_missing_context(self, context: ContentContext, intended_action: str) -> List[str]:
        """Suggest what context information might be missing for an action."""
        if not context or not intended_action or not isinstance(intended_action, str):
            return []

        try:
            suggestions = []

            action_requirements = {
                'get_project': ['project_id', 'project_path'],
                'get_issue': ['project_id', 'issue_iid'],
                'get_merge_request': ['project_id', 'mr_iid'],
                'get_commit': ['project_id', 'commit_sha'],
                'get_branch': ['project_id', 'branch_name'],
                'list_issues': ['project_id'],
                'list_merge_requests': ['project_id'],
                'search': ['project_id'],
            }

            intended_action_clean = intended_action.strip().lower()
            if intended_action_clean not in action_requirements:
                return []

            required = action_requirements[intended_action_clean]

            for req in required:
                try:
                    value = getattr(context, req, None)
                    if not value:
                        suggestion_map = {
                            'project_id': "Please provide the project ID or project path (e.g., 'namespace/project-name')",
                            'project_path': "Please provide the project path (e.g., 'namespace/project-name')",
                            'issue_iid': "Please provide the issue number (e.g., '#123')",
                            'mr_iid': "Please provide the merge request number (e.g., '!456')",
                            'commit_sha': "Please provide the commit SHA (e.g., 'abc123def')",
                            'branch_name': "Please provide the branch name (e.g., 'feature/new-feature')",
                        }

                        suggestion = suggestion_map.get(req)
                        if suggestion:
                            suggestions.append(suggestion)

                except (AttributeError, TypeError) as e:
                    logger.debug(f"Error checking requirement {req}: {e}")
                    continue

            return suggestions

        except Exception as e:
            logger.error(f"Error suggesting missing context: {e}")
            return []


class ToolSuggester:
    """Suggests appropriate tools based on context and intent."""

    def __init__(self):
        try:
            self.tool_keywords = {
                'projects': ['project', 'repo', 'repository', 'list projects', 'find project'],
                'issues': ['issue', 'bug', 'ticket', 'problem', 'list issues'],
                'merge_requests': ['merge request', 'MR', 'pull request', 'PR', 'review'],
                'pipelines': ['pipeline', 'CI', 'build', 'deploy', 'job'],
                'commits': ['commit', 'change', 'diff', 'history'],
                'branches': ['branch', 'feature', 'develop', 'main'],
                'search': ['search', 'find', 'look for', 'query'],
                'users': ['user', 'member', 'contributor', 'assignee'],
                'labels': ['label', 'tag', 'category'],
                'milestones': ['milestone', 'version', 'release'],
            }

            self.action_keywords = {
                'list': ['list', 'show all', 'get all', 'find all'],
                'get': ['get', 'show', 'details', 'info about'],
                'create': ['create', 'new', 'add', 'make'],
                'update': ['update', 'change', 'modify', 'edit'],
                'delete': ['delete', 'remove', 'close'],
                'search': ['search', 'find', 'look for', 'query'],
            }
        except Exception as e:
            logger.error(f"Failed to initialize ToolSuggester: {e}")
            self.tool_keywords = {}
            self.action_keywords = {}

    def _calculate_keyword_score(self, query: str, keywords: List[str]) -> float:
        """Calculate keyword match score for a query."""
        if not query or not keywords or not isinstance(query, str):
            return 0.0

        try:
            query_lower = query.lower().strip()
            if not query_lower:
                return 0.0

            score = 0.0

            for keyword in keywords:
                if not isinstance(keyword, str):
                    continue

                keyword_lower = keyword.lower()
                if keyword_lower in query_lower:
                    # Exact phrase match gets higher score
                    if keyword_lower == query_lower:
                        score += 2.0
                    else:
                        score += 1.0

            return score

        except Exception as e:
            logger.debug(f"Error calculating keyword score: {e}")
            return 0.0

    def _get_context_boost(self, category: str, context: ContentContext) -> float:
        """Calculate context-based boost for tool categories."""
        if not category or not context:
            return 0.0

        try:
            boost = 0.0

            # Project context boosts project-specific tools
            if context.project_id or context.project_path:
                if category in ['issues', 'merge_requests', 'pipelines', 'commits', 'branches']:
                    boost += ContextExtractor.CONTEXT_BOOST_SCORE

            # Specific entity context gives high boost
            if context.issue_iid and category == 'issues':
                boost += 2.0
            elif context.mr_iid and category == 'merge_requests':
                boost += 2.0
            elif context.commit_sha and category == 'commits':
                boost += 2.0
            elif context.branch_name and category == 'branches':
                boost += 2.0

            # User mentions boost user-related tools
            if context.user_mentions and category == 'users':
                boost += 1.0

            return boost

        except Exception as e:
            logger.debug(f"Error calculating context boost: {e}")
            return 0.0

    def suggest_tools(self, query: str, context: ContentContext) -> List[Dict[str, Any]]:
        """Suggest appropriate tools based on query and context."""
        if not query or not isinstance(query, str) or not query.strip():
            return []

        try:
            suggestions = []

            # Score tools based on keyword matches
            tool_scores = {}
            for category, keywords in self.tool_keywords.items():
                try:
                    score = self._calculate_keyword_score(query, keywords)
                    if score > 0:
                        tool_scores[category] = score
                except Exception as e:
                    logger.debug(f"Error scoring category {category}: {e}")
                    continue

            # Add action-based scoring
            for action, keywords in self.action_keywords.items():
                try:
                    action_score = self._calculate_keyword_score(query, keywords)
                    if action_score > 0:
                        # Boost relevant categories based on action
                        if action == 'list':
                            for category in ['projects', 'issues', 'merge_requests']:
                                tool_scores[category] = tool_scores.get(category, 0) + action_score * 0.5
                        elif action == 'search':
                            tool_scores['search'] = tool_scores.get('search', 0) + action_score
                except Exception as e:
                    logger.debug(f"Error processing action {action}: {e}")
                    continue

            # Apply context boosts
            if context:
                for category in tool_scores:
                    try:
                        context_boost = self._get_context_boost(category, context)
                        tool_scores[category] += context_boost
                    except Exception as e:
                        logger.debug(f"Error applying context boost for {category}: {e}")
                        continue

            # Convert to suggestions with detailed reasoning
            for category, score in sorted(tool_scores.items(), key=lambda x: x[1], reverse=True):
                try:
                    confidence = min(score / ContextExtractor.MAX_CONFIDENCE_DIVISOR, 1.0)

                    # Build reason string
                    reasons = []
                    if self._calculate_keyword_score(query, self.tool_keywords.get(category, [])) > 0:
                        reasons.append(f"matches {category} keywords")

                    context_boost = self._get_context_boost(category, context) if context else 0
                    if context_boost > 0:
                        reasons.append("relevant context available")

                    suggestions.append({
                        'category': category,
                        'confidence': round(max(0.0, confidence), 2),
                        'reason': " and ".join(reasons) if reasons else f"related to {category}",
                        'score': round(max(0.0, score), 2)
                    })

                except Exception as e:
                    logger.debug(f"Error creating suggestion for {category}: {e}")
                    continue

            return suggestions[:ContextExtractor.MAX_SUGGESTIONS]

        except Exception as e:
            logger.error(f"Error suggesting tools: {e}")
            return []
