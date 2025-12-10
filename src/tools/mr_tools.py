"""Merge request tools."""

import logging
from typing import Any, Optional, Dict

from ..core.decorators import gitlab_error_handler, tool_access_control
from ..intelligence.context_extractor import ContextExtractor
from ..intelligence.url_deducer import URLDeducer
from ..tools.registry import gitlab_tool

logger = logging.getLogger(__name__)


def register_mr_tools(mcp, gitlab_client, settings):
    """Register ALL enhanced merge request tools."""

    context_extractor = ContextExtractor()
    url_deducer = URLDeducer()

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_merge_requests",
        category="merge_requests",
        description="List merge requests with intelligent filtering",
        examples=["List MRs: project_id='123', state='opened'"],
        keywords=["merge", "requests", "list"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_list_merge_requests(
            project_id: Optional[str] = None,
            state: str = "opened",
            author_username: Optional[str] = None,
            assignee_username: Optional[str] = None,
            max_results: int = 20,
            created_after: Optional[str] = None,
            created_before: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List merge requests with filtering options."""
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
            query_params = {"per_page": min(max_results, 100), "state": state}
            if author_username:
                query_params["author_username"] = author_username
            if assignee_username:
                query_params["assignee_username"] = assignee_username
            if created_after:
                query_params["created_after"] = created_after
            if created_before:
                query_params["created_before"] = created_before

            mrs = await gitlab_client.get_merge_requests(project_id, **query_params)
            return {
                'project_id': project_id,
                'total_results': len(mrs),
                'merge_requests': mrs[:max_results]
            }
        except Exception as e:
            return {"error": f"Could not list merge requests: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_merge_request",
        category="merge_requests",
        description="Get detailed merge request information ",
        examples=["Get MR: project_id='123', mr_iid=456"],
        keywords=["merge request", "details", "get"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_merge_request(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get detailed merge request information."""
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
            mr = project.mergerequests.get(mr_iid)
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'merge_request': mr.asdict()
            }
        except Exception as e:
            return {"error": f"Could not get merge request: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_changes",
        category="merge_requests",
        description="Get file changes/diffs for merge request",
        examples=["Get changes: project_id='123', mr_iid=456"],
        keywords=["changes", "diff", "files"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_changes(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get file changes/diffs for merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            changes = mr.changes()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'changes': changes
            }
        except Exception as e:
            return {"error": f"Could not get MR changes: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_commits",
        category="merge_requests",
        description="Get commits in merge request",
        examples=["Get commits: project_id='123', mr_iid=456"],
        keywords=["commits", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_commits(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get commits in merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            commits = mr.commits()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'commits': [c if isinstance(c, dict) else c.asdict() for c in commits]
            }
        except Exception as e:
            return {"error": f"Could not get MR commits: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_discussions",
        category="merge_requests",
        description="Get discussions/comments on merge request",
        examples=["Get discussions: project_id='123', mr_iid=456"],
        keywords=["discussions", "comments", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_discussions(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get discussions/comments on merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            discussions = mr.discussions.list()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'discussions': [d.asdict() for d in discussions]
            }
        except Exception as e:
            return {"error": f"Could not get MR discussions: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_approvals",
        category="merge_requests",
        description="Get approval status for merge request",
        examples=["Get approvals: project_id='123', mr_iid=456"],
        keywords=["approvals", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_approvals(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get approval status for merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            approvals = mr.approvals.get()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'approvals': approvals.asdict()
            }
        except Exception as e:
            return {"error": f"Could not get MR approvals: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_pipelines",
        category="merge_requests",
        description="Get CI/CD pipelines for merge request",
        examples=["Get pipelines: project_id='123', mr_iid=456"],
        keywords=["pipelines", "CI/CD", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_pipelines(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get CI/CD pipelines for merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            pipelines = mr.pipelines.list()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'pipelines': [p.asdict() for p in pipelines]
            }
        except Exception as e:
            return {"error": f"Could not get MR pipelines: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_diff_versions",
        category="merge_requests",
        description="Get diff versions for merge request",
        examples=["Get diff versions: project_id='123', mr_iid=456"],
        keywords=["diff", "versions", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_diff_versions(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get diff versions for merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            versions = mr.diffs.list()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'diff_versions': [v.asdict() for v in versions]
            }
        except Exception as e:
            return {"error": f"Could not get MR diff versions: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_participants",
        category="merge_requests",
        description="Get participants in merge request",
        examples=["Get participants: project_id='123', mr_iid=456"],
        keywords=["participants", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_participants(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get participants in merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            participants = mr.participants()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'participants': participants if isinstance(participants, list) else [participants]
            }
        except Exception as e:
            return {"error": f"Could not get MR participants: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_time_stats",
        category="merge_requests",
        description="Get time tracking statistics for merge request",
        examples=["Get time stats: project_id='123', mr_iid=456"],
        keywords=["time", "stats", "tracking", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_time_stats(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get time tracking statistics for merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            stats = mr.time_stats()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'time_stats': stats
            }
        except Exception as e:
            return {"error": f"Could not get MR time stats: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_resource_label_events",
        category="merge_requests",
        description="Get label events for merge request",
        examples=["Get label events: project_id='123', mr_iid=456"],
        keywords=["label", "events", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_resource_label_events(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get label events for merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            events = mr.resourcelabelevents.list()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'label_events': [e.asdict() for e in events]
            }
        except Exception as e:
            return {"error": f"Could not get MR label events: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_resource_milestone_events",
        category="merge_requests",
        description="Get milestone events for merge request",
        examples=["Get milestone events: project_id='123', mr_iid=456"],
        keywords=["milestone", "events", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_resource_milestone_events(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get milestone events for merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            events = mr.resourcemilestoneevents.list()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'milestone_events': [e.asdict() for e in events]
            }
        except Exception as e:
            return {"error": f"Could not get MR milestone events: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_resource_state_events",
        category="merge_requests",
        description="Get state change events for merge request",
        examples=["Get state events: project_id='123', mr_iid=456"],
        keywords=["state", "events", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_resource_state_events(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get state change events for merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            events = mr.resourcestateevents.list()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'state_events': [e.asdict() for e in events]
            }
        except Exception as e:
            return {"error": f"Could not get MR state events: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_mr_by_milestone",
        category="merge_requests",
        description="List merge requests by milestone",
        examples=["List by milestone: project_id='123', milestone='v1.0'"],
        keywords=["milestone", "merge", "requests", "list"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_list_mr_by_milestone(
            milestone: str,
            project_id: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List merge requests by milestone."""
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
            params = {"milestone": milestone, "per_page": min(max_results, 100)}
            mrs = await gitlab_client.get_merge_requests(project_id, **params)
            return {
                'project_id': project_id,
                'milestone': milestone,
                'total_results': len(mrs),
                'merge_requests': mrs[:max_results]
            }
        except Exception as e:
            return {"error": f"Could not list MRs by milestone: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_mr_by_labels",
        category="merge_requests",
        description="List merge requests by labels",
        examples=["List by labels: project_id='123', labels='bug,urgent'"],
        keywords=["labels", "merge", "requests", "list"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_list_mr_by_labels(
            labels: str,
            project_id: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List merge requests by labels."""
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
            params = {"labels": labels, "per_page": min(max_results, 100)}
            mrs = await gitlab_client.get_merge_requests(project_id, **params)
            return {
                'project_id': project_id,
                'labels': labels,
                'total_results': len(mrs),
                'merge_requests': mrs[:max_results]
            }
        except Exception as e:
            return {"error": f"Could not list MRs by labels: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_mr_by_target_branch",
        category="merge_requests",
        description="List merge requests by target branch",
        examples=["List by target: project_id='123', target_branch='main'"],
        keywords=["target", "branch", "merge", "requests"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_list_mr_by_target_branch(
            target_branch: str,
            project_id: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List merge requests by target branch."""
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
            params = {"target_branch": target_branch, "per_page": min(max_results, 100)}
            mrs = await gitlab_client.get_merge_requests(project_id, **params)
            return {
                'project_id': project_id,
                'target_branch': target_branch,
                'total_results': len(mrs),
                'merge_requests': mrs[:max_results]
            }
        except Exception as e:
            return {"error": f"Could not list MRs by target branch: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_mr_by_source_branch",
        category="merge_requests",
        description="List merge requests by source branch",
        examples=["List by source: project_id='123', source_branch='feature/login'"],
        keywords=["source", "branch", "merge", "requests"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_list_mr_by_source_branch(
            source_branch: str,
            project_id: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List merge requests by source branch."""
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
            params = {"source_branch": source_branch, "per_page": min(max_results, 100)}
            mrs = await gitlab_client.get_merge_requests(project_id, **params)
            return {
                'project_id': project_id,
                'source_branch': source_branch,
                'total_results': len(mrs),
                'merge_requests': mrs[:max_results]
            }
        except Exception as e:
            return {"error": f"Could not list MRs by source branch: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_closes_issues",
        category="merge_requests",
        description="Get issues that will be closed by merge request",
        examples=["Get closes issues: project_id='123', mr_iid=456"],
        keywords=["closes", "issues", "merge", "request"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_closes_issues(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get issues that will be closed by merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            issues = mr.closes_issues()
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'closes_issues': [i.asdict() for i in issues]
            }
        except Exception as e:
            return {"error": f"Could not get MR closes issues: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_draft_mrs",
        category="merge_requests",
        description="List draft/WIP merge requests",
        examples=["List drafts: project_id='123'"],
        keywords=["draft", "WIP", "merge", "requests"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_list_draft_mrs(
            project_id: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List draft/WIP merge requests."""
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
            params = {"wip": "yes", "per_page": min(max_results, 100)}
            mrs = await gitlab_client.get_merge_requests(project_id, **params)
            return {
                'project_id': project_id,
                'total_results': len(mrs),
                'draft_merge_requests': mrs[:max_results]
            }
        except Exception as e:
            return {"error": f"Could not list draft MRs: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_mr_merge_status",
        category="merge_requests",
        description="Get merge status and conflicts for merge request",
        examples=["Get merge status: project_id='123', mr_iid=456"],
        keywords=["merge", "status", "conflicts"]
    )
    @gitlab_error_handler(error_category="merge_requests")
    @tool_access_control(required_tools=["merge_requests"])
    async def gitlab_get_mr_merge_status(
            mr_iid: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get merge status and conflicts for merge request."""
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
            mr = project.mergerequests.get(mr_iid)
            return {
                'project_id': project_id,
                'mr_iid': mr_iid,
                'merge_status': mr.merge_status,
                'has_conflicts': mr.has_conflicts,
                'blocking_discussions_resolved': mr.blocking_discussions_resolved,
                'mergeable': mr.merge_status == "can_be_merged"
            }
        except Exception as e:
            return {"error": f"Could not get MR merge status: {str(e)}"}

    logger.info("Enhanced MR tools registered: ALL 20/20 tools completed ✅")
