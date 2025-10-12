"""
Smart URL and ID deduction from various GitLab contexts.

provides intelligent extraction and deduction of GitLab entities from URLs,
text patterns, and contextual information. It supports parsing GitLab URLs to extract
project paths, issue numbers, merge request IDs, commit SHAs, and other relevant
information with confidence scoring.


Classes:
    DeducedInfo: Container for deduced GitLab entity information
    URLDeducer: Main URL parsing and entity deduction engine
    ContextualDeducer: Context-aware information deduction from conversation history

Example:
    >>> deducer = URLDeducer()
    >>> info = deducer.deduce_from_url("https://gitlab.com/namespace/project/-/issues/123")
    >>> print(f"Project: {info.project_path}, Issue: {info.issue_iid}")
    Project: namespace/project, Issue: 123
"""

import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional, Dict, Any, List, Tuple
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


@dataclass
class DeducedInfo:
    """
    Container for information deduced from URLs or text patterns.
    
    This class encapsulates all the GitLab-related information that can be
    extracted from URLs, text references, or contextual analysis. Each piece
    of information includes confidence scoring to indicate reliability.
    
    Attributes:
        project_id (Optional[int]): GitLab project ID (numeric)
        project_path (Optional[str]): Project path (namespace/project)
        issue_iid (Optional[int]): Issue internal ID
        mr_iid (Optional[int]): Merge request internal ID
        commit_sha (Optional[str]): Git commit SHA (7-40 characters)
        branch_name (Optional[str]): Git branch name
        file_path (Optional[str]): File path within repository
        line_number (Optional[int]): Specific line number in file
        confidence (float): Confidence score (0.0-1.0)
        source (str): Source text or URL where information was found
        
    Example:
        >>> info = DeducedInfo(
        ...     project_path="namespace/project",
        ...     issue_iid=123,
        ...     confidence=0.95,
        ...     source="https://gitlab.com/namespace/project/-/issues/123"
        ... )
    """
    project_id: Optional[int] = None
    project_path: Optional[str] = None
    issue_iid: Optional[int] = None
    mr_iid: Optional[int] = None
    commit_sha: Optional[str] = None
    branch_name: Optional[str] = None
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    confidence: float = 0.0
    source: str = ""


