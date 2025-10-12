"""Project management tools."""

import logging
from typing import Any, Optional, List, Dict

# Removed dependency injection import

from ..core.decorators import gitlab_error_handler, tool_access_control
from ..domain.models import ContentContext
from ..intelligence.context_extractor import ContextExtractor
from ..tools.registry import gitlab_tool

logger = logging.getLogger(__name__)


def register_project_tools(mcp, gitlab_client, settings):
    """Register enhanced project management tools."""

    context_extractor = ContextExtractor()

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_projects",
        category="projects",
        description="List GitLab projects with filtering options and content processing",
        examples=[
            "List my projects: owned=true",
            "Search projects: search='react'",
            "Public projects: visibility='public'"
        ],
        keywords=["projects", "list", "search", "repositories"]
    )
    @gitlab_error_handler(error_category="projects", return_error_dict=False)
    @tool_access_control(required_tools=["projects"])
    async def gitlab_list_projects(
            owned: Optional[bool] = None,
            starred: Optional[bool] = None,
            visibility: Optional[str] = None,
            search: Optional[str] = None,
            max_results: int = 20
    ) -> List[Dict[str, Any]]:
        """
        List GitLab projects with filtering options and content processing.
        
        Args:
            owned: Filter by owned projects
            starred: Filter by starred projects  
            visibility: Filter by visibility (public, private, internal)
            search: Search term for project names/descriptions
            max_results: Maximum number of results (1-100)
            
        Returns:
            List of enhanced project objects with processed content
        """
        query_params = {"per_page": min(max_results, 100)}

        if owned:
            query_params["owned"] = True
        if starred:
            query_params["starred"] = True
        if visibility:
            query_params["visibility"] = visibility
        if search:
            query_params["search"] = search

        # Use enhanced client method
        projects = await gitlab_client.get_projects(**query_params)

        # Process project descriptions through content pipeline
        enhanced_projects = []
        for project in projects[:max_results]:
            if project.get('description'):
                context = ContentContext(
                    project_id=project['id'],
                    project_path=project.get('path_with_namespace')
                )

                processed_desc, enhanced_context = await gitlab_client._process_content(
                    project['description'], context
                )

                project['description'] = processed_desc
                project['_enhanced_context'] = enhanced_context.dict()

            enhanced_projects.append(project)

        return enhanced_projects

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project",
        category="projects",
        description="Get detailed project information with enhanced content processing",
        examples=[
            "Get project by ID: project_id='123'",
            "Get project by path: project_id='namespace/project-name'"
        ],
        keywords=["project", "details", "repository", "info"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project(project_id: str) -> Dict[str, Any]:
        """
        Get detailed project information with enhanced content processing.
        
        Args:
            project_id: Project ID or path (e.g., '123' or 'namespace/project')
            
        Returns:
            Enhanced project object with processed content and metadata
        """
        # Get project data
        project = await gitlab_client.get_project(project_id)

        # Process description through content pipeline
        if project.get('description'):
            context = ContentContext(
                project_id=project['id'],
                project_path=project.get('path_with_namespace')
            )

            processed_desc, enhanced_context = await gitlab_client._process_content(
                project['description'], context
            )

            project['description'] = processed_desc
            project['_enhanced_context'] = enhanced_context.dict()

        # Add computed fields from domain model
        from ..domain.models import GitLabProject
        try:
            project_model = GitLabProject(**project)
            project['_computed'] = {
                'namespace': project_model.namespace,
                'is_public': project_model.is_public,
                'activity_score': project_model.activity_score
            }
        except Exception as e:
            logger.warning(f"Could not create project model: {e}")

        return project

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_projects_smart",
        category="projects",
        description="Smart project search with context-aware filtering and entity extraction",
        examples=[
            "Find React projects: query='React components'",
            "Search by technology: query='Python machine learning'",
            "Find user projects: query='@username projects'"
        ],
        keywords=["search", "projects", "smart", "context", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["projects", "search"])
    async def gitlab_search_projects_smart(
            query: str,
            max_results: int = 10,
            include_archived: bool = False
    ) -> Dict[str, Any]:
        """
        Smart project search with context-aware filtering.
        
        Args:
            query: Search query (can include @mentions, keywords, etc.)
            max_results: Maximum results to return
            include_archived: Whether to include archived projects
            
        Returns:
            Search results with enhanced context and relevance scoring
        """
        # Process query through content pipeline to extract context
        context = ContentContext()
        processed_query, enhanced_context = await gitlab_client._process_content(query, context)

        # Build search parameters based on extracted context
        search_params = {
            "search": processed_query,
            "per_page": min(max_results, 50)
        }

        if not include_archived:
            search_params["archived"] = False

        # If user mentions found, add to search
        if enhanced_context.user_mentions:
            # Could enhance search to filter by user involvement
            logger.info(f"Found user mentions in query: {enhanced_context.user_mentions}")

        # Perform search
        projects = await gitlab_client.get_projects(**search_params)

        # Calculate relevance scores and enhance results
        enhanced_results = []
        for project in projects:
            # Calculate relevance score based on query match
            relevance_score = 0
            project_text = f"{project.get('name', '')} {project.get('description', '')}"

            # Simple relevance scoring
            query_words = processed_query.lower().split()
            for word in query_words:
                if word in project_text.lower():
                    relevance_score += 1

            project['_relevance_score'] = relevance_score
            enhanced_results.append(project)

        # Sort by relevance
        enhanced_results.sort(key=lambda x: x.get('_relevance_score', 0), reverse=True)

        return {
            'query': processed_query,
            'extracted_context': enhanced_context.dict(),
            'total_results': len(enhanced_results),
            'projects': enhanced_results[:max_results]
        }

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_members",
        category="projects",
        description="Get project members with role analysis",
        examples=["Get members: project_id='123'"],
        keywords=["members", "users", "access"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_members(
            project_id: Optional[str] = None,
            max_results: int = 50,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get project members with role analysis."""
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return {"error": "Project not specified"}

        try:
            project = gitlab_client.gl.projects.get(project_id)
            members = project.members.list(all=True)
            return {
                'project_id': project_id,
                'members': [m.asdict() for m in members]
            }
        except Exception as e:
            return {"error": f"Could not get project members: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_variables",
        category="projects",
        description="Get project variables",
        examples=["Get variables: project_id='123'"],
        keywords=["variables", "CI/CD", "config"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_variables(
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get project variables."""
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return {"error": "Project not specified"}

        try:
            project = gitlab_client.gl.projects.get(project_id)
            variables = project.variables.list()
            return {
                'project_id': project_id,
                'variables': [v.asdict() for v in variables]
            }
        except Exception as e:
            return {"error": f"Could not get project variables: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_statistics",
        category="projects",
        description="Get project statistics",
        examples=["Get stats: project_id='123'"],
        keywords=["statistics", "metrics", "analytics"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_statistics(
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get project statistics."""
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return {"error": "Project not specified"}

        try:
            project = gitlab_client.gl.projects.get(project_id)
            project_dict = project.asdict()

            stats = {
                'star_count': project_dict.get('star_count', 0),
                'forks_count': project_dict.get('forks_count', 0),
                'open_issues_count': project_dict.get('open_issues_count', 0),
                'created_at': project_dict.get('created_at'),
                'last_activity_at': project_dict.get('last_activity_at')
            }

            return {
                'project_id': project_id,
                'statistics': stats
            }
        except Exception as e:
            return {"error": f"Could not get project statistics: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_languages",
        category="projects",
        description="Get project programming languages",
        examples=["Get languages: project_id='123'"],
        keywords=["languages", "programming", "code"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_languages(
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get project programming languages."""
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return {"error": "Project not specified"}

        try:
            project = gitlab_client.gl.projects.get(project_id)
            languages = project.languages()
            return {
                'project_id': project_id,
                'languages': languages
            }
        except Exception as e:
            return {"error": f"Could not get project languages: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_project_forks",
        category="projects",
        description="List project forks with filtering options",
        examples=["List forks of project: project_id='123'"],
        keywords=["forks", "project", "repositories"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_list_project_forks(
            project_id: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List project forks with filtering options."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            forks = project.forks.list(per_page=min(max_results, 100))
            return [f.asdict() for f in forks][:max_results]
        except Exception as e:
            return [{"error": f"Could not get project forks: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_hooks",
        category="projects",
        description="Get project webhooks ",
        examples=["Get webhooks: project_id='123'"],
        keywords=["webhooks", "hooks", "project", "integrations"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_hooks(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project webhooks ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            hooks = project.hooks.list()
            return [h.asdict() for h in hooks]
        except Exception as e:
            return [{"error": f"Could not get project hooks: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_deploy_keys",
        category="projects",
        description="Get project deploy keys ",
        examples=["Get deploy keys: project_id='123'"],
        keywords=["deploy", "keys", "project", "security"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_deploy_keys(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project deploy keys ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            keys = project.keys.list()
            return [k.asdict() for k in keys]
        except Exception as e:
            return [{"error": f"Could not get project deploy keys: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_labels",
        category="projects",
        description="Get project labels ",
        examples=["Get labels: project_id='123'"],
        keywords=["labels", "project", "tags"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_labels(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project labels ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            labels = project.labels.list()
            return [l.asdict() for l in labels]
        except Exception as e:
            return [{"error": f"Could not get project labels: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_milestones",
        category="projects",
        description="Get project milestones with filtering options",
        examples=["Get milestones: project_id='123', state='active'"],
        keywords=["milestones", "project", "planning"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_milestones(
            project_id: str,
            state: str = "active",
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project milestones with filtering options."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            milestones = project.milestones.list(state=state)
            return [m.asdict() for m in milestones]
        except Exception as e:
            return [{"error": f"Could not get project milestones: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_environments",
        category="projects",
        description="Get project environments ",
        examples=["Get environments: project_id='123'"],
        keywords=["environments", "project", "deployment"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_environments(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project environments ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            environments = project.environments.list()
            return [e.asdict() for e in environments]
        except Exception as e:
            return [{"error": f"Could not get project environments: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_releases",
        category="projects",
        description="Get project releases ",
        examples=["Get releases: project_id='123', max_results=20"],
        keywords=["releases", "project", "versions"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_releases(
            project_id: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project releases ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            releases = project.releases.list(per_page=min(max_results, 100))
            return [r.asdict() for r in releases][:max_results]
        except Exception as e:
            return [{"error": f"Could not get project releases: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_snippets",
        category="projects",
        description="Get project code snippets ",
        examples=["Get snippets: project_id='123', max_results=20"],
        keywords=["snippets", "project", "code"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_snippets(
            project_id: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project code snippets ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            snippets = project.snippets.list(per_page=min(max_results, 100))
            return [s.asdict() for s in snippets][:max_results]
        except Exception as e:
            return [{"error": f"Could not get project snippets: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_access_tokens",
        category="projects",
        description="Get project access tokens ",
        examples=["Get access tokens: project_id='123'"],
        keywords=["tokens", "project", "access", "security"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_access_tokens(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project access tokens ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            tokens = project.access_tokens.list()
            return [t.asdict() for t in tokens]
        except Exception as e:
            return [{"error": f"Could not get project access tokens: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_badges",
        category="projects",
        description="Get project badges ",
        examples=["Get badges: project_id='123'"],
        keywords=["badges", "project", "status"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_badges(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project badges ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            badges = project.badges.list()
            return [b.asdict() for b in badges]
        except Exception as e:
            return [{"error": f"Could not get project badges: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_protected_branches",
        category="projects",
        description="Get project protected branches ",
        examples=["Get protected branches: project_id='123'"],
        keywords=["protected", "branches", "project", "security"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_protected_branches(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project protected branches ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            branches = project.protectedbranches.list()
            return [b.asdict() for b in branches]
        except Exception as e:
            return [{"error": f"Could not get project protected branches: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_protected_tags",
        category="projects",
        description="Get project protected tags ",
        examples=["Get protected tags: project_id='123'"],
        keywords=["protected", "tags", "project", "security"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_protected_tags(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get project protected tags ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return [{"error": "Project not specified"}]

        try:
            project = gitlab_client.gl.projects.get(project_id)
            tags = project.protectedtags.list()
            return [t.asdict() for t in tags]
        except Exception as e:
            return [{"error": f"Could not get project protected tags: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_push_rules",
        category="projects",
        description="Get project push rules ",
        examples=["Get push rules: project_id='123'"],
        keywords=["push", "rules", "project", "security"]
    )
    @gitlab_error_handler(error_category="projects")
    @tool_access_control(required_tools=["projects"])
    async def gitlab_get_project_push_rules(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get project push rules ."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return {"error": "Project not specified"}

        try:
            project = gitlab_client.gl.projects.get(project_id)
            rules = project.pushrules.get()
            return rules.asdict()
        except Exception as e:
            return {"error": f"Could not get project push rules: {str(e)}"}

    logger.info("Enhanced project tools registered successfully")
