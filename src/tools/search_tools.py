"""Search tools for GitLab resources."""

import logging
from typing import Any, Optional, List, Dict

# Removed dependency injection import

from ..core.decorators import gitlab_error_handler, tool_access_control
from ..domain.models import ContentContext
from ..intelligence.context_extractor import ContextExtractor
from ..intelligence.url_deducer import URLDeducer
from ..tools.registry import gitlab_tool

logger = logging.getLogger(__name__)


def register_search_tools(mcp, gitlab_client, settings):
    """Register enhanced search tools."""

    context_extractor = ContextExtractor()
    url_deducer = URLDeducer()

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_projects",
        category="search",
        description="Enhanced project search with intelligent filtering and relevance scoring",
        examples=["Search React projects: query='React components'"],
        keywords=["search", "projects", "repositories"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_projects(
            query: str,
            max_results: int = 10,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enhanced project search with context awareness."""
        # Process query through content pipeline
        context = ContentContext()
        processed_query, enhanced_context = await gitlab_client._process_content(query, context)

        params = {"search": processed_query, "per_page": min(max_results, 100)}
        projects = await gitlab_client.get_projects(**params)

        # Calculate relevance scores
        query_words = processed_query.lower().split()
        scored_projects = []

        for project in projects:
            score = 0
            project_text = f"{project.get('name', '')} {project.get('description', '')}".lower()

            for word in query_words:
                if word in project_text:
                    score += 1
                if word in project.get('name', '').lower():
                    score += 2

            scored_projects.append({**project, '_relevance_score': score})

        scored_projects.sort(key=lambda x: x.get('_relevance_score', 0), reverse=True)

        return {
            'query': processed_query,
            'total_results': len(scored_projects),
            'projects': scored_projects[:max_results]
        }

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_code",
        category="search",
        description="Enhanced code search with intelligent context deduction",
        examples=["Search code: project_id='123', query='function login'"],
        keywords=["search", "code", "files", "content"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_code(
            query: str,
            project_id: Optional[str] = None,
            ref: str = "main",
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enhanced code search with context deduction."""
        # Extract context if project not specified
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)

            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return {
                "error": "Project not specified",
                "suggestion": "Please provide a project ID or include project context"
            }

        try:
            project = gitlab_client.gl.projects.get(project_id)
            results = project.search("blobs", query, ref=ref, per_page=min(max_results, 100))

            return {
                'project_id': project_id,
                'query': query,
                'ref': ref,
                'total_results': len(results),
                'results': results[:max_results]
            }
        except Exception as e:
            return {"error": f"Code search failed: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_commits",
        category="search",
        description="Enhanced commit search with intelligent filtering",
        examples=["Search commits: project_id='123', query='fix bug'"],
        keywords=["search", "commits", "history", "changes"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_commits(
            query: str,
            project_id: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enhanced commit search with context awareness."""
        # Extract context if project not specified
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)

            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        if not project_id:
            return {
                "error": "Project not specified",
                "suggestion": "Please provide a project ID or include project context"
            }

        try:
            project = gitlab_client.gl.projects.get(project_id)
            results = project.search("commits", query, per_page=min(max_results, 100))

            # Enhance results with commit analysis
            enhanced_results = []
            for commit in results:
                commit_dict = commit.asdict() if hasattr(commit, 'asdict') else commit

                # Add computed fields from domain model
                from ..domain.models import GitLabCommit
                try:
                    commit_model = GitLabCommit(**commit_dict)
                    commit_dict['_computed'] = {
                        'is_merge_commit': commit_model.is_merge_commit,
                        'referenced_issues': commit_model.referenced_issues
                    }
                except Exception as e:
                    logger.warning(f"Could not create commit model: {e}")

                enhanced_results.append(commit_dict)

            return {
                'project_id': project_id,
                'query': query,
                'total_results': len(enhanced_results),
                'commits': enhanced_results[:max_results]
            }
        except Exception as e:
            return {"error": f"Commit search failed: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_users",
        category="search",
        description="Enhanced user search with intelligent filtering",
        examples=["Search users: query='john doe'"],
        keywords=["search", "users", "members", "people"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_users(
            query: str,
            max_results: int = 20,
            active_only: bool = True
    ) -> Dict[str, Any]:
        """Enhanced user search with filtering options."""
        try:
            params = {"search": query, "per_page": min(max_results, 100)}
            if active_only:
                params["active"] = True

            users = gitlab_client.gl.users.list(search=query, per_page=min(max_results, 100), active=active_only,
                                                get_all=False)

            # Enhance with computed fields
            enhanced_users = []
            for user in users:
                # Convert GitLab User object to dict
                user_dict = {
                    'id': user.id,
                    'username': user.username,
                    'name': user.name,
                    'email': getattr(user, 'email', None),
                    'state': user.state,
                    'avatar_url': user.avatar_url,
                    'web_url': user.web_url
                }

                from ..domain.models import GitLabUser
                try:
                    user_model = GitLabUser(**user_dict)
                    user_dict['_computed'] = {
                        'display_name': user_model.display_name,
                        'is_active': user_model.is_active
                    }
                except Exception as e:
                    logger.warning(f"Could not create user model: {e}")

                enhanced_users.append(user_dict)

            return {
                'query': query,
                'total_results': len(enhanced_users),
                'users': enhanced_users[:max_results]
            }
        except Exception as e:
            return {"error": f"User search failed: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_global_search",
        category="search",
        description="Enhanced global search across all accessible resources",
        examples=["Global search: query='authentication bug'"],
        keywords=["search", "global", "all", "comprehensive"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_global_search(
            query: str,
            scope: str = "all",  # all, projects, issues, merge_requests, milestones, users
            max_results: int = 20
    ) -> Dict[str, Any]:
        """Enhanced global search ."""
        try:
            # Process query through content pipeline
            context = ContentContext()
            processed_query, enhanced_context = await gitlab_client._process_content(query, context)

            results = {}

            if scope in ["all", "projects"]:
                try:
                    projects = gitlab_client.gl.search("projects", processed_query, per_page=max_results)
                    results['projects'] = [p.asdict() for p in projects]
                except:
                    results['projects'] = []

            if scope in ["all", "issues"]:
                try:
                    issues = gitlab_client.gl.search("issues", processed_query, per_page=max_results)
                    results['issues'] = [i.asdict() for i in issues]
                except:
                    results['issues'] = []

            if scope in ["all", "merge_requests"]:
                try:
                    mrs = gitlab_client.gl.search("merge_requests", processed_query, per_page=max_results)
                    results['merge_requests'] = [mr.asdict() for mr in mrs]
                except:
                    results['merge_requests'] = []

            if scope in ["all", "users"]:
                try:
                    users = gitlab_client.gl.search("users", processed_query, per_page=max_results)
                    results['users'] = [u.asdict() for u in users]
                except:
                    results['users'] = []

            # Calculate total results
            total_results = sum(len(v) for v in results.values())

            return {
                'query': processed_query,
                'scope': scope,
                'total_results': total_results,
                'results': results,
                'extracted_context': enhanced_context.dict()
            }

        except Exception as e:
            return {"error": f"Global search failed: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_issues",
        category="search",
        description="Search issues with filtering options and context awareness",
        examples=["Search issues: project_id='123', query='bug'"],
        keywords=["search", "issues", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_issues(
            project_id: str,
            query: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search issues with filtering options."""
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
            issues = project.issues.list(search=query, per_page=min(max_results, 100))
            return [i.asdict() for i in issues][:max_results]
        except Exception as e:
            return [{"error": f"Could not search issues: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_merge_requests",
        category="search",
        description="Search merge requests with filtering options",
        examples=["Search MRs: project_id='123', query='feature'"],
        keywords=["search", "merge requests", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_merge_requests(
            project_id: str,
            query: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search merge requests with filtering options."""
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
            mrs = project.mergerequests.list(search=query, per_page=min(max_results, 100))
            return [mr.asdict() for mr in mrs][:max_results]
        except Exception as e:
            return [{"error": f"Could not search merge requests: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_milestones",
        category="search",
        description="Search milestones with filtering options",
        examples=["Search milestones: project_id='123', query='v1'"],
        keywords=["search", "milestones", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_milestones(
            project_id: str,
            query: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search milestones with filtering options."""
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
            milestones = project.milestones.list(search=query, per_page=min(max_results, 100))
            return [m.asdict() for m in milestones][:max_results]
        except Exception as e:
            return [{"error": f"Could not search milestones: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_notes",
        category="search",
        description="Search notes/comments with filtering options",
        examples=["Search notes: project_id='123', query='bug'"],
        keywords=["search", "notes", "comments", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_notes(
            project_id: str,
            query: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search notes/comments with filtering options."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            # Search in issues and MR notes
            project = gitlab_client.gl.projects.get(project_id)
            results = []

            # Search issue notes
            issues = project.issues.list(per_page=50)
            for issue in issues:
                notes = issue.notes.list(per_page=20)
                for note in notes:
                    if query.lower() in note.body.lower():
                        results.append({
                            'type': 'issue_note',
                            'issue_iid': issue.iid,
                            'note': note.asdict()
                        })
                        if len(results) >= max_results:
                            return results

            return results[:max_results]
        except Exception as e:
            return [{"error": f"Could not search notes: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_wiki_blobs",
        category="search",
        description="Search wiki content with filtering options",
        examples=["Search wiki: project_id='123', query='documentation'"],
        keywords=["search", "wiki", "documentation", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_wiki_blobs(
            project_id: str,
            query: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search wiki content with filtering options."""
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
            wikis = project.wikis.list(per_page=min(max_results, 100))
            results = []

            for wiki in wikis:
                if query.lower() in wiki.title.lower() or query.lower() in wiki.content.lower():
                    results.append(wiki.asdict())

            return results[:max_results]
        except Exception as e:
            return [{"error": f"Could not search wiki: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_groups",
        category="search",
        description="Search groups with filtering options",
        examples=["Search groups: query='development'"],
        keywords=["search", "groups", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_groups(
            query: str,
            max_results: int = 10,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search groups with filtering options."""
        try:
            groups = gitlab_client.gl.groups.list(search=query, per_page=min(max_results, 100))
            return [g.asdict() for g in groups][:max_results]
        except Exception as e:
            return [{"error": f"Could not search groups: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_snippets",
        category="search",
        description="Search code snippets with filtering options",
        examples=["Search snippets: query='function'"],
        keywords=["search", "snippets", "code", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_snippets(
            query: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search code snippets with filtering options."""
        try:
            snippets = gitlab_client.gl.snippets.list(per_page=min(max_results, 100))
            results = []
            for snippet in snippets:
                if query.lower() in snippet.title.lower() or query.lower() in snippet.description.lower():
                    results.append(snippet.asdict())
            return results[:max_results]
        except Exception as e:
            return [{"error": f"Could not search snippets: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_by_filename",
        category="search",
        description="Search files by filename with filtering options",
        examples=["Search by filename: project_id='123', filename='config.py'"],
        keywords=["search", "filename", "files", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_by_filename(
            project_id: str,
            filename: str,
            ref: str = "main",
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search files by filename with filtering options."""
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
            # Use GitLab search API for better filename search
            search_results = project.search('blobs', filename, ref=ref)

            results = []
            for item in search_results[:max_results]:
                # Filter by exact filename match
                item_filename = item.get('basename') or item.get('filename', '')
                if filename.lower() in item_filename.lower():
                    result = {
                        'id': item.get('id'),
                        'name': item_filename,
                        'path': item.get('path', ''),
                        'type': 'blob',
                        'mode': '100644'
                    }
                    results.append(result)

            return results
        except Exception as e:
            return [{"error": f"Could not search by filename: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_by_file_extension",
        category="search",
        description="Search files by extension with filtering options",
        examples=["Search by extension: project_id='123', extension='py'"],
        keywords=["search", "extension", "files", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_by_file_extension(
            project_id: str,
            extension: str,
            ref: str = "main",
            max_results: int = 50,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search files by extension with filtering options."""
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
            # Use GitLab search API and filter by extension
            search_results = project.search('blobs', extension, ref=ref)

            results = []
            for item in search_results:
                # Filter by exact extension match
                item_filename = item.get('basename') or item.get('filename', '')
                item_path = item.get('path', '')
                if item_filename.endswith(f'.{extension}') or item_path.endswith(f'.{extension}'):
                    result = {
                        'id': item.get('id'),
                        'name': item_filename,
                        'path': item_path,
                        'type': 'blob',
                        'mode': '100644'
                    }
                    results.append(result)
                    if len(results) >= max_results:
                        break

            return results
        except Exception as e:
            return [{"error": f"Could not search by extension: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_projects_by_language",
        category="search",
        description="Search projects by programming language",
        examples=["Search by language: language='Python'"],
        keywords=["search", "projects", "language", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_projects_by_language(
            language: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search projects by programming language."""
        try:
            projects = gitlab_client.gl.projects.list(per_page=100)
            results = []
            for project in projects:
                try:
                    languages = project.languages()
                    if language in languages:
                        project_data = project.asdict()
                        project_data['languages'] = languages
                        results.append(project_data)
                        if len(results) >= max_results:
                            break
                except:
                    continue
            return results
        except Exception as e:
            return [{"error": f"Could not search by language: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_projects_by_topic",
        category="search",
        description="Search projects by topic/tag",
        examples=["Search by topic: topic='web'"],
        keywords=["search", "projects", "topic", "tags", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_projects_by_topic(
            topic: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search projects by topic/tag."""
        try:
            projects = gitlab_client.gl.projects.list(topic=topic, per_page=min(max_results, 100))
            return [p.asdict() for p in projects][:max_results]
        except Exception as e:
            return [{"error": f"Could not search by topic: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_recent_activity",
        category="search",
        description="Search recent project activity with filtering options",
        examples=["Search activity: project_id='123', action='pushed'"],
        keywords=["search", "activity", "recent", "events"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_recent_activity(
            project_id: str,
            action: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search recent project activity."""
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
            events = project.events.list(per_page=min(max_results, 100))

            if action:
                filtered_events = [e.asdict() for e in events if e.action_name == action]
                return filtered_events[:max_results]
            else:
                return [e.asdict() for e in events][:max_results]
        except Exception as e:
            return [{"error": f"Could not search recent activity: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_project_members_by_role",
        category="search",
        description="Search project members by access level with filtering options",
        examples=["Search members by role: project_id='123', access_level=30"],
        keywords=["search", "members", "role", "access", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_project_members_by_role(
            project_id: str,
            access_level: int,
            max_results: int = 50,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search project members by access level."""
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
            members = project.members.list(per_page=100)
            filtered = [m.asdict() for m in members if m.access_level == access_level]
            return filtered[:max_results]
        except Exception as e:
            return [{"error": f"Could not search members by role: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_labels_by_color",
        category="search",
        description="Search labels by color with filtering options",
        examples=["Search labels by color: project_id='123', color='#FF0000'"],
        keywords=["search", "labels", "color", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_labels_by_color(
            project_id: str,
            color: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search labels by color."""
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
            labels = project.labels.list()
            filtered = [l.asdict() for l in labels if l.color.lower() == color.lower()]
            return filtered[:max_results]
        except Exception as e:
            return [{"error": f"Could not search labels by color: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_environments_by_state",
        category="search",
        description="Search environments by state with filtering options",
        examples=["Search environments: project_id='123', state='available'"],
        keywords=["search", "environments", "state", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_environments_by_state(
            project_id: str,
            state: str,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search environments by state."""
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
            environments = project.environments.list()
            filtered = [e.asdict() for e in environments if e.state == state]
            return filtered[:max_results]
        except Exception as e:
            return [{"error": f"Could not search environments by state: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_releases_by_tag_pattern",
        category="search",
        description="Search releases by tag pattern with filtering options",
        examples=["Search releases: project_id='123', pattern='v*'"],
        keywords=["search", "releases", "tags", "pattern", "filter"]
    )
    @gitlab_error_handler(error_category="search")
    @tool_access_control(required_tools=["search"])
    async def gitlab_search_releases_by_tag_pattern(
            project_id: Optional[str] = None,
            pattern: str = "v*",
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search releases by tag pattern."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            if not project_id:
                # Find a project with releases
                projects = gitlab_client.gl.projects.list(per_page=50)
                for proj in projects:
                    try:
                        releases = proj.releases.list(per_page=1)
                        if releases:
                            project_id = str(proj.id)
                            break
                    except:
                        continue

                if not project_id:
                    return [{"error": "No projects with releases found"}]

            project = gitlab_client.gl.projects.get(project_id)
            releases = project.releases.list(per_page=100)
            filtered = [r.asdict() for r in releases if pattern.lower() in r.tag_name.lower()]
            return filtered[:max_results]
        except Exception as e:
            return [{"error": f"Could not search releases by tag pattern: {str(e)}"}]

    logger.info("Enhanced search tools registered successfully")
