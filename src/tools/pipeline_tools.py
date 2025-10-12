"""Pipeline tools for CI/CD operations."""

import logging
from typing import Any, Optional, Dict

from ..core.decorators import gitlab_error_handler, tool_access_control
from ..intelligence.context_extractor import ContextExtractor
from ..intelligence.url_deducer import URLDeducer
from ..tools.registry import gitlab_tool

logger = logging.getLogger(__name__)


def register_pipeline_tools(mcp, gitlab_client, settings):
    """Register pipeline and CI/CD tools."""

    context_extractor = ContextExtractor()
    url_deducer = URLDeducer()

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_analyze_pipeline_health",
        category="pipelines",
        description="Analyze pipeline health and CI/CD performance ",
        examples=[
            "Analyze recent pipelines: project_id='123'",
            "Check pipeline trends: project_id='namespace/project', days=30",
            "Pipeline health report: project_id='456', include_jobs=true"
        ],
        keywords=["pipeline", "CI/CD", "health", "analysis", "performance"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_analyze_pipeline_health(
            project_id: Optional[str] = None,
            days: int = 7,
            max_pipelines: int = 50,
            include_jobs: bool = False,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Analyze pipeline health and CI/CD performance.
        
        Args:
            project_id: Project ID or path (auto-deduced if not provided)
            days: Number of days to analyze (default: 7)
            max_pipelines: Maximum pipelines to analyze
            include_jobs: Include detailed job analysis
            conversation_context: Additional context from conversation
            
        Returns:
             pipeline health analysis with recommendations
        """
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
                "suggestion": "Please provide a project ID, project path, or include project context",
                "help": "Example: 'Analyze pipelines for namespace/project-name'"
            }

        try:
            project = gitlab_client.gl.projects.get(project_id)

            # Get recent pipelines
            from datetime import datetime, timedelta
            since_date = datetime.now() - timedelta(days=days)

            pipelines = project.pipelines.list(
                per_page=max_pipelines,
                updated_after=since_date.isoformat()
            )

            if not pipelines:
                return {
                    "project_id": project_id,
                    "analysis_period": f"Last {days} days",
                    "message": "No pipelines found in the specified period"
                }

            # Analyze pipeline health
            health_analysis = {
                'total_pipelines': len(pipelines),
                'success_rate': 0,
                'failure_rate': 0,
                'average_duration': 0,
                'status_breakdown': {},
                'trends': {},
                'problematic_stages': []
            }

            # Status analysis
            status_counts = {}
            total_duration = 0
            duration_count = 0

            for pipeline in pipelines:
                status = pipeline.status
                status_counts[status] = status_counts.get(status, 0) + 1

                # Calculate duration if available
                if hasattr(pipeline, 'duration') and pipeline.duration:
                    total_duration += pipeline.duration
                    duration_count += 1

            # Calculate metrics
            health_analysis['status_breakdown'] = status_counts
            health_analysis['success_rate'] = round(
                (status_counts.get('success', 0) / len(pipelines)) * 100, 2
            )
            health_analysis['failure_rate'] = round(
                (status_counts.get('failed', 0) / len(pipelines)) * 100, 2
            )

            if duration_count > 0:
                health_analysis['average_duration'] = round(total_duration / duration_count, 2)

            # Job analysis if requested
            job_analysis = {}
            if include_jobs:
                job_failures = {}
                stage_failures = {}

                # Analyze failed pipelines in detail
                failed_pipelines = [p for p in pipelines if p.status == 'failed']

                for pipeline in failed_pipelines[:10]:  # Limit to recent failures
                    try:
                        jobs = pipeline.jobs.list()
                        for job in jobs:
                            if job.status == 'failed':
                                job_name = job.name
                                stage_name = job.stage

                                job_failures[job_name] = job_failures.get(job_name, 0) + 1
                                stage_failures[stage_name] = stage_failures.get(stage_name, 0) + 1
                    except Exception as e:
                        logger.warning(f"Could not analyze jobs for pipeline {pipeline.id}: {e}")

                job_analysis = {
                    'most_failing_jobs': sorted(job_failures.items(), key=lambda x: x[1], reverse=True)[:5],
                    'most_failing_stages': sorted(stage_failures.items(), key=lambda x: x[1], reverse=True)[:5]
                }

                health_analysis['problematic_stages'] = [
                    {'stage': stage, 'failure_count': count}
                    for stage, count in job_analysis['most_failing_stages']
                ]

            # Generate recommendations
            recommendations = []

            if health_analysis['success_rate'] < 80:
                recommendations.append("🔴 Low success rate - investigate failing pipelines")
            elif health_analysis['success_rate'] < 90:
                recommendations.append("🟡 Success rate could be improved")
            else:
                recommendations.append("✅ Good pipeline success rate")

            if health_analysis['average_duration'] > 1800:  # 30 minutes
                recommendations.append("⏱️ Consider optimizing pipeline duration")

            if job_analysis.get('most_failing_jobs'):
                top_failing_job = job_analysis['most_failing_jobs'][0]
                recommendations.append(f"🔧 Focus on fixing '{top_failing_job[0]}' job ({top_failing_job[1]} failures)")

            return {
                'project_id': project_id,
                'analysis_period': f"Last {days} days",
                'health_analysis': health_analysis,
                'job_analysis': job_analysis if include_jobs else None,
                'recommendations': recommendations,
                'recent_pipelines': [
                    {
                        'id': p.id,
                        'status': p.status,
                        'ref': p.ref,
                        'created_at': p.created_at,
                        'web_url': p.web_url
                    } for p in pipelines[:5]
                ]
            }

        except Exception as e:
            return {"error": f"Could not analyze pipeline health: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_troubleshoot_failed_pipeline",
        category="pipelines",
        description="Intelligent troubleshooting for failed pipelines with actionable insights",
        examples=[
            "Troubleshoot pipeline: pipeline_id='123456'",
            "Debug latest failure: project_id='namespace/project'",
            "Analyze job failures: pipeline_url='https://gitlab.com/project/-/pipelines/123'"
        ],
        keywords=["troubleshoot", "debug", "failed", "pipeline", "jobs", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_troubleshoot_failed_pipeline(
            pipeline_ref: Optional[str] = None,
            project_id: Optional[str] = None,
            pipeline_id: Optional[int] = None,
            include_logs: bool = False,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Intelligent troubleshooting for failed pipelines.
        
        Args:
            pipeline_ref: Pipeline reference (URL or ID)
            project_id: Project ID or path
            pipeline_id: Pipeline ID
            include_logs: Include job logs in analysis
            conversation_context: Additional context from conversation
            
        Returns:
            Detailed troubleshooting analysis with actionable recommendations
        """
        # Deduce context from pipeline_ref
        if pipeline_ref:
            deduced_info = url_deducer.deduce_from_text(pipeline_ref)
            if deduced_info:
                info = deduced_info[0]
                if info.project_path and not project_id:
                    project_id = info.project_path
                # Extract pipeline ID from URL if possible
                import re
                pipeline_match = re.search(r'/pipelines/(\d+)', pipeline_ref)
                if pipeline_match and not pipeline_id:
                    pipeline_id = int(pipeline_match.group(1))

        # Extract from conversation context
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
                "help": "Provide project context or pipeline URL"
            }

        try:
            project = gitlab_client.gl.projects.get(project_id)

            # Get pipeline
            if not pipeline_id:
                # Get latest failed pipeline
                pipelines = project.pipelines.list(status='failed', per_page=1)
                if not pipelines:
                    return {
                        "project_id": project_id,
                        "message": "No failed pipelines found"
                    }
                pipeline = pipelines[0]
            else:
                pipeline = project.pipelines.get(pipeline_id)

            if pipeline.status != 'failed':
                return {
                    "pipeline_id": pipeline.id,
                    "status": pipeline.status,
                    "message": f"Pipeline is not failed (status: {pipeline.status})"
                }

            # Analyze failed jobs
            jobs = pipeline.jobs.list()
            failed_jobs = [job for job in jobs if job.status == 'failed']

            troubleshooting_analysis = {
                'pipeline_info': {
                    'id': pipeline.id,
                    'ref': pipeline.ref,
                    'status': pipeline.status,
                    'created_at': pipeline.created_at,
                    'web_url': pipeline.web_url
                },
                'failed_jobs_count': len(failed_jobs),
                'total_jobs_count': len(jobs),
                'failure_analysis': []
            }

            # Analyze each failed job
            for job in failed_jobs:
                job_analysis = {
                    'job_name': job.name,
                    'stage': job.stage,
                    'status': job.status,
                    'failure_reason': job.failure_reason if hasattr(job, 'failure_reason') else None,
                    'web_url': job.web_url,
                    'recommendations': []
                }

                # Common failure pattern analysis
                job_name_lower = job.name.lower()

                if 'test' in job_name_lower:
                    job_analysis['recommendations'].append(
                        "🧪 Check test failures - review test logs for specific failing tests")
                elif 'build' in job_name_lower:
                    job_analysis['recommendations'].append(
                        "🔨 Build failure - check compilation errors and dependencies")
                elif 'deploy' in job_name_lower:
                    job_analysis['recommendations'].append(
                        "🚀 Deployment issue - verify target environment and credentials")
                elif 'lint' in job_name_lower or 'quality' in job_name_lower:
                    job_analysis['recommendations'].append("📝 Code quality issue - fix linting or formatting errors")
                else:
                    job_analysis['recommendations'].append("🔍 Review job logs for specific error messages")

                # Include logs if requested (truncated)
                if include_logs:
                    try:
                        log_content = job.trace().decode('utf-8')
                        # Get last 50 lines of logs
                        log_lines = log_content.split('\n')
                        job_analysis['log_excerpt'] = '\n'.join(log_lines[-50:])
                    except Exception as e:
                        job_analysis['log_error'] = f"Could not fetch logs: {str(e)}"

                troubleshooting_analysis['failure_analysis'].append(job_analysis)

            # Generate overall recommendations
            overall_recommendations = []

            if len(failed_jobs) == 1:
                overall_recommendations.append("🎯 Single job failure - focus on the specific failing job")
            elif len(failed_jobs) > len(jobs) / 2:
                overall_recommendations.append(
                    "⚠️ Multiple job failures - may indicate infrastructure or dependency issues")

            # Check for common patterns
            failing_stages = list(set(job.stage for job in failed_jobs))
            if len(failing_stages) == 1:
                overall_recommendations.append(
                    f"📍 All failures in '{failing_stages[0]}' stage - investigate stage-specific issues")

            # Check pipeline age
            from datetime import datetime
            try:
                created_at = datetime.fromisoformat(pipeline.created_at.replace('Z', '+00:00'))
                age_hours = (datetime.now() - created_at.replace(tzinfo=None)).total_seconds() / 3600
                if age_hours > 24:
                    overall_recommendations.append("⏰ Old pipeline failure - consider re-running with latest changes")
            except:
                pass

            return {
                'troubleshooting_analysis': troubleshooting_analysis,
                'overall_recommendations': overall_recommendations,
                'next_steps': [
                    "1. Review failed job logs for specific error messages",
                    "2. Check if similar failures occurred in recent pipelines",
                    "3. Verify dependencies and environment configuration",
                    "4. Consider re-running the pipeline if issues are resolved"
                ]
            }

        except Exception as e:
            return {"error": f"Could not troubleshoot pipeline: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_ci_performance_insights",
        category="pipelines",
        description="Generate CI/CD performance insights and optimization recommendations",
        examples=[
            "Performance insights: project_id='123'",
            "Optimize CI/CD: project_id='namespace/project', analyze_jobs=true",
            "Pipeline bottlenecks: project_id='456', days=30"
        ],
        keywords=["performance", "optimization", "CI/CD", "insights", "bottlenecks"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_ci_performance_insights(
            project_id: Optional[str] = None,
            days: int = 14,
            analyze_jobs: bool = True,
            max_pipelines: int = 100,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate CI/CD performance insights and optimization recommendations.
        
        Args:
            project_id: Project ID or path (auto-deduced if not provided)
            days: Number of days to analyze
            analyze_jobs: Include detailed job performance analysis
            max_pipelines: Maximum pipelines to analyze
            conversation_context: Additional context from conversation
            
        Returns:
            Performance insights with optimization recommendations
        """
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
                "suggestion": "Please provide a project ID or project path"
            }

        try:
            project = gitlab_client.gl.projects.get(project_id)

            # Get recent successful pipelines for performance analysis
            from datetime import datetime, timedelta
            since_date = datetime.now() - timedelta(days=days)

            pipelines = project.pipelines.list(
                per_page=max_pipelines,
                status='success',
                updated_after=since_date.isoformat()
            )

            if not pipelines:
                return {
                    "project_id": project_id,
                    "message": "No successful pipelines found for performance analysis"
                }

            # Performance analysis
            performance_metrics = {
                'total_pipelines_analyzed': len(pipelines),
                'average_duration': 0,
                'median_duration': 0,
                'duration_trend': 'stable',
                'slowest_pipelines': [],
                'fastest_pipelines': []
            }

            # Calculate duration metrics
            durations = []
            for pipeline in pipelines:
                if hasattr(pipeline, 'duration') and pipeline.duration:
                    durations.append(pipeline.duration)

            if durations:
                performance_metrics['average_duration'] = round(sum(durations) / len(durations), 2)
                durations.sort()
                mid = len(durations) // 2
                performance_metrics['median_duration'] = durations[mid] if len(durations) % 2 == 1 else (durations[
                                                                                                             mid - 1] +
                                                                                                         durations[
                                                                                                             mid]) / 2

                # Find slowest and fastest
                pipeline_durations = [(p, getattr(p, 'duration', 0)) for p in pipelines if
                                      hasattr(p, 'duration') and p.duration]
                pipeline_durations.sort(key=lambda x: x[1], reverse=True)

                performance_metrics['slowest_pipelines'] = [
                    {
                        'id': p.id,
                        'duration': duration,
                        'ref': p.ref,
                        'web_url': p.web_url
                    } for p, duration in pipeline_durations[:3]
                ]

                performance_metrics['fastest_pipelines'] = [
                    {
                        'id': p.id,
                        'duration': duration,
                        'ref': p.ref,
                        'web_url': p.web_url
                    } for p, duration in pipeline_durations[-3:]
                ]

            # Job-level analysis
            job_insights = {}
            if analyze_jobs and pipelines:
                job_durations = {}
                job_counts = {}

                # Analyze jobs from recent pipelines
                for pipeline in pipelines[:20]:  # Limit to avoid API overload
                    try:
                        jobs = pipeline.jobs.list()
                        for job in jobs:
                            job_name = job.name
                            if hasattr(job, 'duration') and job.duration:
                                if job_name not in job_durations:
                                    job_durations[job_name] = []
                                job_durations[job_name].append(job.duration)
                                job_counts[job_name] = job_counts.get(job_name, 0) + 1
                    except Exception as e:
                        logger.warning(f"Could not analyze jobs for pipeline {pipeline.id}: {e}")

                # Calculate job averages
                job_averages = {}
                for job_name, durations in job_durations.items():
                    job_averages[job_name] = {
                        'average_duration': round(sum(durations) / len(durations), 2),
                        'max_duration': max(durations),
                        'min_duration': min(durations),
                        'run_count': job_counts[job_name]
                    }

                # Find bottleneck jobs
                bottleneck_jobs = sorted(
                    job_averages.items(),
                    key=lambda x: x[1]['average_duration'],
                    reverse=True
                )[:5]

                job_insights = {
                    'total_unique_jobs': len(job_averages),
                    'bottleneck_jobs': [
                        {
                            'job_name': name,
                            'average_duration': metrics['average_duration'],
                            'max_duration': metrics['max_duration'],
                            'run_count': metrics['run_count']
                        } for name, metrics in bottleneck_jobs
                    ]
                }

            # Generate optimization recommendations
            optimization_recommendations = []

            if performance_metrics['average_duration'] > 1800:  # 30 minutes
                optimization_recommendations.append({
                    'priority': 'high',
                    'category': 'Duration',
                    'recommendation': 'Pipeline duration is high - consider parallelizing jobs or optimizing slow stages',
                    'impact': 'Reduce overall pipeline time'
                })

            if job_insights.get('bottleneck_jobs'):
                slowest_job = job_insights['bottleneck_jobs'][0]
                optimization_recommendations.append({
                    'priority': 'medium',
                    'category': 'Job Optimization',
                    'recommendation': f"Optimize '{slowest_job['job_name']}' job - it takes {slowest_job['average_duration']}s on average",
                    'impact': 'Reduce pipeline bottleneck'
                })

            if len(pipelines) < 10:
                optimization_recommendations.append({
                    'priority': 'low',
                    'category': 'Data',
                    'recommendation': 'Limited pipeline data - run more pipelines for better insights',
                    'impact': 'Improve analysis accuracy'
                })

            return {
                'project_id': project_id,
                'analysis_period': f"Last {days} days",
                'performance_metrics': performance_metrics,
                'job_insights': job_insights if analyze_jobs else None,
                'optimization_recommendations': optimization_recommendations
            }

        except Exception as e:
            return {"error": f"Could not generate performance insights: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_pipelines",
        category="pipelines",
        description="List project pipelines with filtering options",
        examples=["List pipelines: project_id='123', status='failed'"],
        keywords=["pipelines", "CI/CD", "list"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_list_pipelines(
            project_id: Optional[str] = None,
            status: Optional[str] = None,
            ref: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List project pipelines with filtering options."""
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
            params = {"per_page": min(max_results, 100)}
            if status:
                params["status"] = status
            if ref:
                params["ref"] = ref

            pipelines = project.pipelines.list(**params)
            return {
                'project_id': project_id,
                'total_results': len(pipelines),
                'pipelines': [p.asdict() for p in pipelines]
            }
        except Exception as e:
            return {"error": f"Could not list pipelines: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_pipeline",
        category="pipelines",
        description="Get detailed pipeline information",
        examples=["Get pipeline: project_id='123', pipeline_id=456"],
        keywords=["pipeline", "details", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_pipeline(
            pipeline_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get detailed pipeline information."""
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
            pipeline = project.pipelines.get(pipeline_id)
            return {
                'project_id': project_id,
                'pipeline': pipeline.asdict()
            }
        except Exception as e:
            return {"error": f"Could not get pipeline: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_pipeline_jobs",
        category="pipelines",
        description="Get jobs for a pipeline",
        examples=["Get jobs: project_id='123', pipeline_id=456"],
        keywords=["jobs", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_pipeline_jobs(
            pipeline_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get jobs for a pipeline."""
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
            pipeline = project.pipelines.get(pipeline_id)
            jobs = pipeline.jobs.list()
            return {
                'project_id': project_id,
                'pipeline_id': pipeline_id,
                'jobs': [j.asdict() for j in jobs]
            }
        except Exception as e:
            return {"error": f"Could not get pipeline jobs: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_job_log",
        category="pipelines",
        description="Get job log output",
        examples=["Get job log: project_id='123', job_id=789"],
        keywords=["job", "log", "output", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_job_log(
            job_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get job log output."""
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
            job = project.jobs.get(job_id)
            log = job.trace().decode('utf-8')
            return {
                'project_id': project_id,
                'job_id': job_id,
                'log': log
            }
        except Exception as e:
            return {"error": f"Could not get job log: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_pipeline_variables",
        category="pipelines",
        description="Get pipeline variables",
        examples=["Get variables: project_id='123', pipeline_id=456"],
        keywords=["variables", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_pipeline_variables(
            pipeline_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get pipeline variables."""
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
            pipeline = project.pipelines.get(pipeline_id)
            variables = pipeline.variables.list()
            return {
                'project_id': project_id,
                'pipeline_id': pipeline_id,
                'variables': [v.asdict() for v in variables]
            }
        except Exception as e:
            return {"error": f"Could not get pipeline variables: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_pipeline_test_report",
        category="pipelines",
        description="Get pipeline test report",
        examples=["Get test report: project_id='123', pipeline_id=456"],
        keywords=["test", "report", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_pipeline_test_report(
            pipeline_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get pipeline test report."""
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
            pipeline = project.pipelines.get(pipeline_id)
            test_report = pipeline.test_report.get()
            return {
                'project_id': project_id,
                'pipeline_id': pipeline_id,
                'test_report': test_report.asdict()
            }
        except Exception as e:
            return {"error": f"Could not get pipeline test report: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_jobs",
        category="pipelines",
        description="List project jobs",
        examples=["List jobs: project_id='123', scope='failed'"],
        keywords=["jobs", "list", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_list_jobs(
            project_id: Optional[str] = None,
            scope: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List project jobs."""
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
            params = {"per_page": min(max_results, 100)}
            if scope:
                params["scope"] = scope

            jobs = project.jobs.list(**params)
            return {
                'project_id': project_id,
                'scope': scope,
                'total_results': len(jobs),
                'jobs': [j.asdict() for j in jobs]
            }
        except Exception as e:
            return {"error": f"Could not list jobs: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_job",
        category="pipelines",
        description="Get detailed job information",
        examples=["Get job: project_id='123', job_id=789"],
        keywords=["job", "details", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_job(
            job_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get detailed job information."""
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
            job = project.jobs.get(job_id)
            return {
                'project_id': project_id,
                'job': job.asdict()
            }
        except Exception as e:
            return {"error": f"Could not get job: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_job_artifacts",
        category="pipelines",
        description="Get job artifacts",
        examples=["Get artifacts: project_id='123', job_id=789"],
        keywords=["artifacts", "job", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_job_artifacts(
            job_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get job artifacts."""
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
            job = project.jobs.get(job_id)
            artifacts = job.artifacts()
            return {
                'project_id': project_id,
                'job_id': job_id,
                'artifacts': artifacts
            }
        except Exception as e:
            return {"error": f"Could not get job artifacts: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_pipeline_schedules",
        category="pipelines",
        description="List pipeline schedules",
        examples=["List schedules: project_id='123'"],
        keywords=["schedules", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_list_pipeline_schedules(
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List pipeline schedules."""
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
            schedules = project.pipelineschedules.list()
            return {
                'project_id': project_id,
                'schedules': [s.asdict() for s in schedules]
            }
        except Exception as e:
            return {"error": f"Could not list pipeline schedules: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_pipeline_schedule",
        category="pipelines",
        description="Get pipeline schedule details",
        examples=["Get schedule: project_id='123', schedule_id=456"],
        keywords=["schedule", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_pipeline_schedule(
            schedule_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get pipeline schedule details."""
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
            schedule = project.pipelineschedules.get(schedule_id)
            return {
                'project_id': project_id,
                'schedule': schedule.asdict()
            }
        except Exception as e:
            return {"error": f"Could not get pipeline schedule: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_pipeline_triggers",
        category="pipelines",
        description="List pipeline triggers",
        examples=["List triggers: project_id='123'"],
        keywords=["triggers", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_list_pipeline_triggers(
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List pipeline triggers."""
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
            triggers = project.triggers.list()
            return {
                'project_id': project_id,
                'triggers': [t.asdict() for t in triggers]
            }
        except Exception as e:
            return {"error": f"Could not list pipeline triggers: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_pipeline_trigger",
        category="pipelines",
        description="Get pipeline trigger details",
        examples=["Get trigger: project_id='123', trigger_id=456"],
        keywords=["trigger", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_pipeline_trigger(
            trigger_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get pipeline trigger details."""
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
            trigger = project.triggers.get(trigger_id)
            return {
                'project_id': project_id,
                'trigger': trigger.asdict()
            }
        except Exception as e:
            return {"error": f"Could not get pipeline trigger: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_runners",
        category="pipelines",
        description="List project runners",
        examples=["List runners: project_id='123'"],
        keywords=["runners", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_list_runners(
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List project runners."""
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
            runners = project.runners.list()
            return {
                'project_id': project_id,
                'runners': [r.asdict() for r in runners]
            }
        except Exception as e:
            return {"error": f"Could not list runners: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_runner",
        category="pipelines",
        description="Get runner details",
        examples=["Get runner: runner_id=123"],
        keywords=["runner", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_runner(
            runner_id: int,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get runner details."""
        try:
            runner = gitlab_client.gl.runners.get(runner_id)
            return {
                'runner': runner.asdict()
            }
        except Exception as e:
            return {"error": f"Could not get runner: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_failed_jobs",
        category="pipelines",
        description="List failed jobs in project",
        examples=["List failed jobs: project_id='123'"],
        keywords=["failed", "jobs", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_list_failed_jobs(
            project_id: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List failed jobs in project."""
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
            jobs = project.jobs.list(scope="failed", per_page=min(max_results, 100))
            return {
                'project_id': project_id,
                'failed_jobs': [j.asdict() for j in jobs]
            }
        except Exception as e:
            return {"error": f"Could not list failed jobs: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_successful_jobs",
        category="pipelines",
        description="List successful jobs in project",
        examples=["List successful jobs: project_id='123'"],
        keywords=["successful", "jobs", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_list_successful_jobs(
            project_id: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List successful jobs in project."""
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
            jobs = project.jobs.list(scope="success", per_page=min(max_results, 100))
            return {
                'project_id': project_id,
                'successful_jobs': [j.asdict() for j in jobs]
            }
        except Exception as e:
            return {"error": f"Could not list successful jobs: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_running_jobs",
        category="pipelines",
        description="List running jobs in project",
        examples=["List running jobs: project_id='123'"],
        keywords=["running", "jobs", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_list_running_jobs(
            project_id: Optional[str] = None,
            max_results: int = 20,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List running jobs in project."""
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
            jobs = project.jobs.list(scope="running", per_page=min(max_results, 100))
            return {
                'project_id': project_id,
                'running_jobs': [j.asdict() for j in jobs]
            }
        except Exception as e:
            return {"error": f"Could not list running jobs: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_pipeline_coverage",
        category="pipelines",
        description="Get pipeline coverage information",
        examples=["Get coverage: project_id='123', pipeline_id=456"],
        keywords=["coverage", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_pipeline_coverage(
            pipeline_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get pipeline coverage information."""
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
            pipeline = project.pipelines.get(pipeline_id)
            return {
                'project_id': project_id,
                'pipeline_id': pipeline_id,
                'coverage': pipeline.coverage
            }
        except Exception as e:
            return {"error": f"Could not get pipeline coverage: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_list_pipeline_bridges",
        category="pipelines",
        description="List pipeline bridges",
        examples=["List bridges: project_id='123', pipeline_id=456"],
        keywords=["bridges", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_list_pipeline_bridges(
            pipeline_id: int,
            project_id: Optional[str] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """List pipeline bridges."""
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
            pipeline = project.pipelines.get(pipeline_id)
            bridges = pipeline.bridges.list()
            return {
                'project_id': project_id,
                'pipeline_id': pipeline_id,
                'bridges': [b.asdict() for b in bridges]
            }
        except Exception as e:
            return {"error": f"Could not list pipeline bridges: {str(e)}"}

    @mcp.tool()
    @gitlab_tool(
        name="gitlab_get_pipeline_auto",
        category="pipelines",
        description="Get pipeline ",
        examples=["Get smart pipeline: project_id='123'"],
        keywords=["smart", "pipeline", "CI/CD"]
    )
    @gitlab_error_handler(error_category="pipelines")
    @tool_access_control(required_tools=["pipelines"])
    async def gitlab_get_pipeline_auto(
            project_id: Optional[str] = None,
            pipeline_id: Optional[int] = None,
            conversation_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get pipeline ."""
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

            # If no pipeline_id, get the latest pipeline
            if not pipeline_id:
                pipelines = project.pipelines.list(per_page=1)
                if not pipelines:
                    return {"error": "No pipelines found"}
                pipeline_id = pipelines[0].id

            pipeline = project.pipelines.get(pipeline_id)
            return {
                'project_id': project_id,
                'pipeline': pipeline.asdict(),
                'smart_deduction': bool(not pipeline_id)
            }
        except Exception as e:
            return {"error": f"Could not get smart pipeline: {str(e)}"}

    logger.info("Enhanced pipeline tools registered: ALL tools completed")
