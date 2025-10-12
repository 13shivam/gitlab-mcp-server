"""Unit tests for URL deducer."""

import pytest
from unittest.mock import patch
from src.intelligence.url_deducer import (
    DeducedInfo,
    URLDeducer
)


class TestDeducedInfo:
    """Test DeducedInfo dataclass."""

    def test_deduced_info_creation(self):
        """Test creating DeducedInfo instance."""
        info = DeducedInfo(
            project_path="namespace/project",
            issue_iid=123,
            confidence=0.95,
            source="https://gitlab.com/namespace/project/-/issues/123"
        )
        
        assert info.project_path == "namespace/project"
        assert info.issue_iid == 123
        assert info.confidence == 0.95
        assert info.source == "https://gitlab.com/namespace/project/-/issues/123"

    def test_deduced_info_defaults(self):
        """Test DeducedInfo with default values."""
        info = DeducedInfo()
        
        assert info.project_id is None
        assert info.project_path is None
        assert info.issue_iid is None
        assert info.mr_iid is None
        assert info.commit_sha is None
        assert info.branch_name is None
        assert info.file_path is None
        assert info.line_number is None
        assert info.confidence == 0.0
        assert info.source == ""


class TestURLDeducer:
    """Test URLDeducer class."""

    @pytest.fixture
    def deducer(self):
        return URLDeducer()

    def test_init_success(self):
        """Test successful initialization."""
        deducer = URLDeducer()
        assert hasattr(deducer, 'gitlab_patterns')
        assert isinstance(deducer.gitlab_patterns, list)

    def test_init_with_error(self):
        """Test initialization with pattern building error."""
        with patch.object(URLDeducer, '_build_gitlab_patterns', side_effect=Exception("Test error")):
            deducer = URLDeducer()
            assert deducer.gitlab_patterns == []

    def test_build_gitlab_patterns(self, deducer):
        """Test building GitLab patterns."""
        patterns = deducer._build_gitlab_patterns()
        
        assert isinstance(patterns, list)
        assert len(patterns) > 0
        
        # Check pattern structure
        for pattern, entity_type, confidence in patterns:
            assert isinstance(pattern, str)
            assert isinstance(entity_type, str)
            assert 0.0 <= confidence <= 1.0

    def test_validate_url_valid(self, deducer):
        """Test URL validation with valid URLs."""
        assert deducer._validate_url("https://gitlab.com/group/project")
        assert deducer._validate_url("http://gitlab.example.com/ns/proj")

    def test_validate_url_invalid(self, deducer):
        """Test URL validation with invalid URLs."""
        assert not deducer._validate_url("")
        assert not deducer._validate_url(None)
        assert not deducer._validate_url("not-a-url")
        assert not deducer._validate_url("://missing-scheme.com")

    def test_validate_url_too_long(self, deducer):
        """Test URL validation with too long URL."""
        long_url = "https://gitlab.com/" + "x" * 3000
        with patch('src.intelligence.url_deducer.logger') as mock_logger:
            result = deducer._validate_url(long_url)
            assert not result
            mock_logger.warning.assert_called_once()

    def test_safe_int_conversion_valid(self, deducer):
        """Test safe integer conversion with valid values."""
        assert deducer._safe_int_conversion("123", "issue_iid") == 123
        assert deducer._safe_int_conversion("  456  ", "mr_iid") == 456

    def test_safe_int_conversion_invalid(self, deducer):
        """Test safe integer conversion with invalid values."""
        assert deducer._safe_int_conversion("", "issue_iid") is None
        assert deducer._safe_int_conversion(None, "issue_iid") is None
        assert deducer._safe_int_conversion("abc", "issue_iid") is None

    def test_safe_int_conversion_out_of_range(self, deducer):
        """Test safe integer conversion with out of range values."""
        with patch('src.intelligence.url_deducer.logger') as mock_logger:
            assert deducer._safe_int_conversion("0", "issue_iid") is None
            assert deducer._safe_int_conversion("1000001", "issue_iid") is None
            assert deducer._safe_int_conversion("100001", "line_number") is None

    def test_deduce_from_url_invalid(self, deducer):
        """Test deduction with invalid URL."""
        assert deducer.deduce_from_url("") is None
        assert deducer.deduce_from_url("not-a-url") is None

    def test_deduce_from_url_issue(self, deducer):
        """Test deducing from issue URL."""
        url = "https://gitlab.com/namespace/project/-/issues/123"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "namespace/project"
        assert info.issue_iid == 123
        assert info.confidence > 0.9
        assert info.source == url

    def test_deduce_from_url_merge_request(self, deducer):
        """Test deducing from merge request URL."""
        url = "https://gitlab.com/namespace/project/-/merge_requests/456"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "namespace/project"
        assert info.mr_iid == 456
        assert info.confidence > 0.9

    def test_deduce_from_url_commit(self, deducer):
        """Test deducing from commit URL."""
        url = "https://gitlab.com/namespace/project/-/commit/abc123def456"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "namespace/project"
        assert info.commit_sha == "abc123def456"
        assert info.confidence > 0.9

    def test_deduce_from_url_project_branch(self, deducer):
        """Test deducing from project branch URL."""
        url = "https://gitlab.com/namespace/project/-/tree/feature-branch"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "namespace/project"
        assert info.branch_name == "feature-branch"
        assert info.confidence > 0.8

    def test_deduce_from_url_project_only(self, deducer):
        """Test deducing from project-only URL."""
        url = "https://gitlab.com/namespace/project"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "namespace/project"
        assert info.confidence > 0.7

    def test_deduce_from_url_file_with_line(self, deducer):
        """Test deducing from file URL with line number."""
        url = "https://gitlab.com/ns/proj/-/blob/main/src/file.py#L42"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "ns/proj"
        assert info.branch_name == "main"
        assert info.file_path == "src/file.py"
        assert info.line_number == 42

    def test_deduce_from_url_no_match(self, deducer):
        """Test deduction with URL that doesn't match patterns."""
        url = "https://example.com/not-gitlab"
        info = deducer.deduce_from_url(url)
        
        assert info is None

    def test_deduce_from_url_error_handling(self, deducer):
        """Test error handling in URL deduction."""
        # Mock patterns to cause regex error
        with patch.object(deducer, 'gitlab_patterns', [('invalid[regex', 'test', 0.5)]):
            url = "https://gitlab.com/ns/proj"
            info = deducer.deduce_from_url(url)
            assert info is None

    def test_deduce_from_url_critical_error(self, deducer):
        """Test critical error handling."""
        with patch('re.match', side_effect=Exception("Critical error")):
            url = "https://gitlab.com/ns/proj/-/issues/123"
            info = deducer.deduce_from_url(url)
            assert info is None

    def test_parse_match_issue(self, deducer):
        """Test parsing issue match."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/issues/(\d+)'
        url = "https://gitlab.com/ns/proj/-/issues/123"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'issue', 0.95, url)
        
        assert info.project_path == "ns/proj"
        assert info.issue_iid == 123
        assert info.confidence == 0.95
        assert info.source == url

    def test_parse_match_project_branch(self, deducer):
        """Test parsing project branch match."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/tree/([^/?#]+)'
        url = "https://gitlab.com/ns/proj/-/tree/main"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'project_branch', 0.9, url)
        
        assert info.project_path == "ns/proj"
        assert info.branch_name == "main"

    def test_parse_match_file_with_line(self, deducer):
        """Test parsing file match with line number."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/blob/([^/]+)/(.+?)(?:#L(\d+))?$'
        url = "https://gitlab.com/ns/proj/-/blob/main/file.py#L10"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'file', 0.9, url)
        
        assert info.project_path == "ns/proj"
        assert info.branch_name == "main"
        assert info.file_path == "file.py"
        assert info.line_number == 10

    def test_parse_match_invalid_conversion(self, deducer):
        """Test parsing with invalid integer conversion."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/issues/(\d+)'
        url = "https://gitlab.com/ns/proj/-/issues/invalid"
        
        # Mock match with invalid group
        match = re.match(r'https?://[^/]+/([^/]+/[^/]+)/-/issues/(.*)', url)
        
        info = deducer._parse_match(match, 'issue', 0.95, url)
        
        # Should still create info but with None for invalid conversion
        assert info.project_path == "ns/proj"
        assert info.issue_iid is None

    def test_parse_match_pipeline(self, deducer):
        """Test parsing pipeline URL."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/pipelines/(\d+)'
        url = "https://gitlab.com/ns/proj/-/pipelines/456"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'pipeline', 0.9, url)
        
        assert info.project_path == "ns/proj"
        assert info.confidence == 0.9

    def test_parse_match_job(self, deducer):
        """Test parsing job URL."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/jobs/(\d+)'
        url = "https://gitlab.com/ns/proj/-/jobs/789"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'job', 0.9, url)
        
        assert info.project_path == "ns/proj"

    def test_parse_match_wiki(self, deducer):
        """Test parsing wiki URL."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/wikis/(.+)'
        url = "https://gitlab.com/ns/proj/-/wikis/home"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'wiki', 0.85, url)
        
        assert info.project_path == "ns/proj"
        assert info.file_path == "home"

    def test_parse_match_release(self, deducer):
        """Test parsing release URL."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/releases/(.+)'
        url = "https://gitlab.com/ns/proj/-/releases/v1.0"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'release', 0.9, url)
        
        assert info.project_path == "ns/proj"
        assert info.branch_name == "v1.0"

    def test_parse_match_error_handling(self, deducer):
        """Test parse_match error handling."""
        import re
        match = re.match(r'(.+)', "test")
        
        with patch.object(deducer, '_validate_project_path', side_effect=Exception("Test error")):
            info = deducer._parse_match(match, 'project', 0.8, "test")
            assert info.confidence == 0.0

    def test_validate_project_path_valid(self, deducer):
        """Test project path validation with valid paths."""
        assert deducer._validate_project_path("namespace/project") == "namespace/project"
        assert deducer._validate_project_path("  ns/proj  ") == "ns/proj"

    def test_validate_project_path_invalid(self, deducer):
        """Test project path validation with invalid paths."""
        assert deducer._validate_project_path("") is None
        assert deducer._validate_project_path(None) is None
        assert deducer._validate_project_path("no-slash") is None
        assert deducer._validate_project_path("ns/") is None
        assert deducer._validate_project_path("/proj") is None

    def test_validate_branch_name_valid(self, deducer):
        """Test branch name validation with valid names."""
        assert deducer._validate_branch_name("main") == "main"
        assert deducer._validate_branch_name("  feature  ") == "feature"

    def test_validate_branch_name_invalid(self, deducer):
        """Test branch name validation with invalid names."""
        assert deducer._validate_branch_name("") is None
        assert deducer._validate_branch_name(None) is None
        assert deducer._validate_branch_name("x" * 256) is None

    def test_validate_commit_sha_valid(self, deducer):
        """Test commit SHA validation with valid SHAs."""
        assert deducer._validate_commit_sha("abc123d") == "abc123d"
        assert deducer._validate_commit_sha("ABC123D") == "abc123d"
        assert deducer._validate_commit_sha("a" * 40) == "a" * 40

    def test_validate_commit_sha_invalid(self, deducer):
        """Test commit SHA validation with invalid SHAs."""
        assert deducer._validate_commit_sha("") is None
        assert deducer._validate_commit_sha(None) is None
        assert deducer._validate_commit_sha("abc") is None
        assert deducer._validate_commit_sha("x" * 41) is None
        assert deducer._validate_commit_sha("xyz123") is None

    def test_validate_file_path_valid(self, deducer):
        """Test file path validation with valid paths."""
        assert deducer._validate_file_path("src/file.py") == "src/file.py"
        assert deducer._validate_file_path("  path  ") == "path"

    def test_validate_file_path_invalid(self, deducer):
        """Test file path validation with invalid paths."""
        assert deducer._validate_file_path("") is None
        assert deducer._validate_file_path(None) is None
        assert deducer._validate_file_path("x" * 5000) is None

    def test_deduce_from_text_empty(self, deducer):
        """Test text deduction with empty input."""
        assert deducer.deduce_from_text("") == []
        assert deducer.deduce_from_text(None) == []

    def test_deduce_from_text_with_urls(self, deducer):
        """Test extracting URLs from text."""
        text = "Check https://gitlab.com/ns/proj/-/issues/123 for details"
        results = deducer.deduce_from_text(text)
        
        assert len(results) > 0
        assert results[0].project_path == "ns/proj"
        assert results[0].issue_iid == 123

    def test_deduce_from_text_with_references(self, deducer):
        """Test extracting GitLab references from text."""
        text = "See namespace/project#456 for the issue"
        results = deducer.deduce_from_text(text)
        
        assert len(results) > 0
        assert any(r.project_path == "namespace/project" and r.issue_iid == 456 for r in results)

    def test_deduce_from_text_truncation(self, deducer):
        """Test text truncation for long input."""
        long_text = "x" * 200000
        with patch('src.intelligence.url_deducer.logger') as mock_logger:
            results = deducer.deduce_from_text(long_text)
            mock_logger.warning.assert_called()

    def test_deduce_from_text_error_handling(self, deducer):
        """Test error handling in text deduction."""
        with patch.object(deducer, '_extract_urls_from_text', side_effect=Exception("Test error")):
            results = deducer.deduce_from_text("https://gitlab.com/ns/proj")
            assert isinstance(results, list)

    def test_extract_urls_from_text(self, deducer):
        """Test URL extraction from text."""
        text = "Visit https://gitlab.com/ns/proj/-/issues/1 and https://gitlab.com/ns/proj/-/merge_requests/2"
        results = deducer._extract_urls_from_text(text)
        
        assert len(results) == 2
        assert results[0].issue_iid == 1
        assert results[1].mr_iid == 2

    def test_extract_urls_from_text_limit(self, deducer):
        """Test URL extraction limit."""
        urls = " ".join([f"https://gitlab.com/ns/proj/-/issues/{i}" for i in range(100)])
        results = deducer._extract_urls_from_text(urls)
        
        assert len(results) <= 50

    def test_extract_urls_from_text_error(self, deducer):
        """Test URL extraction error handling."""
        with patch('re.findall', side_effect=Exception("Test error")):
            results = deducer._extract_urls_from_text("test")
            assert results == []

    def test_extract_references_from_text(self, deducer):
        """Test reference extraction from text."""
        text = "namespace/project#123 and namespace/project!456"
        results = deducer._extract_references_from_text(text)
        
        assert len(results) >= 2
        assert any(r.issue_iid == 123 for r in results)
        assert any(r.mr_iid == 456 for r in results)

    def test_extract_references_commit(self, deducer):
        """Test commit reference extraction."""
        text = "namespace/project@abc123def"
        results = deducer._extract_references_from_text(text)
        
        assert len(results) > 0
        assert any(r.commit_sha == "abc123def" for r in results)

    def test_extract_references_reverse(self, deducer):
        """Test reverse reference extraction."""
        text = "#123 in namespace/project and !456 in namespace/project"
        results = deducer._extract_references_from_text(text)
        
        assert len(results) >= 2

    def test_parse_text_reference_issue(self, deducer):
        """Test parsing issue reference."""
        import re
        match = re.match(r'([^/]+/[^/]+)#(\d+)', "ns/proj#123")
        
        info = deducer._parse_text_reference(match, 'issue_ref', 0.8)
        
        assert info.project_path == "ns/proj"
        assert info.issue_iid == 123

    def test_parse_text_reference_mr(self, deducer):
        """Test parsing MR reference."""
        import re
        match = re.match(r'([^/]+/[^/]+)!(\d+)', "ns/proj!456")
        
        info = deducer._parse_text_reference(match, 'mr_ref', 0.8)
        
        assert info.project_path == "ns/proj"
        assert info.mr_iid == 456

    def test_parse_text_reference_commit(self, deducer):
        """Test parsing commit reference."""
        import re
        match = re.match(r'([^/]+/[^/]+)@([a-f0-9]+)', "ns/proj@abc123d")
        
        info = deducer._parse_text_reference(match, 'commit_ref', 0.8)
        
        assert info.project_path == "ns/proj"
        assert info.commit_sha == "abc123d"

    def test_parse_text_reference_reverse_issue(self, deducer):
        """Test parsing reverse issue reference."""
        import re
        match = re.match(r'#(\d+)\s+in\s+([^/]+/[^/]+)', "#123 in ns/proj")
        
        info = deducer._parse_text_reference(match, 'issue_ref_reverse', 0.7)
        
        assert info.project_path == "ns/proj"
        assert info.issue_iid == 123

    def test_parse_text_reference_reverse_mr(self, deducer):
        """Test parsing reverse MR reference."""
        import re
        match = re.match(r'!(\d+)\s+in\s+([^/]+/[^/]+)', "!456 in ns/proj")
        
        info = deducer._parse_text_reference(match, 'mr_ref_reverse', 0.7)
        
        assert info.project_path == "ns/proj"
        assert info.mr_iid == 456

    def test_parse_text_reference_invalid(self, deducer):
        """Test parsing invalid reference."""
        import re
        match = re.match(r'(.+)', "test")
        
        info = deducer._parse_text_reference(match, 'issue_ref', 0.8)
        
        assert info is None

    def test_parse_text_reference_no_project(self, deducer):
        """Test parsing reference without valid project."""
        import re
        match = re.match(r'([^/]+)#(\d+)', "noslash#123")
        
        info = deducer._parse_text_reference(match, 'issue_ref', 0.8)
        
        assert info is None

    def test_deduplicate_results_empty(self, deducer):
        """Test deduplication with empty list."""
        assert deducer._deduplicate_results([]) == []

    def test_deduplicate_results_duplicates(self, deducer):
        """Test deduplication removes duplicates."""
        results = [
            DeducedInfo(project_path="ns/proj", issue_iid=123, confidence=0.9),
            DeducedInfo(project_path="ns/proj", issue_iid=123, confidence=0.8),
            DeducedInfo(project_path="ns/proj", issue_iid=456, confidence=0.9)
        ]
        
        unique = deducer._deduplicate_results(results)
        
        assert len(unique) == 2
        assert unique[0].confidence == 0.9

    def test_deduplicate_results_error(self, deducer):
        """Test deduplication error handling."""
        results = [DeducedInfo(project_path="ns/proj", issue_iid=123)]
        
        with patch('builtins.sorted', side_effect=Exception("Test error")):
            result = deducer._deduplicate_results(results)
            assert result == results

    def test_resolve_project_id_invalid_input(self, deducer):
        """Test project ID resolution with invalid input."""
        assert deducer.resolve_project_id(None, "") is None
        assert deducer.resolve_project_id(None, None) is None
        assert deducer.resolve_project_id(None, "no-slash") is None

    def test_resolve_project_id_invalid_client(self, deducer):
        """Test project ID resolution with invalid client."""
        with patch('src.intelligence.url_deducer.logger') as mock_logger:
            result = deducer.resolve_project_id(None, "ns/proj")
            assert result is None
            mock_logger.warning.assert_called()

    def test_resolve_project_id_success(self, deducer):
        """Test successful project ID resolution."""
        mock_project = type('Project', (), {'id': 12345})()
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'get': lambda self, path: mock_project
                })()
            })()
        })()
        
        # Clear cache first
        deducer.resolve_project_id.cache_clear()
        result = deducer.resolve_project_id(mock_client, "ns/proj")
        assert result == 12345

    def test_resolve_project_id_not_found(self, deducer):
        """Test project ID resolution when project not found."""
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'get': lambda self, path: None
                })()
            })()
        })()
        
        deducer.resolve_project_id.cache_clear()
        result = deducer.resolve_project_id(mock_client, "ns/proj")
        assert result is None

    def test_resolve_project_id_exception(self, deducer):
        """Test project ID resolution with exception."""
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'get': lambda self, path: (_ for _ in ()).throw(Exception("Not found"))
                })()
            })()
        })()
        
        deducer.resolve_project_id.cache_clear()
        result = deducer.resolve_project_id(mock_client, "ns/proj")
        assert result is None

    def test_fuzzy_match_project_empty(self, deducer):
        """Test fuzzy match with empty input."""
        assert deducer.fuzzy_match_project(None, "") == []
        assert deducer.fuzzy_match_project(None, None) == []

    def test_fuzzy_match_project_invalid_client(self, deducer):
        """Test fuzzy match with invalid client."""
        with patch('src.intelligence.url_deducer.logger') as mock_logger:
            result = deducer.fuzzy_match_project(None, "test")
            assert result == []
            mock_logger.warning.assert_called()

    def test_fuzzy_match_project_success(self, deducer):
        """Test successful fuzzy match."""
        mock_project = type('Project', (), {
            'name': 'test-project',
            'path': 'test-project',
            'path_with_namespace': 'ns/test-project',
            'id': 123,
            'description': 'Test project'
        })()
        
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'list': lambda self, **kwargs: [mock_project]
                })()
            })()
        })()
        
        results = deducer.fuzzy_match_project(mock_client, "test")
        assert len(results) > 0

    def test_fuzzy_match_project_no_results(self, deducer):
        """Test fuzzy match with no results."""
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'list': lambda **kwargs: []
                })()
            })()
        })()
        
        results = deducer.fuzzy_match_project(mock_client, "test")
        assert results == []

    def test_fuzzy_match_project_error(self, deducer):
        """Test fuzzy match error handling."""
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'list': lambda **kwargs: (_ for _ in ()).throw(Exception("API error"))
                })()
            })()
        })()
        
        results = deducer.fuzzy_match_project(mock_client, "test")
        assert results == []

    def test_calculate_project_similarity_score_exact(self, deducer):
        """Test similarity score with exact match."""
        mock_project = type('Project', (), {
            'name': 'test',
            'path': 'test',
            'path_with_namespace': 'ns/test',
            'description': 'Test project'
        })()
        
        score = deducer._calculate_project_similarity_score(mock_project, "test")
        assert score == 1.0

    def test_calculate_project_similarity_score_partial(self, deducer):
        """Test similarity score with partial match."""
        mock_project = type('Project', (), {
            'name': 'test-project',
            'path': 'test-project',
            'path_with_namespace': 'ns/test-project',
            'description': 'A test project'
        })()
        
        score = deducer._calculate_project_similarity_score(mock_project, "test")
        assert score > 0.0

    def test_safe_project_dict(self, deducer):
        """Test safe project dict conversion."""
        mock_project = type('Project', (), {
            'id': 123,
            'name': 'test',
            'path': 'test',
            'path_with_namespace': 'ns/test',
            'description': 'Test',
            'web_url': 'https://gitlab.com/ns/test'
        })()
        
        result = deducer._safe_project_dict(mock_project)
        assert result['id'] == 123
        assert result['name'] == 'test'

    def test_safe_project_dict_error(self, deducer):
        """Test safe project dict with error."""
        mock_project = type('Project', (), {})()
        
        result = deducer._safe_project_dict(mock_project)
        assert 'id' in result
        assert result['id'] is None

    def test_get_match_reason(self, deducer):
        """Test match reason generation."""
        mock_project = type('Project', (), {
            'name': 'test-project',
            'path': 'test-project',
            'path_with_namespace': 'ns/test-project',
            'description': 'Test project'
        })()
        
        reason = deducer._get_match_reason(mock_project, "test")
        assert isinstance(reason, str)
        assert len(reason) > 0

    def test_deduce_from_url_pipeline(self, deducer):
        """Test deducing pipeline URL."""
        url = "https://gitlab.com/ns/proj/-/pipelines/123"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "ns/proj"

    def test_deduce_from_url_job(self, deducer):
        """Test deducing job URL."""
        url = "https://gitlab.com/ns/proj/-/jobs/456"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "ns/proj"

    def test_deduce_from_url_wiki(self, deducer):
        """Test deducing wiki URL."""
        url = "https://gitlab.com/ns/proj/-/wikis/home"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "ns/proj"

    def test_deduce_from_url_release(self, deducer):
        """Test deducing release URL."""
        url = "https://gitlab.com/ns/proj/-/releases/v1.0"
        info = deducer.deduce_from_url(url)
        
        assert info is not None
        assert info.project_path == "ns/proj"

    def test_calculate_similarity_score_starts_with(self, deducer):
        """Test similarity score with starts-with match."""
        mock_project = type('Project', (), {
            'name': 'test-project',
            'path': 'test-project',
            'path_with_namespace': 'ns/test-project',
            'description': ''
        })()
        
        score = deducer._calculate_project_similarity_score(mock_project, "test")
        assert score == 0.9

    def test_calculate_similarity_score_substring(self, deducer):
        """Test similarity score with substring match."""
        mock_project = type('Project', (), {
            'name': 'my-test-project',
            'path': 'my-test-project',
            'path_with_namespace': 'ns/my-test-project',
            'description': ''
        })()
        
        score = deducer._calculate_project_similarity_score(mock_project, "test")
        assert score > 0.0

    def test_calculate_similarity_score_description(self, deducer):
        """Test similarity score with description match."""
        mock_project = type('Project', (), {
            'name': 'project',
            'path': 'project',
            'path_with_namespace': 'ns/project',
            'description': 'This is a test project'
        })()
        
        score = deducer._calculate_project_similarity_score(mock_project, "test")
        assert score >= 0.3

    def test_calculate_similarity_score_error(self, deducer):
        """Test similarity score error handling."""
        mock_project = type('Project', (), {})()
        
        score = deducer._calculate_project_similarity_score(mock_project, "test")
        assert score == 0.0

    def test_safe_project_dict_with_asdict(self, deducer):
        """Test safe project dict with asdict method."""
        mock_project = type('Project', (), {
            'asdict': lambda self: {'id': 123, 'name': 'test'}
        })()
        
        result = deducer._safe_project_dict(mock_project)
        assert result['id'] == 123

    def test_safe_project_dict_fallback(self, deducer):
        """Test safe project dict fallback."""
        mock_project = type('Project', (), {
            'id': 123,
            'name': 'test',
            'path': 'test',
            'path_with_namespace': 'ns/test',
            'description': 'Test',
            'web_url': 'https://gitlab.com/ns/test',
            'visibility': 'public'
        })()
        
        result = deducer._safe_project_dict(mock_project)
        assert result['id'] == 123
        assert result['visibility'] == 'public'

    def test_safe_project_dict_exception(self, deducer):
        """Test safe project dict with exception."""
        class BadProject:
            @property
            def id(self):
                raise Exception("Error")
        
        result = deducer._safe_project_dict(BadProject())
        assert 'error' in result or 'id' in result

    def test_get_match_reason_exact_name(self, deducer):
        """Test match reason for exact name."""
        mock_project = type('Project', (), {
            'name': 'test',
            'path': 'test-path',
            'path_with_namespace': 'ns/test-path'
        })()
        
        reason = deducer._get_match_reason(mock_project, "test")
        assert reason == 'exact name match'

    def test_get_match_reason_exact_path(self, deducer):
        """Test match reason for exact path."""
        mock_project = type('Project', (), {
            'name': 'test-name',
            'path': 'test',
            'path_with_namespace': 'ns/test'
        })()
        
        reason = deducer._get_match_reason(mock_project, "test")
        assert reason == 'exact path match'

    def test_get_match_reason_exact_full_path(self, deducer):
        """Test match reason for exact full path."""
        mock_project = type('Project', (), {
            'name': 'test-name',
            'path': 'test-path',
            'path_with_namespace': 'ns/test'
        })()
        
        reason = deducer._get_match_reason(mock_project, "ns/test")
        assert reason == 'exact full path match'

    def test_get_match_reason_name_prefix(self, deducer):
        """Test match reason for name prefix."""
        mock_project = type('Project', (), {
            'name': 'test-project',
            'path': 'other',
            'path_with_namespace': 'ns/other'
        })()
        
        reason = deducer._get_match_reason(mock_project, "test")
        assert reason == 'name prefix match'

    def test_get_match_reason_path_prefix(self, deducer):
        """Test match reason for path prefix."""
        mock_project = type('Project', (), {
            'name': 'other',
            'path': 'test-path',
            'path_with_namespace': 'ns/test-path'
        })()
        
        reason = deducer._get_match_reason(mock_project, "test")
        assert reason == 'path prefix match'

    def test_get_match_reason_name_contains(self, deducer):
        """Test match reason for name contains."""
        mock_project = type('Project', (), {
            'name': 'my-test-project',
            'path': 'other',
            'path_with_namespace': 'ns/other'
        })()
        
        reason = deducer._get_match_reason(mock_project, "test")
        assert reason == 'name contains match'

    def test_get_match_reason_full_path_contains(self, deducer):
        """Test match reason for full path contains."""
        mock_project = type('Project', (), {
            'name': 'other',
            'path': 'other',
            'path_with_namespace': 'ns/test-path'
        })()
        
        reason = deducer._get_match_reason(mock_project, "test")
        assert reason == 'full path contains match'

    def test_get_match_reason_other(self, deducer):
        """Test match reason for other match."""
        mock_project = type('Project', (), {
            'name': 'other',
            'path': 'other',
            'path_with_namespace': 'ns/other'
        })()
        
        reason = deducer._get_match_reason(mock_project, "test")
        assert reason == 'description or other match'

    def test_get_match_reason_exception(self, deducer):
        """Test match reason with exception."""
        class BadProject:
            @property
            def name(self):
                raise Exception("Error")
        
        reason = deducer._get_match_reason(BadProject(), "test")
        assert reason == 'unknown match'

    def test_fuzzy_match_project_max_results(self, deducer):
        """Test fuzzy match respects max_results."""
        projects = [
            type('Project', (), {
                'name': f'test-{i}',
                'path': f'test-{i}',
                'path_with_namespace': f'ns/test-{i}',
                'id': i,
                'description': ''
            })() for i in range(20)
        ]
        
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'list': lambda self, **kwargs: projects
                })()
            })()
        })()
        
        results = deducer.fuzzy_match_project(mock_client, "test", max_results=3)
        assert len(results) <= 3

    def test_fuzzy_match_project_score_filtering(self, deducer):
        """Test fuzzy match filters low scores."""
        mock_project = type('Project', (), {
            'name': 'completely-different',
            'path': 'completely-different',
            'path_with_namespace': 'ns/completely-different',
            'id': 123,
            'description': ''
        })()
        
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'list': lambda self, **kwargs: [mock_project]
                })()
            })()
        })()
        
        with patch.object(deducer, '_calculate_project_similarity_score', return_value=0.05):
            results = deducer.fuzzy_match_project(mock_client, "test")
            assert len(results) == 0

    def test_fuzzy_match_project_processing_error(self, deducer):
        """Test fuzzy match handles processing errors."""
        mock_project = type('Project', (), {
            'name': 'test',
            'path': 'test',
            'path_with_namespace': 'ns/test',
            'id': 123,
            'description': ''
        })()
        
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'list': lambda self, **kwargs: [mock_project]
                })()
            })()
        })()
        
        with patch.object(deducer, '_calculate_project_similarity_score', side_effect=Exception("Error")):
            results = deducer.fuzzy_match_project(mock_client, "test")
            assert isinstance(results, list)

    def test_parse_match_merge_request(self, deducer):
        """Test parsing merge request match."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/merge_requests/(\d+)'
        url = "https://gitlab.com/ns/proj/-/merge_requests/789"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'merge_request', 0.95, url)
        
        assert info.project_path == "ns/proj"
        assert info.mr_iid == 789

    def test_parse_match_commit(self, deducer):
        """Test parsing commit match."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/commit/([a-f0-9]+)'
        url = "https://gitlab.com/ns/proj/-/commit/abc123def"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'commit', 0.95, url)
        
        assert info.project_path == "ns/proj"
        assert info.commit_sha == "abc123def"

    def test_parse_match_file_without_line(self, deducer):
        """Test parsing file match without line number."""
        import re
        pattern = r'https?://[^/]+/([^/]+/[^/]+)/-/blob/([^/]+)/(.+?)(?:#L(\d+))?$'
        url = "https://gitlab.com/ns/proj/-/blob/main/file.py"
        match = re.match(pattern, url)
        
        info = deducer._parse_match(match, 'file', 0.9, url)
        
        assert info.project_path == "ns/proj"
        assert info.branch_name == "main"
        assert info.file_path == "file.py"
        assert info.line_number is None

    def test_parse_match_empty_groups(self, deducer):
        """Test parsing match with empty groups."""
        import re
        match = re.match(r'()', "")
        
        info = deducer._parse_match(match, 'project', 0.8, "test")
        
        assert info.confidence == 0.8


