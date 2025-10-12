"""Issue management tools."""

import logging
from typing import Any, Optional, List, Dict

# Removed dependency injection import

from ..core.decorators import gitlab_error_handler, tool_access_control
from ..domain.models import ContentContext
from ..intelligence.context_extractor import ContextExtractor
from ..intelligence.url_deducer import URLDeducer
from ..tools.registry import gitlab_tool

logger = logging.getLogger(__name__)


def register_issue_tools(mcp, gitlab_client, settings):
    """Register enhanced issue management tools."""

    context_extractor = ContextExtractor()
    url_deducer = URLDeducer()

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issues_smart",
        category="issues",
        description="Smart issue listing with context-aware filtering and content processing",
        examples=[
            "List open issues: state='opened'",
            "My assigned issues: assignee_username='current_user'",
            "Recent bugs: labels='bug', created_after='2024-01-01'"
        ],
        keywords=["issues", "bugs", "tickets", "list", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issues_smart(
            project_id: Optional[str] = None,
            state: Optional[str] = "opened",
            labels: Optional[str] = None,
            assignee_username: Optional[str] = None,
            author_username: Optional[str] = None,
            search: Optional[str] = None,
            created_after: Optional[str] = None,
            created_before: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Smart issue listing with context-aware filtering.
        
        Args:
            project_id: Project ID or path (auto-deduced if not provided)
            state: Issue state (opened, closed, all)
            labels: Comma-separated labels to filter by
            assignee_username: Filter by assignee
            author_username: Filter by author
            search: Search term in title/description
            created_after: Issues created after date (YYYY-MM-DD)
            created_before: Issues created before date (YYYY-MM-DD)
            max_results: Maximum results to return
            conversation_context: Additional context from conversation
            
        Returns:
            Enhanced issue list with processed content and suggestions
        """
        # Extract context if project not specified
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)

            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        # If still no project, suggest clarification
        if not project_id:
            return {
                "error": "Project not specified",
                "suggestion": "Please provide a project ID, project path, or include project context in your message",
                "help": "Example: 'List issues for namespace/project-name' or 'Show issues in project 123'"
            }

        # Build query parameters
        query_params = {
            "state": state,
            "per_page": min(max_results, 100)
        }

        if labels:
            query_params["labels"] = labels
        if assignee_username:
            query_params["assignee_username"] = assignee_username
        if author_username:
            query_params["author_username"] = author_username
        if search:
            query_params["search"] = search
        if created_after:
            query_params["created_after"] = created_after
        if created_before:
            query_params["created_before"] = created_before

        # Get issues with content processing
        issues = await gitlab_client.get_issues(project_id, **query_params)

        # Enhance with computed properties
        enhanced_issues = []
        for issue in issues:
            # Add computed fields from domain model
            from ..domain.models import GitLabIssue
            try:
                issue_model = GitLabIssue(**issue)
                issue['_computed'] = {
                    'is_overdue': issue_model.is_overdue,
                    'priority_labels': issue_model.priority_labels,
                    'type_labels': issue_model.type_labels
                }
            except Exception as e:
                logger.warning(f"Could not create issue model: {e}")

            enhanced_issues.append(issue)

        return {
            'project_id': project_id,
            'filters_applied': query_params,
            'total_results': len(enhanced_issues),
            'issues': enhanced_issues[:max_results]
        }

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_issue_smart",
        category="issues",
        description="Get detailed issue information ",
        examples=[
            "Get issue by URL: issue_ref='https://gitlab.com/project/repo/-/issues/123'",
            "Get issue by reference: issue_ref='namespace/project#123'",
            "Get issue with context: project_id='123', issue_iid=456"
        ],
        keywords=["issue", "details", "get", "smart", "context"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_get_issue_smart(
            issue_ref: Optional[str] = None,
            project_id: Optional[str] = None,
            issue_iid: Optional[int] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get detailed issue information .
        
        Args:
            issue_ref: Issue reference (URL, project#123, etc.)
            project_id: Project ID or path
            issue_iid: Issue internal ID
            conversation_context: Additional context from conversation
            
        Returns:
            Enhanced issue details with processed content and related information
        """
        # Deduce context from issue_ref if provided
        if issue_ref:
            deduced_info = url_deducer.deduce_from_text(issue_ref)
            if deduced_info:
                info = deduced_info[0]  # Take first match
                if info.project_path and not project_id:
                    project_id = info.project_path
                if info.issue_iid and not issue_iid:
                    issue_iid = info.issue_iid

        # Extract from conversation context if still missing
        if (not project_id or not issue_iid) and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)

            if not project_id:
                if context.project_id:
                    project_id = str(context.project_id)
                elif context.project_path:
                    project_id = context.project_path

            if not issue_iid and context.issue_iid:
                issue_iid = context.issue_iid

        # Validate required parameters
        missing = []
        if not project_id:
            missing.append("project_id")
        if not issue_iid:
            missing.append("issue_iid")

        if missing:
            suggestions = context_extractor.suggest_missing_context(
                ContentContext(project_id=int(project_id) if project_id and project_id.isdigit() else None),
                'get_issue'
            )
            return {
                "error": f"Missing required parameters: {', '.join(missing)}",
                "suggestions": suggestions,
                "help": "Provide issue URL, project#issue format, or specify project_id and issue_iid"
            }

        # Get issue details
        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            issue_dict = issue.asdict()

            # Process description through content pipeline
            if issue_dict.get('description'):
                context = ContentContext(
                    project_id=int(project_id) if str(project_id).isdigit() else None,
                    project_path=project_id if not str(project_id).isdigit() else None,
                    issue_iid=issue_iid
                )

                processed_desc, enhanced_context = await gitlab_client._process_content(
                    issue_dict['description'], context
                )

                issue_dict['description'] = processed_desc
                issue_dict['_enhanced_context'] = enhanced_context.dict()

            # Add computed fields
            from ..domain.models import GitLabIssue
            try:
                issue_model = GitLabIssue(**issue_dict)
                issue_dict['_computed'] = {
                    'is_overdue': issue_model.is_overdue,
                    'priority_labels': issue_model.priority_labels,
                    'type_labels': issue_model.type_labels
                }
            except Exception as e:
                logger.warning(f"Could not create issue model: {e}")

            # Get related information
            related_info = {}

            # Get issue comments (first 5)
            try:
                notes = issue.notes.list(per_page=5)
                related_info['recent_comments'] = [note.asdict() for note in notes]
            except Exception as e:
                logger.warning(f"Could not fetch issue comments: {e}")

            # Get related MRs if mentioned in description
            if issue_dict.get('_enhanced_context', {}).get('mr_references'):
                related_info['mentioned_mrs'] = issue_dict['_enhanced_context']['mr_references']

            return {
                'issue': issue_dict,
                'related_info': related_info,
                'deduction_used': bool(issue_ref or conversation_context)
            }

        except Exception as e:
            return {"error": f"Could not fetch issue: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_issues_contextual",
        category="issues",
        description="Contextual issue search with intelligent filtering and relevance scoring",
        examples=[
            "Search bugs: query='login error', labels='bug'",
            "Find my issues: query='assigned to me'",
            "Recent critical issues: query='critical priority urgent'"
        ],
        keywords=["search", "issues", "contextual", "intelligent", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["issues", "search"])
    async def gitlab_search_issues_contextual(
            query: str,
            project_id: Optional[str] = None,
            scope: str = "all",  # all, assigned, created, mentioned
            max_results: int = 15,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Contextual issue search with intelligent filtering.
        
        Args:
            query: Search query with natural language support
            project_id: Project to search in (auto-deduced if not provided)
            scope: Search scope (all, assigned, created, mentioned)
            max_results: Maximum results to return
            conversation_context: Additional context from conversation
            
        Returns:
            Contextual search results with relevance scoring and suggestions
        """
        # Process query through content pipeline
        context = ContentContext()
        processed_query, enhanced_context = await gitlab_client._process_content(query, context)

        # Deduce project if not specified
        if not project_id:
            if enhanced_context.project_id:
                project_id = str(enhanced_context.project_id)
            elif enhanced_context.project_path:
                project_id = enhanced_context.project_path
            elif conversation_context:
                entities = context_extractor.extract_entities(conversation_context)
                conv_context = context_extractor.build_context_from_entities(entities)
                if conv_context.project_id:
                    project_id = str(conv_context.project_id)
                elif conv_context.project_path:
                    project_id = conv_context.project_path

        # Build search parameters
        search_params = {
            "search": processed_query,
            "per_page": min(max_results, 50),
            "state": "all"
        }

        # Apply scope-based filtering
        if scope == "assigned":
            search_params["assignee_username"] = "current_user"
        elif scope == "created":
            search_params["author_username"] = "current_user"

        # Extract labels from query for filtering
        label_keywords = ['bug', 'feature', 'enhancement', 'critical', 'high', 'medium', 'low']
        found_labels = [keyword for keyword in label_keywords if keyword in query.lower()]
        if found_labels:
            search_params["labels"] = ",".join(found_labels)

        # Perform search
        if project_id:
            issues = await gitlab_client.get_issues(project_id, **search_params)
            search_scope = f"project {project_id}"
        else:
            # Global search across accessible projects
            try:
                # Use GitLab's global issue search
                issues_search = gitlab_client.gl.search('issues', processed_query, per_page=max_results)
                issues = [issue.asdict() for issue in issues_search]
                search_scope = "all accessible projects"
            except Exception as e:
                logger.error(f"Global issue search failed: {e}")
                return {
                    "error": "Could not perform search",
                    "suggestion": "Please specify a project or provide project context",
                    "help": "Example: 'Search for login bugs in namespace/project'"
                }

        query_words = processed_query.lower().split()
        scored_issues = []

        for issue in issues:
            score = 0
            issue_text = f"{issue.get('title', '')} {issue.get('description', '')}".lower()

            # Score based on query word matches
            for word in query_words:
                if word in issue_text:
                    score += 1
                if word in issue.get('title', '').lower():
                    score += 2  # Title matches are more important

            # Boost recent issues
            try:
                from datetime import datetime, timedelta
                created_at = datetime.fromisoformat(issue['created_at'].replace('Z', '+00:00'))
                if datetime.now() - created_at.replace(tzinfo=None) < timedelta(days=30):
                    score += 0.5
            except:
                pass

            # Boost issues with matching labels
            issue_labels = issue.get('labels', [])
            for label in found_labels:
                if any(label in issue_label.lower() for issue_label in issue_labels):
                    score += 1

            scored_issues.append({
                **issue,
                '_relevance_score': score
            })

        # Sort by relevance
        scored_issues.sort(key=lambda x: x.get('_relevance_score', 0), reverse=True)

        return {
            'query': processed_query,
            'search_scope': search_scope,
            'extracted_context': enhanced_context.dict(),
            'filters_applied': search_params,
            'total_results': len(scored_issues),
            'issues': scored_issues[:max_results]
        }

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issues",
        category="issues",
        description="List issues with filtering options and context awareness",
        examples=["List issues: project_id='123', state='opened', assignee='user'"],
        keywords=["issues", "list", "filter", "assignee"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issues(
            project_id: str,
            state: str = "opened",
            assignee_username: Optional[str] = None,
            author_username: Optional[str] = None,
            labels: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List issues with filtering options."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            params = {"state": state, "per_page": min(max_results, 100)}
            if assignee_username:
                params["assignee_username"] = assignee_username
            if author_username:
                params["author_username"] = author_username
            if labels:
                params["labels"] = labels

            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(**params)
            return [i.asdict() for i in issues][:max_results]
        except Exception as e:
            return [{"error": f"Could not list issues: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_issue",
        category="issues",
        description="Get detailed issue information  accepts issue_iid as numeric value",
        examples=["Get issue: project_id='123', issue_iid=1"],
        keywords=["issue", "get", "details"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_get_issue(
            project_id: str,
            issue_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get detailed issue information."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.issue_iid:
                issue_iid = context.issue_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            return issue.asdict()
        except Exception as e:
            return {"error": f"Could not get issue: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_issue_notes",
        category="issues",
        description="Get issue notes/comments ",
        examples=["Get issue notes: project_id='123', issue_iid=1"],
        keywords=["issue", "notes", "comments"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_get_issue_notes(
            project_id: str,
            issue_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get issue notes/comments."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.issue_iid:
                issue_iid = context.issue_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            notes = issue.notes.list()
            return [n.asdict() for n in notes]
        except Exception as e:
            return [{"error": f"Could not get issue notes: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_issue_time_stats",
        category="issues",
        description="Get issue time tracking statistics",
        examples=["Get time stats: project_id='123', issue_iid=1"],
        keywords=["issue", "time", "tracking", "stats"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_get_issue_time_stats(
            project_id: str,
            issue_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get issue time tracking statistics."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.issue_iid:
                issue_iid = context.issue_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            stats = issue.time_stats()
            return {
                'project_id': project_id,
                'issue_iid': issue_iid,
                'time_stats': stats
            }
        except Exception as e:
            return {"error": f"Could not get time stats: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_issue_participants",
        category="issues",
        description="Get issue participants ",
        examples=["Get participants: project_id='123', issue_iid=1"],
        keywords=["issue", "participants", "users"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_get_issue_participants(
            project_id: str,
            issue_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get issue participants."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.issue_iid:
                issue_iid = context.issue_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            participants = issue.participants()
            return participants if isinstance(participants, list) else [participants]
        except Exception as e:
            return [{"error": f"Could not get participants: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issue_links",
        category="issues",
        description="List issue links ",
        examples=["List issue links: project_id='123', issue_iid=1"],
        keywords=["issue", "links", "relationships"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issue_links(
            project_id: str,
            issue_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List issue links."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.issue_iid:
                issue_iid = context.issue_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            links = issue.links.list()
            return [l.asdict() for l in links]
        except Exception as e:
            return [{"error": f"Could not get issue links: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_issue_resource_label_events",
        category="issues",
        description="Get issue label events ",
        examples=["Get label events: project_id='123', issue_iid=1"],
        keywords=["issue", "labels", "events", "history"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_get_issue_resource_label_events(
            project_id: str,
            issue_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get issue label events."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.issue_iid:
                issue_iid = context.issue_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            events = issue.resourcelabelevents.list()
            return [e.asdict() for e in events]
        except Exception as e:
            return [{"error": f"Could not get label events: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_issue_resource_milestone_events",
        category="issues",
        description="Get issue milestone events ",
        examples=["Get milestone events: project_id='123', issue_iid=1"],
        keywords=["issue", "milestone", "events", "history"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_get_issue_resource_milestone_events(
            project_id: str,
            issue_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get issue milestone events."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.issue_iid:
                issue_iid = context.issue_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            events = issue.resourcemilestoneevents.list()
            return [e.asdict() for e in events]
        except Exception as e:
            return [{"error": f"Could not get milestone events: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_issue_resource_state_events",
        category="issues",
        description="Get issue state events ",
        examples=["Get state events: project_id='123', issue_iid=1"],
        keywords=["issue", "state", "events", "history"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_get_issue_resource_state_events(
            project_id: str,
            issue_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get issue state events."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.issue_iid:
                issue_iid = context.issue_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            events = issue.resourcestateevents.list()
            return [e.asdict() for e in events]
        except Exception as e:
            return [{"error": f"Could not get state events: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issues_by_milestone",
        category="issues",
        description="List issues by milestone with filtering options",
        examples=["List by milestone: project_id='123', milestone='v1.0'"],
        keywords=["issues", "milestone", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issues_by_milestone(
            project_id: str,
            milestone: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List issues by milestone."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(milestone=milestone, per_page=min(max_results, 100))
            return [i.asdict() for i in issues][:max_results]
        except Exception as e:
            return [{"error": f"Could not list issues by milestone: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issues_by_labels",
        category="issues",
        description="List issues by labels with filtering options",
        examples=["List by labels: project_id='123', labels='bug,critical'"],
        keywords=["issues", "labels", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issues_by_labels(
            project_id: str,
            labels: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List issues by labels."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(labels=labels, per_page=min(max_results, 100))
            return [i.asdict() for i in issues][:max_results]
        except Exception as e:
            return [{"error": f"Could not list issues by labels: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_overdue_issues",
        category="issues",
        description="List overdue issues with filtering options",
        examples=["List overdue: project_id='123'"],
        keywords=["issues", "overdue", "deadline", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_overdue_issues(
            project_id: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List overdue issues."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            from datetime import datetime
            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(state='opened', per_page=100)
            overdue = []
            now = datetime.now()

            for issue in issues:
                if issue.due_date:
                    due_date = datetime.strptime(issue.due_date, '%Y-%m-%d')
                    if due_date < now:
                        overdue.append(issue.asdict())
                        if len(overdue) >= max_results:
                            break
            return overdue
        except Exception as e:
            return [{"error": f"Could not list overdue issues: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issues_without_assignee",
        category="issues",
        description="List issues without assignee with filtering options",
        examples=["List unassigned: project_id='123'"],
        keywords=["issues", "unassigned", "assignee", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issues_without_assignee(
            project_id: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List issues without assignee."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(assignee_id='None', per_page=min(max_results, 100))
            return [i.asdict() for i in issues][:max_results]
        except Exception as e:
            return [{"error": f"Could not list unassigned issues: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issues_without_milestone",
        category="issues",
        description="List issues without milestone with filtering options",
        examples=["List without milestone: project_id='123'"],
        keywords=["issues", "milestone", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issues_without_milestone(
            project_id: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List issues without milestone."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(milestone='None', per_page=min(max_results, 100))
            return [i.asdict() for i in issues][:max_results]
        except Exception as e:
            return [{"error": f"Could not list issues without milestone: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issues_without_labels",
        category="issues",
        description="List issues without labels with filtering options",
        examples=["List without labels: project_id='123'"],
        keywords=["issues", "labels", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issues_without_labels(
            project_id: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List issues without labels."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(per_page=100)
            unlabeled = []

            for issue in issues:
                if not issue.labels:
                    unlabeled.append(issue.asdict())
                    if len(unlabeled) >= max_results:
                        break
            return unlabeled
        except Exception as e:
            return [{"error": f"Could not list unlabeled issues: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issues_by_weight",
        category="issues",
        description="List issues by weight with filtering options",
        examples=["List by weight: project_id='123', weight=5"],
        keywords=["issues", "weight", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issues_by_weight(
            project_id: str,
            weight: int,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List issues by weight."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(weight=weight, per_page=min(max_results, 100))
            return [i.asdict() for i in issues][:max_results]
        except Exception as e:
            return [{"error": f"Could not list issues by weight: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_confidential_issues",
        category="issues",
        description="List confidential issues with filtering options",
        examples=["List confidential: project_id='123'"],
        keywords=["issues", "confidential", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_confidential_issues(
            project_id: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List confidential issues."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(confidential=True, per_page=min(max_results, 100))
            return [i.asdict() for i in issues][:max_results]
        except Exception as e:
            return [{"error": f"Could not list confidential issues: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_issue_related_merge_requests",
        category="issues",
        description="Get merge requests related to an issue",
        examples=["Get related MRs: project_id='123', issue_iid=1"],
        keywords=["issue", "merge requests", "related"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_get_issue_related_merge_requests(
            project_id: str,
            issue_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get merge requests related to an issue."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.issue_iid:
                issue_iid = context.issue_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            mrs = issue.related_merge_requests()
            return [mr.asdict() for mr in mrs]
        except Exception as e:
            return [{"error": f"Could not get related merge requests: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_issues_by_epic",
        category="issues",
        description="List issues by epic with filtering options",
        examples=["List by epic: project_id='123', epic_id=1"],
        keywords=["issues", "epic", "filter"]
    )
    @gitlab_error_handler(error_category="issues")
    @tool_access_control(required_tools=["issues"])
    async def gitlab_list_issues_by_epic(
            project_id: str,
            epic_id: int,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List issues by epic."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            project = gitlab_client.gl.projects.get(project_id)
            issues = project.issues.list(epic_id=epic_id, per_page=min(max_results, 100))
            return [i.asdict() for i in issues][:max_results]
        except Exception as e:
            return [{"error": f"Could not list issues by epic: {str(e)}"}]

    logger.info("Enhanced issue tools registered successfully")