class URLDeducer:
    """
    Advanced GitLab URL parsing and entity deduction engine.
    
    provides parsing of GitLab URLs and text patterns
    to extract project information, issue numbers, merge request IDs, commit SHAs,
    and other GitLab entities. It uses regex patterns with confidence scoring
    to provide reliable entity extraction.
    
    Attributes:
        MAX_TEXT_LENGTH (int): Maximum text length to prevent memory issues
        MAX_URL_LENGTH (int): Maximum URL length for processing
        MAX_RESULTS_PER_SEARCH (int): Maximum results for fuzzy searches
        
    Example:
        >>> deducer = URLDeducer()
        >>> info = deducer.deduce_from_url("https://gitlab.com/ns/proj/-/issues/123")
        >>> print(f"Confidence: {info.confidence}, Issue: {info.issue_iid}")
        Confidence: 0.95, Issue: 123
    """

    # Class constants for limits and configuration
    MAX_TEXT_LENGTH = 100000  # Prevent memory exhaustion
    MAX_URL_LENGTH = 2048  # Reasonable URL length limit
    MAX_RESULTS_PER_SEARCH = 20  # Limit search results

    def __init__(self):
        """
        Initialize the URL deducer with compiled GitLab patterns.
        
        Builds and compiles regex patterns for various GitLab URL formats
        with associated confidence scores. Handles compilation errors gracefully
        to ensure the deducer remains functional.
        
        Raises:
            No exceptions are raised. Pattern compilation errors are logged
            and handled by falling back to empty pattern sets.
        """
        try:
            self.gitlab_patterns = self._build_gitlab_patterns()
        except Exception as e:
            logger.error(f"Failed to initialize URLDeducer: {e}")
            self.gitlab_patterns = []

    def _build_gitlab_patterns(self) -> List[Tuple[str, str, float]]:
        """
        Build GitLab URL patterns with entity types and confidence scores.
        
        Creates regex patterns for parsing various GitLab URL formats including
        projects, issues, merge requests, commits, files, pipelines, and jobs.
        Each pattern is associated with an entity type and confidence score.
        
        Returns:
            List[Tuple[str, str, float]]: List of tuples containing regex pattern,
            entity type identifier, and confidence score (0.0-1.0).
            
            
        Example:
            >>> patterns = deducer._build_gitlab_patterns()
            >>> # Returns patterns like:
            >>> # ('https?://[^/]+/([^/]+/[^/]+)/-/issues/(\\d+)', 'issue', 0.95)
        """
        return [
            # Project URLs (most specific first)
            (r'https?://[^/]+/([^/]+/[^/]+)/-/tree/([^/?#]+)', 'project_branch', 0.9),
            (r'https?://[^/]+/([^/]+/[^/]+)/?$', 'project', 0.8),

            # Issue URLs
            (r'https?://[^/]+/([^/]+/[^/]+)/-/issues/(\d+)', 'issue', 0.95),

            # Merge Request URLs
            (r'https?://[^/]+/([^/]+/[^/]+)/-/merge_requests/(\d+)', 'merge_request', 0.95),

            # Commit URLs
            (r'https?://[^/]+/([^/]+/[^/]+)/-/commit/([a-f0-9]{7,40})', 'commit', 0.95),

            # File URLs with optional line numbers
            (r'https?://[^/]+/([^/]+/[^/]+)/-/blob/([^/]+)/(.+?)(?:#L(\d+))?$', 'file', 0.9),

            # Pipeline URLs
            (r'https?://[^/]+/([^/]+/[^/]+)/-/pipelines/(\d+)', 'pipeline', 0.9),

            # Job URLs
            (r'https?://[^/]+/([^/]+/[^/]+)/-/jobs/(\d+)', 'job', 0.9),

            # Wiki URLs
            (r'https?://[^/]+/([^/]+/[^/]+)/-/wikis/(.+)', 'wiki', 0.85),

            # Release URLs
            (r'https?://[^/]+/([^/]+/[^/]+)/-/releases/(.+)', 'release', 0.85),
        ]

    def _validate_url(self, url: str) -> bool:
        """
        Validate URL format and length for security and performance.
        
        Performs basic validation on URLs to ensure they are properly formatted
        and within reasonable length limits to prevent abuse and performance issues.
        
        Args:
            url (str): URL to validate
            
        Returns:
            bool: True if URL is valid and safe to process, False otherwise
            
            
        Example:
            >>> deducer = URLDeducer()
            >>> deducer._validate_url("https://gitlab.com/ns/proj")
            True
            >>> deducer._validate_url("not-a-url")
            False
        """
        if not url or not isinstance(url, str):
            return False

        # Length check
        if len(url) > self.MAX_URL_LENGTH:
            logger.warning(f"URL too long: {len(url)} characters")
            return False

        # Basic URL structure check
        try:
            parsed = urlparse(url.strip())
            return bool(parsed.scheme and parsed.netloc)
        except Exception as e:
            logger.debug(f"URL validation failed for '{url}': {e}")
            return False

    def _safe_int_conversion(self, value: str, field_name: str) -> Optional[int]:
        """
        Safely convert string to integer with error handling.
        
        Attempts to convert a string value to an integer with proper validation
        and error handling. Logs warnings for invalid conversions but doesn't
        raise exceptions to maintain system stability.
        
        Args:
            value (str): String value to convert
            field_name (str): Name of field being converted (for logging)
            
        Returns:
            Optional[int]: Converted integer value or None if conversion fails
            
            
        Example:
            >>> deducer = URLDeducer()
            >>> deducer._safe_int_conversion("123", "issue_iid")
            123
            >>> deducer._safe_int_conversion("invalid", "issue_iid")
            None
        """
        if not value or not isinstance(value, str):
            return None

        try:
            converted = int(value.strip())

            # Range validation for GitLab entities
            if field_name in ['issue_iid', 'mr_iid'] and (converted <= 0 or converted > 1000000):
                logger.warning(f"Invalid {field_name} value: {converted}")
                return None
            elif field_name == 'line_number' and (converted <= 0 or converted > 100000):
                logger.warning(f"Invalid {field_name} value: {converted}")
                return None

            return converted

        except (ValueError, TypeError, OverflowError) as e:
            logger.debug(f"Failed to convert {field_name} '{value}' to int: {e}")
            return None

    def deduce_from_url(self, url: str) -> Optional[DeducedInfo]:
        """
        Deduce GitLab information from a single URL with validation.
        
        Parses a GitLab URL to extract project information, entity IDs, and other
        relevant data. Uses pattern matching with confidence scoring to provide
        reliable entity extraction with proper error handling.
        
        Args:
            url (str): GitLab URL to parse and analyze
            
        Returns:
            Optional[DeducedInfo]: Deduced information with confidence score,
            or None if URL cannot be parsed or is invalid
            
            
        Example:
            >>> deducer = URLDeducer()
            >>> info = deducer.deduce_from_url("https://gitlab.com/ns/proj/-/issues/123")
            >>> print(f"Project: {info.project_path}, Issue: {info.issue_iid}")
            Project: ns/proj, Issue: 123
        """
        if not self._validate_url(url):
            return None

        try:
            # Clean and normalize URL
            clean_url = url.strip()

            for pattern, entity_type, confidence in self.gitlab_patterns:
                try:
                    match = re.match(pattern, clean_url, re.IGNORECASE)
                    if match:
                        return self._parse_match(match, entity_type, confidence, clean_url)
                except re.error as e:
                    logger.warning(f"Regex error with pattern {pattern}: {e}")
                    continue
                except Exception as e:
                    logger.debug(f"Error matching pattern {entity_type}: {e}")
                    continue

            logger.debug(f"No patterns matched URL: {clean_url}")
            return None

        except Exception as e:
            logger.error(f"Critical error in URL deduction: {e}")
            return None

    def _parse_match(self, match: re.Match, entity_type: str, confidence: float, source: str) -> DeducedInfo:
        """
        Parse regex match groups into structured DeducedInfo object.
        
        Converts regex match results into a properly structured DeducedInfo object
        with appropriate type conversions, validation, and error handling for each
        entity type.
        
        Args:
            match (re.Match): Regex match object with captured groups
            entity_type (str): Type of entity matched (e.g., 'issue', 'merge_request')
            confidence (float): Confidence score for this match
            source (str): Original source URL or text
            
        Returns:
            DeducedInfo: Structured information object with populated fields
            
            
        Example:
            >>> match = re.match(pattern, "https://gitlab.com/ns/proj/-/issues/123")
            >>> info = deducer._parse_match(match, 'issue', 0.95, url)
            >>> print(info.issue_iid)  # 123
        """
        try:
            info = DeducedInfo(confidence=confidence, source=source)
            groups = match.groups()

            if not groups:
                return info

            # Parse based on entity type with error handling
            if entity_type == 'project':
                info.project_path = self._validate_project_path(groups[0])

            elif entity_type == 'project_branch':
                info.project_path = self._validate_project_path(groups[0])
                if len(groups) > 1:
                    info.branch_name = self._validate_branch_name(groups[1])

            elif entity_type == 'issue':
                info.project_path = self._validate_project_path(groups[0])
                if len(groups) > 1:
                    info.issue_iid = self._safe_int_conversion(groups[1], 'issue_iid')

            elif entity_type == 'merge_request':
                info.project_path = self._validate_project_path(groups[0])
                if len(groups) > 1:
                    info.mr_iid = self._safe_int_conversion(groups[1], 'mr_iid')

            elif entity_type == 'commit':
                info.project_path = self._validate_project_path(groups[0])
                if len(groups) > 1:
                    info.commit_sha = self._validate_commit_sha(groups[1])

            elif entity_type == 'file':
                info.project_path = self._validate_project_path(groups[0])
                if len(groups) > 1:
                    info.branch_name = self._validate_branch_name(groups[1])
                if len(groups) > 2:
                    info.file_path = self._validate_file_path(groups[2])
                if len(groups) > 3 and groups[3]:
                    info.line_number = self._safe_int_conversion(groups[3], 'line_number')

            elif entity_type in ['pipeline', 'job']:
                info.project_path = self._validate_project_path(groups[0])
                # Additional fields could be added for pipeline/job IDs in the future

            elif entity_type == 'wiki':
                info.project_path = self._validate_project_path(groups[0])
                # Wiki page path could be stored in file_path for consistency
                if len(groups) > 1:
                    info.file_path = self._validate_file_path(groups[1])

            elif entity_type == 'release':
                info.project_path = self._validate_project_path(groups[0])
                # Release tag could be stored in branch_name for consistency
                if len(groups) > 1:
                    info.branch_name = self._validate_branch_name(groups[1])

            return info

        except Exception as e:
            logger.error(f"Error parsing match for {entity_type}: {e}")
            return DeducedInfo(confidence=0.0, source=source)

    def _validate_project_path(self, path: str) -> Optional[str]:
        """Validate and clean project path."""
        if not path or not isinstance(path, str):
            return None

        clean_path = path.strip()
        if not clean_path or '/' not in clean_path:
            return None

        # Basic validation for project path format
        parts = clean_path.split('/')
        if len(parts) < 2 or not all(part.strip() for part in parts):
            return None

        return clean_path

    def _validate_branch_name(self, branch: str) -> Optional[str]:
        """Validate and clean branch name."""
        if not branch or not isinstance(branch, str):
            return None

        clean_branch = branch.strip()
        if not clean_branch or len(clean_branch) > 255:
            return None

        return clean_branch

    def _validate_commit_sha(self, sha: str) -> Optional[str]:
        """Validate and clean commit SHA."""
        if not sha or not isinstance(sha, str):
            return None

        clean_sha = sha.strip().lower()
        if not (7 <= len(clean_sha) <= 40) or not all(c in '0123456789abcdef' for c in clean_sha):
            return None

        return clean_sha

    def _validate_file_path(self, path: str) -> Optional[str]:
        """Validate and clean file path."""
        if not path or not isinstance(path, str):
            return None

        clean_path = path.strip()
        if not clean_path or len(clean_path) > 4096:  # Reasonable file path limit
            return None

        return clean_path

    def deduce_from_text(self, text: str) -> List[DeducedInfo]:
        """
        Deduce GitLab information from free-form text with parsing.
        
        Analyzes text content to find GitLab URLs and text-based references
        (like project#123 or project!456) and extracts relevant entity information.
        Combines URL parsing with pattern matching for coverage.
        
        Args:
            text (str): Text content to analyze for GitLab references
            
        Returns:
            List[DeducedInfo]: List of deduced information objects, sorted by
            confidence score (highest first)
            
            
        Example:
            >>> deducer = URLDeducer()
            >>> text = "Check issue namespace/project#123 and MR project!456"
            >>> results = deducer.deduce_from_text(text)
            >>> len(results)  # Should find 2 references
            2
        """
        if not text or not isinstance(text, str):
            return []

        try:
            # Truncate text to prevent memory issues
            if len(text) > self.MAX_TEXT_LENGTH:
                logger.warning(f"Text truncated from {len(text)} to {self.MAX_TEXT_LENGTH} characters")
                text = text[:self.MAX_TEXT_LENGTH]

            results = []

            # Find and process URLs in text
            try:
                url_results = self._extract_urls_from_text(text)
                results.extend(url_results)
            except Exception as e:
                logger.warning(f"URL extraction from text failed: {e}")

            # Find GitLab references without full URLs
            try:
                ref_results = self._extract_references_from_text(text)
                results.extend(ref_results)
            except Exception as e:
                logger.warning(f"Reference extraction from text failed: {e}")

            # Deduplicate and sort by confidence
            return self._deduplicate_results(results)

        except Exception as e:
            logger.error(f"Critical error in text deduction: {e}")
            return []

    def _extract_urls_from_text(self, text: str) -> List[DeducedInfo]:
        """Extract and process URLs found in text."""
        results = []

        # Improved URL pattern that handles various edge cases
        url_pattern = r'https?://[^\s<>"\'`]+[^\s<>"\'`.,;!?)\]}]'

        try:
            urls = re.findall(url_pattern, text, re.IGNORECASE)

            for url in urls[:50]:  # Limit URLs processed to prevent abuse
                try:
                    deduced = self.deduce_from_url(url)
                    if deduced:
                        results.append(deduced)
                except Exception as e:
                    logger.debug(f"Error processing URL {url}: {e}")
                    continue

        except Exception as e:
            logger.warning(f"Error finding URLs in text: {e}")

        return results

    def _extract_references_from_text(self, text: str) -> List[DeducedInfo]:
        """Extract GitLab references without full URLs."""
        results = []

        # Enhanced patterns for various reference formats
        patterns = [
            (r'\b([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)#(\d+)', 'issue_ref', 0.8),
            (r'\b([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)!(\d+)', 'mr_ref', 0.8),
            (r'\b([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)@([a-f0-9]{7,40})', 'commit_ref', 0.8),
            (r'#(\d+)\s+in\s+([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)', 'issue_ref_reverse', 0.7),
            (r'!(\d+)\s+in\s+([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)', 'mr_ref_reverse', 0.7),
        ]

        for pattern, ref_type, confidence in patterns:
            try:
                matches = re.finditer(pattern, text, re.IGNORECASE)

                for match in matches:
                    try:
                        info = self._parse_text_reference(match, ref_type, confidence)
                        if info:
                            results.append(info)
                    except Exception as e:
                        logger.debug(f"Error parsing reference match: {e}")
                        continue

            except Exception as e:
                logger.warning(f"Error with pattern {ref_type}: {e}")
                continue

        return results

    def _parse_text_reference(self, match: re.Match, ref_type: str, confidence: float) -> Optional[DeducedInfo]:
        """Parse text-based GitLab references."""
        try:
            info = DeducedInfo(confidence=confidence, source=match.group(0))
            groups = match.groups()

            if not groups or len(groups) < 2:
                return None

            if ref_type == 'issue_ref':
                info.project_path = self._validate_project_path(groups[0])
                info.issue_iid = self._safe_int_conversion(groups[1], 'issue_iid')

            elif ref_type == 'mr_ref':
                info.project_path = self._validate_project_path(groups[0])
                info.mr_iid = self._safe_int_conversion(groups[1], 'mr_iid')

            elif ref_type == 'commit_ref':
                info.project_path = self._validate_project_path(groups[0])
                info.commit_sha = self._validate_commit_sha(groups[1])

            elif ref_type == 'issue_ref_reverse':
                info.issue_iid = self._safe_int_conversion(groups[0], 'issue_iid')
                info.project_path = self._validate_project_path(groups[1])

            elif ref_type == 'mr_ref_reverse':
                info.mr_iid = self._safe_int_conversion(groups[0], 'mr_iid')
                info.project_path = self._validate_project_path(groups[1])

            # Validate that we extracted meaningful information
            if not info.project_path:
                return None

            return info

        except Exception as e:
            logger.debug(f"Error parsing text reference: {e}")
            return None

    def _deduplicate_results(self, results: List[DeducedInfo]) -> List[DeducedInfo]:
        """Remove duplicate results and sort by confidence."""
        if not results:
            return []

        try:
            seen = set()
            unique_results = []

            # Sort by confidence (highest first)
            sorted_results = sorted(results, key=lambda x: x.confidence, reverse=True)

            for result in sorted_results:
                try:
                    # Create a key based on meaningful fields
                    key_parts = []
                    if result.project_path:
                        key_parts.append(f"proj:{result.project_path}")
                    if result.issue_iid:
                        key_parts.append(f"issue:{result.issue_iid}")
                    if result.mr_iid:
                        key_parts.append(f"mr:{result.mr_iid}")
                    if result.commit_sha:
                        key_parts.append(f"commit:{result.commit_sha}")

                    key = "|".join(key_parts)
                    if key and key not in seen:
                        seen.add(key)
                        unique_results.append(result)

                except Exception as e:
                    logger.debug(f"Error processing result for deduplication: {e}")
                    continue

            return unique_results

        except Exception as e:
            logger.error(f"Error in result deduplication: {e}")
            return results  # Return original if deduplication fails

    @lru_cache(maxsize=256)
    def resolve_project_id(self, gitlab_client, project_path: str) -> Optional[int]:
        """
        Resolve project path to project ID using GitLab API with caching.
        
        Attempts to resolve a project path (namespace/project) to its numeric
        project ID using the GitLab API. Results are cached to improve performance
        for repeated lookups.
        
        Args:
            gitlab_client: GitLab client instance with API access
            project_path (str): Project path in format 'namespace/project'
            
        Returns:
            Optional[int]: Project ID if found, None if resolution fails
            
            
        Example:
            >>> deducer = URLDeducer()
            >>> project_id = deducer.resolve_project_id(client, "namespace/project")
            >>> print(project_id)  # e.g., 12345
        """
        if not project_path or not isinstance(project_path, str):
            return None

        clean_path = project_path.strip()
        if not clean_path or '/' not in clean_path:
            return None

        try:
            # Validate GitLab client
            if not gitlab_client or not hasattr(gitlab_client, 'gl'):
                logger.warning("Invalid GitLab client provided")
                return None

            # Try to get project by path
            project = gitlab_client.gl.projects.get(clean_path)
            if project and hasattr(project, 'id'):
                logger.debug(f"Resolved project path '{clean_path}' to ID {project.id}")
                return project.id

            return None

        except Exception as e:
            logger.debug(f"Could not resolve project path '{clean_path}': {e}")
            return None

    def fuzzy_match_project(self, gitlab_client, partial_name: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """
        Find projects that fuzzy match a partial name with intelligent scoring.
        
        Searches for projects that match a partial name using GitLab's search API
        and applies intelligent scoring based on name similarity, path matching,
        and other relevance factors.
        
        Args:
            gitlab_client: GitLab client instance with API access
            partial_name (str): Partial project name or path to search for
            max_results (int): Maximum number of results to return (default: 5)
            
        Returns:
            List[Dict[str, Any]]: List of project matches with scores and metadata,
            sorted by relevance score (highest first)
            
            
        Example:
            >>> deducer = URLDeducer()
            >>> matches = deducer.fuzzy_match_project(client, "my-proj", 3)
            >>> for match in matches:
            ...     print(f"{match['project']['name']}: {match['score']}")
        """
        if not partial_name or not isinstance(partial_name, str):
            return []

        clean_name = partial_name.strip()
        if not clean_name:
            return []

        # Validate max_results parameter
        max_results = max(1, min(max_results, self.MAX_RESULTS_PER_SEARCH))

        try:
            # Validate GitLab client
            if not gitlab_client or not hasattr(gitlab_client, 'gl'):
                logger.warning("Invalid GitLab client provided for fuzzy search")
                return []

            # Search for projects
            projects = gitlab_client.gl.projects.list(
                search=clean_name,
                per_page=max_results * 2  # Get more results for better scoring
            )

            if not projects:
                return []

            results = []
            for project in projects[:max_results * 2]:  # Limit processing
                try:
                    score = self._calculate_project_similarity_score(project, clean_name)

                    if score > 0.1:  # Only include reasonably relevant matches
                        results.append({
                            'project': self._safe_project_dict(project),
                            'score': round(score, 3),
                            'match_reason': self._get_match_reason(project, clean_name)
                        })

                except Exception as e:
                    logger.debug(f"Error processing project in fuzzy search: {e}")
                    continue

            # Sort by score and limit results
            results.sort(key=lambda x: x['score'], reverse=True)
            return results[:max_results]

        except Exception as e:
            logger.error(f"Error in fuzzy project search for '{clean_name}': {e}")
            return []

    def _calculate_project_similarity_score(self, project, search_term: str) -> float:
        """Calculate similarity score between project and search term."""
        try:
            name = getattr(project, 'name', '').lower()
            path = getattr(project, 'path', '').lower()
            path_with_namespace = getattr(project, 'path_with_namespace', '').lower()
            description = getattr(project, 'description', '') or ''
            description = description.lower()

            search_lower = search_term.lower()

            # Exact matches get highest score
            if search_lower == name or search_lower == path or search_lower == path_with_namespace:
                return 1.0

            # Prefix matches get high score
            if (name.startswith(search_lower) or
                    path.startswith(search_lower) or
                    path_with_namespace.startswith(search_lower)):
                return 0.9

            # Substring matches get medium score
            score = 0.0
            if search_lower in name:
                score = max(score, 0.8)
            if search_lower in path:
                score = max(score, 0.7)
            if search_lower in path_with_namespace:
                score = max(score, 0.6)
            if search_lower in description:
                score = max(score, 0.3)

            return score

        except Exception as e:
            logger.debug(f"Error calculating similarity score: {e}")
            return 0.0

    def _safe_project_dict(self, project) -> Dict[str, Any]:
        """Safely convert project object to dictionary."""
        try:
            if hasattr(project, 'asdict'):
                return project.asdict()

            # Fallback: extract key attributes manually
            return {
                'id': getattr(project, 'id', None),
                'name': getattr(project, 'name', ''),
                'path': getattr(project, 'path', ''),
                'path_with_namespace': getattr(project, 'path_with_namespace', ''),
                'description': getattr(project, 'description', ''),
                'web_url': getattr(project, 'web_url', ''),
                'visibility': getattr(project, 'visibility', ''),
            }

        except Exception as e:
            logger.debug(f"Error converting project to dict: {e}")
            return {'error': 'Could not convert project data'}

    def _get_match_reason(self, project, search_term: str) -> str:
        """Determine why a project matched the search term."""
        try:
            name = getattr(project, 'name', '').lower()
            path = getattr(project, 'path', '').lower()
            path_with_namespace = getattr(project, 'path_with_namespace', '').lower()
            search_lower = search_term.lower()

            if search_lower == name:
                return 'exact name match'
            elif search_lower == path:
                return 'exact path match'
            elif search_lower == path_with_namespace:
                return 'exact full path match'
            elif name.startswith(search_lower):
                return 'name prefix match'
            elif path.startswith(search_lower):
                return 'path prefix match'
            elif search_lower in name:
                return 'name contains match'
            elif search_lower in path_with_namespace:
                return 'full path contains match'
            else:
                return 'description or other match'

        except Exception:
            return 'unknown match'


class ContextualDeducer:
    """
    Advanced context-aware information deduction from conversation history.
    
    provides intelligent deduction of missing GitLab entity information
    by analyzing conversation history, current context, and applying heuristics
    to fill in gaps. It works in conjunction with URLDeducer to provide
    context resolution.

    
    Attributes:
        url_deducer (URLDeducer): Instance of URLDeducer for URL parsing
        
    Example:
        >>> url_deducer = URLDeducer()
        >>> contextual = ContextualDeducer(url_deducer)
        >>> enhanced = contextual.deduce_missing_info(client, context, history)
        >>> print(enhanced.get('project_path'))  # May be filled from history
    """

    def __init__(self, url_deducer: URLDeducer):
        """
        Initialize the contextual deducer with a URL deducer instance.
        
        Args:
            url_deducer (URLDeducer): URLDeducer instance for parsing URLs
            and text references found in conversation history
            
        Raises:
            No exceptions are raised. Invalid url_deducer is handled gracefully.
        """
        self.url_deducer = url_deducer if url_deducer else URLDeducer()

    def deduce_missing_info(
            self,
            gitlab_client,
            current_context: Dict[str, Any],
            conversation_history: List[str]
    ) -> Dict[str, Any]:
        """
        Deduce missing information from context and conversation history.
        
        Analyzes conversation history to find GitLab references and uses them
        to fill in missing information in the current context. Applies intelligent
        prioritization based on confidence scores and recency.
        
        Args:
            gitlab_client: GitLab client instance for API operations
            current_context (Dict[str, Any]): Current context with potentially
                missing information
            conversation_history (List[str]): List of conversation messages
                to analyze for additional context
                
        Returns:
            Dict[str, Any]: Enhanced context with deduced information filled in,
            preserving all original context data
            
            
        Example:
            >>> context = {'issue_iid': 123}  # Missing project info
            >>> history = ["Check https://gitlab.com/ns/proj/-/issues/123"]
            >>> enhanced = deducer.deduce_missing_info(client, context, history)
            >>> print(enhanced['project_path'])  # 'ns/proj' (deduced)
        """
        if not current_context or not isinstance(current_context, dict):
            current_context = {}

        if not conversation_history or not isinstance(conversation_history, list):
            return current_context.copy()

        try:
            enhanced_context = current_context.copy()

            # Analyze conversation history for context
            all_text = self._safe_join_messages(conversation_history)
            if not all_text:
                return enhanced_context

            deduced_info = self.url_deducer.deduce_from_text(all_text)
            if not deduced_info:
                return enhanced_context

            # Organize deduced information by confidence and recency
            prioritized_info = self._prioritize_deduced_info(deduced_info)

            # Apply deduced information to fill missing fields
            enhanced_context = self._apply_deduced_info(
                enhanced_context,
                prioritized_info,
                gitlab_client
            )

            return enhanced_context

        except Exception as e:
            logger.error(f"Error in contextual deduction: {e}")
            return current_context.copy()  # Return original on error

    def _safe_join_messages(self, messages: List[str]) -> str:
        """Safely join conversation messages with error handling."""
        try:
            valid_messages = []
            for msg in messages:
                if msg and isinstance(msg, str) and msg.strip():
                    valid_messages.append(str(msg).strip())

            if not valid_messages:
                return ""

            # Limit total length to prevent memory issues
            combined = " ".join(valid_messages)
            if len(combined) > URLDeducer.MAX_TEXT_LENGTH:
                logger.warning(f"Conversation history truncated from {len(combined)} characters")
                combined = combined[:URLDeducer.MAX_TEXT_LENGTH]

            return combined

        except Exception as e:
            logger.error(f"Error joining conversation messages: {e}")
            return ""

    def _prioritize_deduced_info(self, deduced_info: List[DeducedInfo]) -> Dict[str, DeducedInfo]:
        """Prioritize deduced information by confidence and completeness."""
        try:
            prioritized = {}

            # Sort by confidence (highest first)
            sorted_info = sorted(deduced_info, key=lambda x: x.confidence, reverse=True)

            for info in sorted_info:
                # Create composite keys for different types of information
                if info.project_path:
                    key = f"project_path_{info.project_path}"
                    if key not in prioritized or info.confidence > prioritized[key].confidence:
                        prioritized[key] = info

                if info.issue_iid and info.project_path:
                    key = f"issue_{info.project_path}_{info.issue_iid}"
                    if key not in prioritized or info.confidence > prioritized[key].confidence:
                        prioritized[key] = info

                if info.mr_iid and info.project_path:
                    key = f"mr_{info.project_path}_{info.mr_iid}"
                    if key not in prioritized or info.confidence > prioritized[key].confidence:
                        prioritized[key] = info

                if info.commit_sha and info.project_path:
                    key = f"commit_{info.project_path}_{info.commit_sha}"
                    if key not in prioritized or info.confidence > prioritized[key].confidence:
                        prioritized[key] = info

            return prioritized

        except Exception as e:
            logger.error(f"Error prioritizing deduced info: {e}")
            return {}

    def _apply_deduced_info(
            self,
            context: Dict[str, Any],
            prioritized_info: Dict[str, DeducedInfo],
            gitlab_client
    ) -> Dict[str, Any]:
        """Apply deduced information to fill missing context fields."""
        try:
            enhanced = context.copy()

            # Apply information from highest confidence matches
            for key, info in prioritized_info.items():
                try:
                    # Fill project information
                    if info.project_path and not enhanced.get('project_path'):
                        enhanced['project_path'] = info.project_path

                        # Try to resolve project ID if missing
                        if not enhanced.get('project_id') and gitlab_client:
                            try:
                                project_id = self.url_deducer.resolve_project_id(
                                    gitlab_client,
                                    info.project_path
                                )
                                if project_id:
                                    enhanced['project_id'] = project_id
                            except Exception as e:
                                logger.debug(f"Could not resolve project ID: {e}")

                    # Fill issue information
                    if info.issue_iid and not enhanced.get('issue_iid'):
                        enhanced['issue_iid'] = info.issue_iid

                    # Fill merge request information
                    if info.mr_iid and not enhanced.get('mr_iid'):
                        enhanced['mr_iid'] = info.mr_iid

                    # Fill commit information
                    if info.commit_sha and not enhanced.get('commit_sha'):
                        enhanced['commit_sha'] = info.commit_sha

                    # Fill branch information
                    if info.branch_name and not enhanced.get('branch_name'):
                        enhanced['branch_name'] = info.branch_name

                    # Fill file information
                    if info.file_path and not enhanced.get('file_path'):
                        enhanced['file_path'] = info.file_path

                    if info.line_number and not enhanced.get('line_number'):
                        enhanced['line_number'] = info.line_number

                except Exception as e:
                    logger.debug(f"Error applying deduced info for {key}: {e}")
                    continue

            return enhanced

        except Exception as e:
            logger.error(f"Error applying deduced information: {e}")
            return context

    def suggest_clarification_questions(self, missing_fields: List[str]) -> List[str]:
        """
        Generate intelligent clarification questions for missing context fields.
        
        Creates user-friendly questions to help gather missing information
        needed for GitLab operations. Questions are tailored to the specific
        missing fields and provide helpful examples.
        
        Args:
            missing_fields (List[str]): List of field names that are missing
            from the current context
            
        Returns:
            List[str]: List of clarification questions to ask the user
            
            
        Example:
            >>> deducer = ContextualDeducer(url_deducer)
            >>> questions = deducer.suggest_clarification_questions(['project_id', 'issue_iid'])
            >>> for q in questions:
            ...     print(q)
            Which project are you referring to? Please provide the project name or URL.
            Which issue are you referring to? Please provide the issue number (e.g., #123).
        """
        if not missing_fields or not isinstance(missing_fields, list):
            return []

        try:
            questions = []

            field_questions = {
                'project_id': "Which project are you referring to? Please provide the project name or URL.",
                'project_path': "Which project are you referring to? Please provide the project name or URL.",
                'issue_iid': "Which issue are you referring to? Please provide the issue number (e.g., #123).",
                'mr_iid': "Which merge request are you referring to? Please provide the MR number (e.g., !456).",
                'commit_sha': "Which commit are you referring to? Please provide the commit SHA or URL.",
                'branch_name': "Which branch are you referring to? Please provide the branch name.",
                'file_path': "Which file are you referring to? Please provide the file path.",
                'line_number': "Which line in the file? Please provide the line number.",
            }

            for field in missing_fields:
                if isinstance(field, str) and field in field_questions:
                    question = field_questions[field]
                    if question not in questions:  # Avoid duplicates
                        questions.append(question)

            return questions

        except Exception as e:
            logger.error(f"Error generating clarification questions: {e}")
            return []
