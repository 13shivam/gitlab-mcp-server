"""Repository tools."""

import logging
from typing import Any, Optional, List, Dict

import gitlab
# Removed dependency injection import

from ..core.decorators import gitlab_error_handler, tool_access_control
from ..intelligence.context_extractor import ContextExtractor
from ..intelligence.url_deducer import URLDeducer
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
    except:
        return {"search_failed": True}


def register_repository_tools(mcp, gitlab_client, settings):
    """Register enhanced repository tools."""
    
    context_extractor = ContextExtractor()
    url_deducer = URLDeducer()

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_branches",
        category="repository",
        description="Enhanced branch listing with intelligent filtering and analysis",
        examples=["List branches: project_id='123'", "Search branches: search='feature'"],
        keywords=["branches", "repository", "git", "refs"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_list_branches(
        project_id: Optional[str] = None,
        search: Optional[str] = None,
        max_results: int = 20,
        conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enhanced branch listing with context awareness."""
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
            params = {"per_page": min(max_results, 100), "get_all": False}
            if search:
                params["search"] = search
            
            branches = project.branches.list(**params)
            branches = [b.asdict() for b in branches]
            
            # Enhance with computed fields
            enhanced_branches = []
            branch_analysis = {
                'total_branches': len(branches),
                'feature_branches': 0,
                'release_branches': 0,
                'protected_branches': 0
            }
            
            for branch in branches:
                from ..domain.models import GitLabBranch
                try:
                    branch_model = GitLabBranch(**branch)
                    branch['_computed'] = {
                        'is_feature_branch': branch_model.is_feature_branch,
                        'is_release_branch': branch_model.is_release_branch
                    }
                    
                    # Update analysis
                    if branch_model.is_feature_branch:
                        branch_analysis['feature_branches'] += 1
                    if branch_model.is_release_branch:
                        branch_analysis['release_branches'] += 1
                    if branch.get('protected'):
                        branch_analysis['protected_branches'] += 1
                        
                except Exception as e:
                    logger.warning(f"Could not create branch model: {e}")
                
                enhanced_branches.append(branch)
            
            return {
                'project_id': project_id,
                'search_query': search,
                'branch_analysis': branch_analysis,
                'branches': enhanced_branches[:max_results]
            }
            
        except Exception as e:
            return {"error": f"Could not list branches: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_commit",
        category="repository",
        description="Enhanced commit details with intelligent analysis",
        examples=["Get commit: project_id='123', commit_sha='abc123'"],
        keywords=["commit", "details", "changes", "diff"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_commit(
        commit_sha: str,
        project_id: Optional[str] = None,
        include_stats: bool = True,
        conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enhanced commit details with analysis."""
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
            commit = project.commits.get(commit_sha)
            commit_dict = commit.asdict()
            
            # Enhance with computed fields
            from ..domain.models import GitLabCommit
            try:
                commit_model = GitLabCommit(**commit_dict)
                commit_dict['_computed'] = {
                    'is_merge_commit': commit_model.is_merge_commit,
                    'referenced_issues': commit_model.referenced_issues
                }
            except Exception as e:
                logger.warning(f"Could not create commit model: {e}")
            
            # Add commit statistics if requested
            if include_stats:
                try:
                    commit_dict['stats'] = commit.stats
                except Exception as e:
                    logger.warning(f"Could not fetch commit stats: {e}")
            
            return {
                'project_id': project_id,
                'commit': commit_dict
            }
            
        except Exception as e:
            return {"error": f"Could not get commit: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_commits",
        category="repository",
        description="Enhanced commit listing with intelligent filtering and analysis",
        examples=["List commits: project_id='123', ref_name='main'"],
        keywords=["commits", "history", "log", "changes"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_list_commits(
        project_id: Optional[str] = None,
        ref_name: str = "main",
        since: Optional[str] = None,
        until: Optional[str] = None,
        author: Optional[str] = None,
        max_results: int = 20,
        conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enhanced commit listing with filtering and analysis."""
        # Extract context if project not specified
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)
            
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.branch_name and not ref_name:
                ref_name = context.branch_name
        
        if not project_id:
            return {
                "error": "Project not specified",
                "suggestion": "Please provide a project ID or include project context"
            }
        
        try:
            project = gitlab_client.gl.projects.get(project_id)
            params = {"ref_name": ref_name, "per_page": min(max_results, 100), "get_all": False}
            if since:
                params["since"] = since
            if until:
                params["until"] = until
            if author:
                params["author"] = author
            
            commits = project.commits.list(**params)
            commits = [c.asdict() for c in commits]
            
            # Analyze commits
            commit_analysis = {
                'total_commits': len(commits),
                'merge_commits': 0,
                'authors': set(),
                'issue_references': []
            }
            
            enhanced_commits = []
            for commit in commits:
                from ..domain.models import GitLabCommit
                try:
                    commit_model = GitLabCommit(**commit)
                    commit['_computed'] = {
                        'is_merge_commit': commit_model.is_merge_commit,
                        'referenced_issues': commit_model.referenced_issues
                    }
                    
                    # Update analysis
                    if commit_model.is_merge_commit:
                        commit_analysis['merge_commits'] += 1
                    commit_analysis['authors'].add(commit.get('author_name', ''))
                    commit_analysis['issue_references'].extend(commit_model.referenced_issues)
                    
                except Exception as e:
                    logger.warning(f"Could not create commit model: {e}")
                
                enhanced_commits.append(commit)
            
            # Convert set to list for JSON serialization
            commit_analysis['authors'] = list(commit_analysis['authors'])
            commit_analysis['unique_authors'] = len(commit_analysis['authors'])
            commit_analysis['issue_references'] = list(set(commit_analysis['issue_references']))
            
            return {
                'project_id': project_id,
                'ref_name': ref_name,
                'filters': {
                    'since': since,
                    'until': until,
                    'author': author
                },
                'commit_analysis': commit_analysis,
                'commits': enhanced_commits[:max_results]
            }
            
        except Exception as e:
            return {"error": f"Could not list commits: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_file_content",
        category="repository",
        description="Enhanced file content retrieval with intelligent context deduction",
        examples=["Get file: project_id='123', file_path='src/main.py'"],
        keywords=["file", "content", "source", "code"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_file_content(
        file_path: str,
        project_id: Optional[str] = None,
        ref: str = "main",
        conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enhanced file content retrieval with context awareness."""
        # Extract context if project not specified
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)
            
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.branch_name:
                ref = context.branch_name
        
        if not project_id:
            return {
                "error": "Project not specified",
                "suggestion": "Please provide a project ID or include project context"
            }
        
        # Parse GitLab URL if provided
        if file_path.startswith(('http://', 'https://')):
            import re
            match = re.search(r'/-/blob/([^/]+)/(.+)$', file_path)
            if match:
                ref = match.group(1)
                file_path = match.group(2)
        
        try:
            project = gitlab_client.gl.projects.get(project_id)
            file_obj = project.files.get(file_path=file_path, ref=ref)
            
            # Decode content
            import base64
            content = base64.b64decode(file_obj.content).decode('utf-8')
            
            # Analyze file
            file_analysis = {
                'file_size': len(content),
                'line_count': len(content.split('\n')),
                'file_extension': file_path.split('.')[-1] if '.' in file_path else None,
                'encoding': file_obj.encoding
            }
            
            return {
                'project_id': project_id,
                'file_path': file_path,
                'ref': ref,
                'file_analysis': file_analysis,
                'content': content,
                'metadata': {
                    'blob_id': file_obj.blob_id,
                    'commit_id': file_obj.commit_id,
                    'last_commit_id': file_obj.last_commit_id
                }
            }
            
        except Exception as e:
            # Smart search fallback for specific filenames
            filename = file_path.split('/')[-1]
            if len(filename) > 3:
                search_result = _smart_file_search_suggestions(project, filename, ref)
                
                if "single_match" in search_result:
                    # Auto-retry with found path
                    file_obj = project.files.get(file_path=search_result["single_match"], ref=ref)
                    file_path = search_result["single_match"]  # Update for response
                    
                    # Continue with normal processing
                    import base64
                    content = base64.b64decode(file_obj.content).decode('utf-8')
                    file_analysis = {
                        'file_size': len(content),
                        'line_count': len(content.split('\n')),
                        'file_extension': file_path.split('.')[-1] if '.' in file_path else None,
                        'encoding': file_obj.encoding
                    }
                    return {
                        'project_id': project_id,
                        'file_path': file_path,
                        'ref': ref,
                        'file_analysis': file_analysis,
                        'content': content,
                        'metadata': {
                            'blob_id': file_obj.blob_id,
                            'commit_id': file_obj.commit_id,
                            'last_commit_id': file_obj.last_commit_id
                        }
                    }
                elif "multiple_matches" in search_result:
                    return search_result["multiple_matches"]
                else:
                    return {"error": search_result.get("no_matches", "File not found")}
            
            return {"error": f"Could not get file content: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_repository_tree",
        category="repository",
        description="Enhanced repository tree listing with intelligent filtering",
        examples=["List tree: project_id='123', path='src/'"],
        keywords=["tree", "files", "directories", "structure"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_list_repository_tree(
        project_id: Optional[str] = None,
        path: str = "",
        ref: str = "main",
        recursive: bool = False,
        max_results: int = 100,
        conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enhanced repository tree listing with analysis."""
        # Extract context if project not specified
        if not project_id and conversation_context:
            entities = context_extractor.extract_entities(conversation_context)
            context = context_extractor.build_context_from_entities(entities)
            
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
            if context.branch_name:
                ref = context.branch_name
        
        if not project_id:
            return {
                "error": "Project not specified",
                "suggestion": "Please provide a project ID or include project context"
            }
        
        try:
            project = gitlab_client.gl.projects.get(project_id)
            tree = project.repository_tree(path=path, ref=ref, recursive=recursive, per_page=max_results)
            
            # Analyze tree structure
            tree_analysis = {
                'total_items': len(tree),
                'files': 0,
                'directories': 0,
                'file_types': {},
                'largest_files': []
            }
            
            for item in tree:
                if item['type'] == 'blob':  # file
                    tree_analysis['files'] += 1
                    
                    # Analyze file extension
                    if '.' in item['name']:
                        ext = item['name'].split('.')[-1].lower()
                        tree_analysis['file_types'][ext] = tree_analysis['file_types'].get(ext, 0) + 1
                    
                elif item['type'] == 'tree':  # directory
                    tree_analysis['directories'] += 1
            
            return {
                'project_id': project_id,
                'path': path,
                'ref': ref,
                'tree_analysis': tree_analysis,
                'tree': tree
            }
            
        except Exception as e:
            return {"error": f"Could not list repository tree: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_tags",
        category="repository",
        description="List repository tags with filtering options",
        examples=["List tags: project_id='123', search='v1'"],
        keywords=["tags", "repository", "versions"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_list_tags(
        project_id: str,
        search: Optional[str] = None,
        max_results: int = 20,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List repository tags with filtering options."""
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
            params = {"per_page": min(max_results, 100)}
            if search:
                params["search"] = search
            tags = project.tags.list(**params)
            return [t.asdict() for t in tags][:max_results]
        except Exception as e:
            return [{"error": f"Could not list tags: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_tag",
        category="repository",
        description="Get specific tag information ",
        examples=["Get tag: project_id='123', tag_name='v1.0'"],
        keywords=["tag", "repository", "version"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_tag(
        project_id: str,
        tag_name: str,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get specific tag information."""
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
            tag = project.tags.get(tag_name)
            return tag.asdict()
        except Exception as e:
            return {"error": f"Could not get tag: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_branch",
        category="repository",
        description="Get specific branch information ",
        examples=["Get branch: project_id='123', branch_name='main'"],
        keywords=["branch", "repository"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_branch(
        project_id: str,
        branch_name: str,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get specific branch information."""
        # context_extractor already defined above
        
        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
        
        try:
            # First verify project exists
            project = gitlab_client.gl.projects.get(project_id)
            
            # Get the specific branch
            branch = project.branches.get(branch_name)
            branch_dict = branch.asdict()
            
            # Enhance with computed fields
            from ..domain.models import GitLabBranch
            try:
                branch_model = GitLabBranch(**branch_dict)
                branch_dict['_computed'] = {
                    'is_feature_branch': branch_model.is_feature_branch,
                    'is_release_branch': branch_model.is_release_branch,
                    'is_protected': branch_dict.get('protected', False),
                    'has_commits': bool(branch_dict.get('commit')),
                    'last_commit_date': branch_dict.get('commit', {}).get('committed_date'),
                    'last_commit_author': branch_dict.get('commit', {}).get('author_name')
                }
            except Exception:
                # If enhancement fails, continue with basic data
                pass
            
            return {
                "branch": branch_dict,
                "project_id": project_id,
                "branch_name": branch_name
            }
            
        except gitlab.exceptions.GitlabGetError as e:
            if "404" in str(e):
                return {
                    "error": f"Branch '{branch_name}' not found in project '{project_id}'",
                    "suggestion": "Check if the branch name is correct and you have access to the project"
                }
            else:
                return {"error": f"Could not get branch: {str(e)}"}
        except Exception as e:
            return {"error": f"Could not get branch: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_compare_branches",
        category="repository",
        description="Compare branches ",
        examples=["Compare branches: project_id='123', from_ref='main', to_ref='develop'"],
        keywords=["compare", "branches", "diff"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_compare_branches(
        project_id: str,
        from_ref: str,
        to_ref: str,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Compare branches ."""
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
            comparison = project.repository_compare(from_ref, to_ref)
            return comparison
        except Exception as e:
            return {"error": f"Could not compare branches: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_commit_diff",
        category="repository",
        description="Get commit diff ",
        examples=["Get commit diff: project_id='123', commit_sha='abc123'"],
        keywords=["commit", "diff", "changes"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_commit_diff(
        project_id: str,
        commit_sha: str,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get commit diff ."""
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
            commit = project.commits.get(commit_sha)
            diff = commit.diff()
            return diff
        except Exception as e:
            return [{"error": f"Could not get commit diff: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_commit_comments",
        category="repository",
        description="Get commit comments ",
        examples=["Get commit comments: project_id='123', commit_sha='abc123'"],
        keywords=["commit", "comments", "notes"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_commit_comments(
        project_id: str,
        commit_sha: str,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get commit comments ."""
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
            commit = project.commits.get(commit_sha)
            comments = commit.comments.list()
            return [c.asdict() for c in comments]
        except Exception as e:
            return [{"error": f"Could not get commit comments: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_commit_statuses",
        category="repository",
        description="Get commit statuses ",
        examples=["Get commit statuses: project_id='123', commit_sha='abc123'"],
        keywords=["commit", "statuses", "ci"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_commit_statuses(
        project_id: str,
        commit_sha: str,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get commit statuses ."""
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
            commit = project.commits.get(commit_sha)
            statuses = commit.statuses.list()
            return [s.asdict() for s in statuses]
        except Exception as e:
            return [{"error": f"Could not get commit statuses: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_file_blame",
        category="repository",
        description="Get file blame information ",
        examples=["Get file blame: project_id='123', file_path='src/main.py'"],
        keywords=["file", "blame", "history"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_file_blame(
        project_id: str,
        file_path: str,
        ref: str = "main",
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get file blame information."""
        # context_extractor already defined above
        
        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
        
        # Parse GitLab URL if provided
        if file_path.startswith(('http://', 'https://')):
            import re
            # Extract file path and ref from GitLab URL
            # Pattern: .../blob/{ref}/{file_path}
            match = re.search(r'/-/blob/([^/]+)/(.+)$', file_path)
            if match:
                ref = match.group(1)  # Extract branch/ref from URL
                file_path = match.group(2)  # Extract actual file path
        
        try:
            project = gitlab_client.gl.projects.get(project_id)
            blame = project.files.blame(file_path=file_path, ref=ref)
            return blame
        except Exception as e:
            error_str = str(e)
            filename = file_path.split('/')[-1]
            
            # Only search if filename is specific enough (length > 3)
            if len(filename) > 3:
                search_result = _smart_file_search_suggestions(project, filename, ref)
                
                if "single_match" in search_result:
                    # Auto-retry with found path
                    blame = project.files.blame(file_path=search_result["single_match"], ref=ref)
                    return blame
                elif "multiple_matches" in search_result:
                    return [search_result["multiple_matches"]]
                else:
                    return [{"error": search_result.get("no_matches", "File not found")}]
            
            return [{"error": f"Could not get file blame: {error_str}"}]


    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_repository_contributors",
        category="repository",
        description="Get repository contributors ",
        examples=["Get contributors: project_id='123'"],
        keywords=["contributors", "repository", "users"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_repository_contributors(
        project_id: str,
        max_results: int = 50,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get repository contributors ."""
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
            contributors = project.repository_contributors(per_page=min(max_results, 100))
            return contributors[:max_results]
        except Exception as e:
            return [{"error": f"Could not get contributors: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_repository_archive",
        category="repository",
        description="Get repository archive ",
        examples=["Get archive: project_id='123', ref='main', format='tar.gz'"],
        keywords=["archive", "repository", "download"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_repository_archive(
        project_id: str,
        ref: str = "main",
        format: str = "tar.gz",
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get repository archive ."""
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
            archive = project.repository_archive(sha=ref, format=format)
            return {
                'project_id': project_id,
                'ref': ref,
                'format': format,
                'archive_size': len(archive) if archive else 0,
                'status': 'success'
            }
        except Exception as e:
            return {"error": f"Could not get repository archive: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_commit_refs",
        category="repository",
        description="List commit references ",
        examples=["List commit refs: project_id='123', commit_sha='abc123'"],
        keywords=["commit", "refs", "references"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_list_commit_refs(
        project_id: str,
        commit_sha: str,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List commit references ."""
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
            commit = project.commits.get(commit_sha)
            refs = commit.refs()
            return refs
        except Exception as e:
            return [{"error": f"Could not list commit refs: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_file_history",
        category="repository",
        description="Get file history ",
        examples=["Get file history: project_id='123', file_path='src/main.py'"],
        keywords=["file", "history", "commits"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_file_history(
        project_id: str,
        file_path: str,
        ref: str = "main",
        max_results: int = 20,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Get file history ."""
        # context_extractor already defined above
        
        # Parse GitLab URL if provided
        if file_path.startswith(('http://', 'https://')):
            import re
            match = re.search(r'/-/blob/([^/]+)/(.+)$', file_path)
            if match:
                ref = match.group(1)
                file_path = match.group(2)
        
        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
        
        try:
            project = gitlab_client.gl.projects.get(project_id)
            # Use query_parameters for path filtering
            commits = project.commits.list(query_parameters={'path': file_path, 'ref_name': ref}, per_page=min(max_results, 100), get_all=False)
            return [c.asdict() for c in commits][:max_results]
        except Exception as e:
            return [{"error": f"Could not get file history: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_search_repository_files",
        category="repository",
        description="Search repository files with filtering options",
        examples=["Search files: project_id='123', query='config'"],
        keywords=["search", "files", "repository"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_search_repository_files(
        project_id: str,
        query: str,
        ref: str = "main",
        max_results: int = 20,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search repository files with filtering options."""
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
            # Use GitLab search API for better file search
            search_results = project.search('blobs', query, ref=ref)
            
            results = []
            for item in search_results[:max_results]:
                # Convert search result to consistent format
                result = {
                    'id': item.get('id'),
                    'name': item.get('basename') or item.get('filename', ''),
                    'path': item.get('path', ''),
                    'type': 'blob',
                    'mode': '100644'
                }
                results.append(result)
            
            return results
        except Exception as e:
            return [{"error": f"Could not search repository files: {str(e)}"}]

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_repository_size",
        category="repository",
        description="Get repository size information ",
        examples=["Get repo size: project_id='123'"],
        keywords=["repository", "size", "statistics"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_get_repository_size(
        project_id: str,
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get repository size information ."""
        # context_extractor already defined above
        
        if conversation_context:
            entities = context_extractor.extract_entities(conversation_context.get("messages", []))
            context = context_extractor.build_context_from_entities(entities)
            if context.project_id:
                project_id = str(context.project_id)
            elif context.project_path:
                project_id = context.project_path
        
        try:
            project = gitlab_client.gl.projects.get(project_id, statistics=True)
            stats = project.statistics if hasattr(project, 'statistics') else {}
            return {
                'repository_size': stats.get('repository_size', 0),
                'storage_size': stats.get('storage_size', 0),
                'lfs_objects_size': stats.get('lfs_objects_size', 0),
                'job_artifacts_size': stats.get('job_artifacts_size', 0),
                'commit_count': stats.get('commit_count', 0)
            }
        except Exception as e:
            return {"error": f"Could not get repository size: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_submodules",
        category="repository",
        description="List repository submodules ",
        examples=["List submodules: project_id='123'"],
        keywords=["submodules", "repository"]
    )
    @gitlab_error_handler(error_category="repository")
    @tool_access_control(required_tools=["repository"])
    async def gitlab_list_submodules(
        project_id: str,
        ref: str = "main",
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List repository submodules ."""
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
            # Check for .gitmodules file first
            try:
                gitmodules_file = project.files.get(file_path='.gitmodules', ref=ref)
                # If .gitmodules exists, parse it for submodule information
                content = gitmodules_file.decode().decode('utf-8')
                submodules = []
                
                # Simple parsing of .gitmodules format
                lines = content.split('\n')
                current_submodule = {}
                for line in lines:
                    line = line.strip()
                    if line.startswith('[submodule'):
                        if current_submodule:
                            submodules.append(current_submodule)
                        # Extract submodule name
                        name = line.split('"')[1] if '"' in line else line.split()[1].strip('"]')
                        current_submodule = {'name': name, 'type': 'submodule'}
                    elif '=' in line and current_submodule:
                        key, value = line.split('=', 1)
                        current_submodule[key.strip()] = value.strip()
                
                if current_submodule:
                    submodules.append(current_submodule)
                
                return submodules
            except:
                # No .gitmodules file means no submodules
                return []
        except Exception as e:
            return [{"error": f"Could not list submodules: {str(e)}"}]

    logger.info("Enhanced repository tools registered successfully")
