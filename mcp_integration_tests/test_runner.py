#!/usr/bin/env python3
"""test runner"""
import sys
import time
import argparse
from pathlib import Path
from datetime import datetime

from core import MCPClient, Reporter, ResponseAnalyzer
from config.tools import projects, issues, merge_requests, pipelines, repository, general, search, system

DELAY_SECONDS = 2


def load_tools(categories=None, tool_names=None):
    """Load tools from config modules with optional filtering."""
    all_modules = {
        "general": general,
        "issues": issues,
        "merge_requests": merge_requests,
        "pipelines": pipelines,
        "projects": projects,
        "repository": repository,
        "search" : search,
        "system" : system
    }
    
    all_tools = []
    for cat_name, module in all_modules.items():
        if categories is None or cat_name in categories:
            all_tools.extend(module.TOOLS)
    
    # Filter by enabled flag
    all_tools = [t for t in all_tools if t.get("enabled", True)]
    
    # Filter by tool names if specified
    if tool_names:
        all_tools = [t for t in all_tools if t["name"] in tool_names]
    
    return all_tools


def run_tests(categories=None, tool_names=None):
    """Run tests with optional filtering."""
    tools = load_tools(categories, tool_names)
    
    if not tools:
        print("No tools to test. Check your filters.", file=sys.stderr)
        return
    
    reports_dir = Path(__file__).parent.parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    csv_path = reports_dir / f"test_results_detailed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    reporter = Reporter(csv_path)
    
    reporter.test_log(f"🚀 Starting test run at {datetime.now()}")
    reporter.test_log(f"📊 Testing {len(tools)} tools via subprocess MCP transport")
    if categories:
        reporter.test_log(f"🏷️  Categories: {', '.join(categories)}")
    if tool_names:
        reporter.test_log(f"🔧 Tools: {', '.join(tool_names)}")
    reporter.test_log(f"📁 Results: {csv_path}")
    reporter.test_log("-" * 80)
    
    client = MCPClient(
        server_cmd=[sys.executable, "-m", "src.server"],
        log_callback=reporter.server_log,
        test_log_callback=reporter.test_log
    )
    
    try:
        client.start()
        time.sleep(3)  # Give server more time to initialize
        
        reporter.test_log("Sending initialize...")
        init_response = client.initialize()
        reporter.test_log(f"Init response received: {bool(init_response)}")
        time.sleep(1)
        
        # Test each tool
        for idx, tool in enumerate(tools, start=2):
            reporter.test_log(f"🔧 Testing: {tool['name']} ({tool['category']})")
            
            start_time = time.time()
            response = client.call_tool(tool["name"], tool["arguments"], idx)
            elapsed = time.time() - start_time
            
            result = ResponseAnalyzer.analyze(response, tool["name"], tool["category"], elapsed)
            reporter.write_result(result)
            reporter.print_progress(idx - 1, len(tools), result)
            
            if idx < len(tools) + 1:
                time.sleep(DELAY_SECONDS)
        
        reporter.print_summary()
    
    finally:
        client.stop()


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="GitLab MCP API Server Test Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python test_runner.py                                    # Run all tests
  python test_runner.py --category projects                # Test projects only
  python test_runner.py --category projects issues         # Test multiple categories
  python test_runner.py --tool gitlab_list_projects  # Test single tool
  python test_runner.py --category projects --tool gitlab_get_project  # Combined filters
        """
    )
    parser.add_argument(
        "--category", 
        nargs="+", 
        choices=["projects", "issues", "merge_requests", "pipelines", "repository", "general", "system", "search"],
        help="Test specific categories"
    )
    parser.add_argument(
        "--tool", 
        nargs="+", 
        help="Test specific tools by name"
    )
    
    args = parser.parse_args()
    
    run_tests(categories=args.category, tool_names=args.tool)


if __name__ == "__main__":
    main()