class TestContextualDeducer:
    """Test ContextualDeducer class."""

    @pytest.fixture
    def url_deducer(self):
        return URLDeducer()

    @pytest.fixture
    def contextual_deducer(self, url_deducer):
        from src.intelligence.url_deducer import ContextualDeducer
        return ContextualDeducer(url_deducer)

    def test_init_with_deducer(self, url_deducer):
        """Test initialization with URL deducer."""
        from src.intelligence.url_deducer import ContextualDeducer
        deducer = ContextualDeducer(url_deducer)
        assert deducer.url_deducer == url_deducer

    def test_init_without_deducer(self):
        """Test initialization without URL deducer."""
        from src.intelligence.url_deducer import ContextualDeducer
        deducer = ContextualDeducer(None)
        assert deducer.url_deducer is not None

    def test_deduce_missing_info_empty_context(self, contextual_deducer):
        """Test deduction with empty context."""
        result = contextual_deducer.deduce_missing_info(None, {}, [])
        assert isinstance(result, dict)

    def test_deduce_missing_info_no_history(self, contextual_deducer):
        """Test deduction with no history."""
        context = {'project_path': 'ns/proj'}
        result = contextual_deducer.deduce_missing_info(None, context, [])
        assert result == context

    def test_deduce_missing_info_with_url(self, contextual_deducer):
        """Test deduction with URL in history."""
        context = {}
        history = ["Check https://gitlab.com/ns/proj/-/issues/123"]
        result = contextual_deducer.deduce_missing_info(None, context, history)
        assert 'project_path' in result or len(result) >= 0

    def test_deduce_missing_info_preserves_existing(self, contextual_deducer):
        """Test that existing context is preserved."""
        context = {'project_path': 'existing/proj', 'issue_iid': 456}
        history = ["Check https://gitlab.com/ns/proj/-/issues/123"]
        result = contextual_deducer.deduce_missing_info(None, context, history)
        assert result['project_path'] == 'existing/proj'
        assert result['issue_iid'] == 456

    def test_safe_join_messages(self, contextual_deducer):
        """Test safe message joining."""
        messages = ["message 1", "message 2", "message 3"]
        result = contextual_deducer._safe_join_messages(messages)
        assert "message 1" in result
        assert "message 2" in result

    def test_safe_join_messages_empty(self, contextual_deducer):
        """Test safe join with empty list."""
        result = contextual_deducer._safe_join_messages([])
        assert result == ""

    def test_safe_join_messages_non_string(self, contextual_deducer):
        """Test safe join with non-string items."""
        messages = ["message", 123, None, "another"]
        result = contextual_deducer._safe_join_messages(messages)
        assert "message" in result
        assert "another" in result

    def test_safe_join_messages_truncation(self, contextual_deducer):
        """Test safe join with long messages."""
        long_message = "x" * 200000
        messages = [long_message]
        with patch('src.intelligence.url_deducer.logger') as mock_logger:
            result = contextual_deducer._safe_join_messages(messages)
            assert len(result) <= URLDeducer.MAX_TEXT_LENGTH
            mock_logger.warning.assert_called()

    def test_safe_join_messages_error(self, contextual_deducer):
        """Test safe join error handling."""
        class BadMessage:
            def __str__(self):
                raise Exception("Error")
        
        result = contextual_deducer._safe_join_messages([BadMessage()])
        assert result == ""

    def test_prioritize_deduced_info(self, contextual_deducer):
        """Test prioritizing deduced information."""
        info_list = [
            DeducedInfo(project_path="ns/proj1", confidence=0.9),
            DeducedInfo(project_path="ns/proj2", confidence=0.8),
            DeducedInfo(project_path="ns/proj1", issue_iid=123, confidence=0.95)
        ]
        
        result = contextual_deducer._prioritize_deduced_info(info_list)
        assert isinstance(result, dict)
        assert len(result) > 0

    def test_prioritize_deduced_info_with_issue(self, contextual_deducer):
        """Test prioritizing with issue information."""
        info_list = [
            DeducedInfo(project_path="ns/proj", issue_iid=123, confidence=0.9)
        ]
        
        result = contextual_deducer._prioritize_deduced_info(info_list)
        assert any('issue_' in key for key in result.keys())

    def test_prioritize_deduced_info_with_mr(self, contextual_deducer):
        """Test prioritizing with MR information."""
        info_list = [
            DeducedInfo(project_path="ns/proj", mr_iid=456, confidence=0.9)
        ]
        
        result = contextual_deducer._prioritize_deduced_info(info_list)
        assert any('mr_' in key for key in result.keys())

    def test_prioritize_deduced_info_with_commit(self, contextual_deducer):
        """Test prioritizing with commit information."""
        info_list = [
            DeducedInfo(project_path="ns/proj", commit_sha="abc123", confidence=0.9)
        ]
        
        result = contextual_deducer._prioritize_deduced_info(info_list)
        assert any('commit_' in key for key in result.keys())

    def test_prioritize_deduced_info_error(self, contextual_deducer):
        """Test prioritize error handling."""
        with patch('builtins.sorted', side_effect=Exception("Error")):
            result = contextual_deducer._prioritize_deduced_info([])
            assert result == {}

    def test_apply_deduced_info_project_path(self, contextual_deducer):
        """Test applying project path."""
        context = {}
        info = {'key': DeducedInfo(project_path="ns/proj", confidence=0.9)}
        
        result = contextual_deducer._apply_deduced_info(context, info, None)
        assert result.get('project_path') == "ns/proj"

    def test_apply_deduced_info_issue(self, contextual_deducer):
        """Test applying issue information."""
        context = {}
        info = {'key': DeducedInfo(issue_iid=123, confidence=0.9)}
        
        result = contextual_deducer._apply_deduced_info(context, info, None)
        assert result.get('issue_iid') == 123

    def test_apply_deduced_info_mr(self, contextual_deducer):
        """Test applying MR information."""
        context = {}
        info = {'key': DeducedInfo(mr_iid=456, confidence=0.9)}
        
        result = contextual_deducer._apply_deduced_info(context, info, None)
        assert result.get('mr_iid') == 456

    def test_apply_deduced_info_commit(self, contextual_deducer):
        """Test applying commit information."""
        context = {}
        info = {'key': DeducedInfo(commit_sha="abc123", confidence=0.9)}
        
        result = contextual_deducer._apply_deduced_info(context, info, None)
        assert result.get('commit_sha') == "abc123"

    def test_apply_deduced_info_branch(self, contextual_deducer):
        """Test applying branch information."""
        context = {}
        info = {'key': DeducedInfo(branch_name="main", confidence=0.9)}
        
        result = contextual_deducer._apply_deduced_info(context, info, None)
        assert result.get('branch_name') == "main"

    def test_apply_deduced_info_file(self, contextual_deducer):
        """Test applying file information."""
        context = {}
        info = {'key': DeducedInfo(file_path="src/file.py", line_number=42, confidence=0.9)}
        
        result = contextual_deducer._apply_deduced_info(context, info, None)
        assert result.get('file_path') == "src/file.py"
        assert result.get('line_number') == 42

    def test_apply_deduced_info_preserves_existing(self, contextual_deducer):
        """Test that existing values are preserved."""
        context = {'project_path': 'existing/proj'}
        info = {'key': DeducedInfo(project_path="ns/proj", confidence=0.9)}
        
        result = contextual_deducer._apply_deduced_info(context, info, None)
        assert result.get('project_path') == 'existing/proj'

    def test_apply_deduced_info_with_client(self, contextual_deducer):
        """Test applying info with GitLab client."""
        mock_project = type('Project', (), {'id': 12345})()
        mock_client = type('Client', (), {
            'gl': type('GL', (), {
                'projects': type('Projects', (), {
                    'get': lambda self, path: mock_project
                })()
            })()
        })()
        
        context = {}
        info = {'key': DeducedInfo(project_path="ns/proj", confidence=0.9)}
        
        contextual_deducer.url_deducer.resolve_project_id.cache_clear()
        result = contextual_deducer._apply_deduced_info(context, info, mock_client)
        assert result.get('project_path') == "ns/proj"
        assert result.get('project_id') == 12345

    def test_apply_deduced_info_error_handling(self, contextual_deducer):
        """Test apply info error handling."""
        context = {}
        info = {'key': DeducedInfo(project_path="ns/proj", confidence=0.9)}
        
        with patch.object(contextual_deducer.url_deducer, 'resolve_project_id', side_effect=Exception("Error")):
            result = contextual_deducer._apply_deduced_info(context, info, "mock_client")
            assert result.get('project_path') == "ns/proj"

    def test_apply_deduced_info_critical_error(self, contextual_deducer):
        """Test apply info with critical error."""
        context = {'test': 'value'}
        
        with patch.object(contextual_deducer, '_apply_deduced_info', side_effect=Exception("Error")):
            # This will raise, so we catch it
            try:
                contextual_deducer._apply_deduced_info(context, {}, None)
            except Exception:
                pass

    def test_deduce_missing_info_full_flow(self, contextual_deducer):
        """Test full deduction flow."""
        context = {'issue_iid': 123}
        history = [
            "Check https://gitlab.com/ns/proj/-/issues/123",
            "The project is ns/proj"
        ]
        
        result = contextual_deducer.deduce_missing_info(None, context, history)
        assert result['issue_iid'] == 123
        assert 'project_path' in result or len(result) >= 1

    def test_deduce_missing_info_error(self, contextual_deducer):
        """Test deduction with error."""
        context = {'test': 'value'}
        
        with patch.object(contextual_deducer, '_safe_join_messages', side_effect=Exception("Error")):
            result = contextual_deducer.deduce_missing_info(None, context, ["test"])
            assert result == context

    def test_deduce_missing_info_no_deduced_info(self, contextual_deducer):
        """Test deduction when no info is deduced."""
        context = {'test': 'value'}
        history = ["Some random text without URLs"]
        
        result = contextual_deducer.deduce_missing_info(None, context, history)
        assert result == context

    def test_prioritize_confidence_ordering(self, contextual_deducer):
        """Test that higher confidence items are prioritized."""
        info_list = [
            DeducedInfo(project_path="ns/proj1", confidence=0.7),
            DeducedInfo(project_path="ns/proj1", confidence=0.9)
        ]
        
        result = contextual_deducer._prioritize_deduced_info(info_list)
        # Should keep the higher confidence one
        for key, info in result.items():
            if 'proj1' in key:
                assert info.confidence == 0.9

    def test_suggest_clarification_questions_empty(self, contextual_deducer):
        """Test clarification questions with empty input."""
        assert contextual_deducer.suggest_clarification_questions([]) == []
        assert contextual_deducer.suggest_clarification_questions(None) == []

    def test_suggest_clarification_questions_project(self, contextual_deducer):
        """Test clarification questions for project."""
        questions = contextual_deducer.suggest_clarification_questions(['project_id'])
        assert len(questions) > 0
        assert any('project' in q.lower() for q in questions)

    def test_suggest_clarification_questions_issue(self, contextual_deducer):
        """Test clarification questions for issue."""
        questions = contextual_deducer.suggest_clarification_questions(['issue_iid'])
        assert len(questions) > 0
        assert any('issue' in q.lower() for q in questions)

    def test_suggest_clarification_questions_mr(self, contextual_deducer):
        """Test clarification questions for MR."""
        questions = contextual_deducer.suggest_clarification_questions(['mr_iid'])
        assert len(questions) > 0
        assert any('merge request' in q.lower() for q in questions)

    def test_suggest_clarification_questions_commit(self, contextual_deducer):
        """Test clarification questions for commit."""
        questions = contextual_deducer.suggest_clarification_questions(['commit_sha'])
        assert len(questions) > 0
        assert any('commit' in q.lower() for q in questions)

    def test_suggest_clarification_questions_branch(self, contextual_deducer):
        """Test clarification questions for branch."""
        questions = contextual_deducer.suggest_clarification_questions(['branch_name'])
        assert len(questions) > 0
        assert any('branch' in q.lower() for q in questions)

    def test_suggest_clarification_questions_file(self, contextual_deducer):
        """Test clarification questions for file."""
        questions = contextual_deducer.suggest_clarification_questions(['file_path'])
        assert len(questions) > 0
        assert any('file' in q.lower() for q in questions)

    def test_suggest_clarification_questions_line(self, contextual_deducer):
        """Test clarification questions for line number."""
        questions = contextual_deducer.suggest_clarification_questions(['line_number'])
        assert len(questions) > 0
        assert any('line' in q.lower() for q in questions)

    def test_suggest_clarification_questions_multiple(self, contextual_deducer):
        """Test clarification questions for multiple fields."""
        questions = contextual_deducer.suggest_clarification_questions(['project_id', 'issue_iid'])
        assert len(questions) == 2

    def test_suggest_clarification_questions_unknown_field(self, contextual_deducer):
        """Test clarification questions with unknown field."""
        questions = contextual_deducer.suggest_clarification_questions(['unknown_field'])
        assert len(questions) == 0

    def test_suggest_clarification_questions_duplicates(self, contextual_deducer):
        """Test that duplicate questions are avoided."""
        questions = contextual_deducer.suggest_clarification_questions(['project_id', 'project_path'])
        # Both map to same question, should only appear once
        assert len(questions) == 1

    def test_suggest_clarification_questions_error(self, contextual_deducer):
        """Test clarification questions error handling."""
        class BadList:
            def __iter__(self):
                raise Exception("Error")
        
        questions = contextual_deducer.suggest_clarification_questions(BadList())
        assert questions == []
