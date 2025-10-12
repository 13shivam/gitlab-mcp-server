"""General GitLab tools."""

import logging
import re
from typing import Any, Optional, List, Dict

from ..core.decorators import gitlab_error_handler, tool_access_control
from ..intelligence.context_extractor import ContextExtractor
from ..tools.registry import gitlab_tool

logger = logging.getLogger(__name__)


def _smart_file_search_suggestions(project, filename, ref="develop"):
    """Helper function to provide smart file search suggestions."""
    try:
        search_results = project.search('blobs', filename, get_all=True)
        all_results = list(search_results)
        matching_paths = [item.get('path') for item in all_results if item.get('path', '').endswith(filename)]

        if len(matching_paths) == 1:
            return {"single_match": matching_paths[0]}
        elif len(matching_paths) > 1:
            suggestions = []
            for path in matching_paths[:5]:
                try:
                    for branch in ["develop", "main", "master"]:
                        try:
                            file_info = project.files.get(file_path=path, ref=branch)
                            suggestions.append({
                                "path": path,
                                "branch": branch,
                                "last_commit_id": file_info.last_commit_id,
                                "suggestion": f"Use: ref='{branch}', file_path='{path}'"
                            })
                            break
                        except:
                            continue
                except:
                    suggestions.append({
                        "path": path,
                        "branch": "unknown",
                        "suggestion": f"Try: file_path='{path}'"
                    })

            return {
                "multiple_matches": {
                    "message": f"Found {len(matching_paths)} '{filename}' files",
                    "count": len(matching_paths),
                    "suggestions": suggestions,
                    "hint": "Please specify the exact file_path and ref (branch) you want",
                    "example": f"Use: {{\"file_path\": \"{matching_paths[0]}\", \"ref\": \"develop\"}}"
                }
            }
        else:
            return {"no_matches": f"File '{filename}' not found in project"}
    except Exception as e:
        return {"search_error": f"Could not search for file: {str(e)}"}


def register_general_tools(mcp, gitlab_client, settings):
    """Register enhanced general tools."""

    context_extractor = ContextExtractor()

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_current_user",
        category="general",
        description="Get current user information ",
        examples=["Get current user info"],
        keywords=["user", "current", "profile"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_current_user(
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get current user information."""
        try:
            user = gitlab_client.gl.user
            return user.asdict()
        except Exception as e:
            return {"error": f"Could not get current user: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_server_version",
        category="general",
        description="Get GitLab server version ",
        examples=["Get server version"],
        keywords=["server", "version", "info"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_server_version(
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get GitLab server version."""
        try:
            version = gitlab_client.gl.version()
            if isinstance(version, tuple):
                return {"version": version[0], "revision": version[1]}
            return {"version": str(version)}
        except Exception as e:
            return {"error": f"Could not get server version: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_projects_general",
        category="general",
        description="List projects with general enhanced filtering",
        examples=["List projects: owned=true"],
        keywords=["projects", "list", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_list_projects_general(
            owned: Optional[bool] = None,
            starred: Optional[bool] = None,
            visibility: Optional[str] = None,
            search: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List projects with general enhanced filtering."""
        try:
            params = {"per_page": min(max_results, 100)}
            if owned is not None:
                params["owned"] = owned
            if starred is not None:
                params["starred"] = starred
            if visibility:
                params["visibility"] = visibility
            if search:
                params["search"] = search

            projects = gitlab_client.gl.projects.list(**params)
            return [p.asdict() for p in projects][:max_results]
        except Exception as e:
            return [{"error": f"Could not list projects: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_project_general",
        category="general",
        description="Get project information with general enhanced processing",
        examples=["Get project: project_id='123'"],
        keywords=["project", "get", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_project_general(
            project_id: str,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get project information."""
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
            return project.asdict()
        except Exception as e:
            return {"error": f"Could not get project: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_projects_general",
        category="general",
        description="Search projects with general enhanced filtering",
        examples=["Search projects: query='react'"],
        keywords=["search", "projects", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_search_projects_general(
            query: str,
            max_results: int = 10,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search projects with general enhanced filtering."""
        try:
            projects = gitlab_client.gl.projects.list(search=query, per_page=min(max_results, 100))
            return [p.asdict() for p in projects][:max_results]
        except Exception as e:
            return [{"error": f"Could not search projects: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_merge_requests_general",
        category="general",
        description="List merge requests with general enhanced filtering",
        examples=["List MRs: project_id='123', state='opened'"],
        keywords=["merge requests", "list", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_list_merge_requests_general(
            project_id: str,
            state: str = "opened",
            assignee_username: Optional[str] = None,
            author_username: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List merge requests with general enhanced filtering."""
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

            project = gitlab_client.gl.projects.get(project_id)
            mrs = project.mergerequests.list(**params)
            return [mr.asdict() for mr in mrs][:max_results]
        except Exception as e:
            return [{"error": f"Could not list merge requests: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_merge_request_general",
        category="general",
        description="Get merge request with general enhanced processing",
        examples=["Get MR: project_id='123', mr_iid=1"],
        keywords=["merge request", "get", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_merge_request_general(
            project_id: str,
            mr_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get merge request with general enhanced processing."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.mr_iid:
                mr_iid = context.mr_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            mr = project.mergerequests.get(mr_iid)
            return mr.asdict()
        except Exception as e:
            return {"error": f"Could not get merge request: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_changes_general",
        category="general",
        description="Get MR changes with general enhanced processing",
        examples=["Get MR changes: project_id='123', mr_iid=1"],
        keywords=["merge request", "changes", "diff", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_mr_changes_general(
            project_id: str,
            mr_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get MR changes with general enhanced processing."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.mr_iid:
                mr_iid = context.mr_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            mr = project.mergerequests.get(mr_iid)
            changes = mr.changes()
            return changes
        except Exception as e:
            return {"error": f"Could not get MR changes: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_commits_general",
        category="general",
        description="Get MR commits with general enhanced processing",
        examples=["Get MR commits: project_id='123', mr_iid=1"],
        keywords=["merge request", "commits", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_mr_commits_general(
            project_id: str,
            mr_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get MR commits with general enhanced processing."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.mr_iid:
                mr_iid = context.mr_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            mr = project.mergerequests.get(mr_iid)
            commits = mr.commits()
            return [c.asdict() for c in commits]
        except Exception as e:
            return [{"error": f"Could not get MR commits: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_discussions_general",
        category="general",
        description="Get MR discussions with general enhanced processing",
        examples=["Get MR discussions: project_id='123', mr_iid=1"],
        keywords=["merge request", "discussions", "comments", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_mr_discussions_general(
            project_id: str,
            mr_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get MR discussions with general enhanced processing."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.mr_iid:
                mr_iid = context.mr_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            mr = project.mergerequests.get(mr_iid)
            discussions = mr.discussions.list()
            return [d.asdict() for d in discussions]
        except Exception as e:
            return [{"error": f"Could not get MR discussions: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_pipelines_general",
        category="general",
        description="Get MR pipelines with general enhanced processing",
        examples=["Get MR pipelines: project_id='123', mr_iid=1"],
        keywords=["merge request", "pipelines", "ci", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_mr_pipelines_general(
            project_id: str,
            mr_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get MR pipelines with general enhanced processing."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.mr_iid:
                mr_iid = context.mr_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            mr = project.mergerequests.get(mr_iid)
            pipelines = mr.pipelines.list(get_all=False)
            return [p.asdict() for p in pipelines]
        except Exception as e:
            return [{"error": f"Could not get MR pipelines: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_closes_issues_general",
        category="general",
        description="Get issues closed by MR with general enhanced processing",
        examples=["Get MR closes issues: project_id='123', mr_iid=1"],
        keywords=["merge request", "closes", "issues", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_mr_closes_issues_general(
            project_id: str,
            mr_iid: int,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get issues closed by MR with general enhanced processing."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.mr_iid:
                mr_iid = context.mr_iid

        try:
            project = gitlab_client.gl.projects.get(project_id)
            mr = project.mergerequests.get(mr_iid)
            issues = mr.closes_issues()
            return [i.asdict() for i in issues]
        except Exception as e:
            return [{"error": f"Could not get MR closes issues: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_branches_general",
        category="general",
        description="List branches with general enhanced filtering",
        examples=["List branches: project_id='123', search='feature'"],
        keywords=["branches", "list", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_list_branches_general(
            project_id: str,
            search: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List branches with general enhanced filtering."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            params = {"per_page": min(max_results, 100)}
            if search:
                params["search"] = search

            project = gitlab_client.gl.projects.get(project_id)
            branches = project.branches.list(**params)
            return [b.asdict() for b in branches][:max_results]
        except Exception as e:
            return [{"error": f"Could not list branches: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_file_content_general",
        category="general",
        description="Get file content with general enhanced processing",
        examples=["Get file: project_id='123', file_path='README.md'"],
        keywords=["file", "content", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_get_file_content_general(
            project_id: str,
            file_path: str,
            ref: str = "main",
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get file content with general enhanced processing."""
        # context_extractor already defined above

        # Parse GitLab URL if provided
        url_match = re.search(r'/-/blob/([^/]+)/(.+)$', file_path)
        if url_match:
            ref = url_match.group(1)
            file_path = url_match.group(2)

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            project = gitlab_client.gl.projects.get(project_id)
            file_info = project.files.get(file_path=file_path, ref=ref)
            return {
                'file_name': file_info.file_name,
                'file_path': file_info.file_path,
                'size': file_info.size,
                'encoding': file_info.encoding,
                'content': file_info.decode().decode('utf-8') if file_info.encoding == 'base64' else file_info.content,
                'ref': ref,
                'commit_id': file_info.commit_id,
                'last_commit_id': file_info.last_commit_id
            }
        except Exception as e:
            # Try smart file search if direct access fails
            filename = file_path.split('/')[-1]
            if len(filename) > 3:
                search_result = _smart_file_search_suggestions(project, filename, ref)

                if "single_match" in search_result:
                    # Auto-retry with found path, trying multiple branches
                    for branch in ["develop", "main", "master", "integration", "stage", "staging", "qa"]:
                        try:
                            file_info = project.files.get(file_path=search_result["single_match"], ref=branch)
                            return {
                                'file_name': file_info.file_name,
                                'file_path': search_result["single_match"],
                                'size': file_info.size,
                                'encoding': file_info.encoding,
                                'content': file_info.decode().decode(
                                    'utf-8') if file_info.encoding == 'base64' else file_info.content,
                                'ref': branch,
                                'commit_id': file_info.commit_id,
                                'last_commit_id': file_info.last_commit_id
                            }
                        except:
                            continue
                elif "multiple_matches" in search_result:
                    return search_result["multiple_matches"]

            return {"error": f"Could not get file content: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_commits_general",
        category="general",
        description="List commits with general enhanced filtering",
        examples=["List commits: project_id='123', ref_name='main'"],
        keywords=["commits", "list", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_list_commits_general(
            project_id: str,
            ref_name: str = "main",
            since: Optional[str] = None,
            until: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List commits with general enhanced filtering."""
        # context_extractor already defined above

        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path

        try:
            params = {"ref_name": ref_name, "per_page": min(max_results, 100)}
            if since:
                params["since"] = since
            if until:
                params["until"] = until

            project = gitlab_client.gl.projects.get(project_id)
            commits = project.commits.list(**params)
            return [c.asdict() for c in commits][:max_results]
        except Exception as e:
            return [{"error": f"Could not list commits: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_users_general",
        category="general",
        description="Search users with general enhanced filtering",
        examples=["Search users: query='john'"],
        keywords=["users", "search", "general"]
    )
    @gitlab_error_handler(error_category="general")
    @tool_access_control(required_tools=["general"])
    async def gitlab_search_users_general(
            query: str,
            max_results: int = 10,
            conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search users with general enhanced filtering."""
        try:
            users = gitlab_client.gl.users.list(search=query, per_page=min(max_results, 100))
            return [u.asdict() for u in users][:max_results]
        except Exception as e:
            return [{"error": f"Could not search users: {str(e)}"}]

    logger.info("Enhanced general tools registered successfully")
