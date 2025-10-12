# GitLab MCP API Server - Test Suite

**Prerequisites:** Test suite requires a GitLab token. Ensure the project directory has a `.env` file with the mandatory token configuration.

## Quick Start

```bash
# Show all options
python test_runner.py --help

# Run all tests
python test_runner.py

# Test specific category
python test_runner.py --category projects

# Test multiple categories
python test_runner.py --category projects issues

# Test single tool
python test_runner.py --tool gitlab_list_projects

# Combined filters
python test_runner.py --category projects --tool gitlab_get_project
```

![architecture_test_runner.png](../assets/architecture_test_runner.png)

## Features
✅ **Subprocess MCP Protocol** - Real stdio communication with server  
✅ **Real-time Log Forwarding** - Color-coded server logs (cyan) and test logs (green)  
✅ **Streaming CSV Output** - Results saved immediately, survives crashes  
✅ **Smart Error Categorization** - 403, 401, 404, API errors, parse errors  
✅ **Rich Console Output** - Separate Server and Test Logs on same console  
✅ **Selective Execution** - Filter by category or tool name  
✅ **Declarative Config** - Add tools without touching test code  

**Categories:** projects (20), issues (22), merge_requests (19), pipelines (8), repository (5), general (1)  

## Adding New Tools

### 1. Add to appropriate category file:

```python
# tests/config/tools/projects.py
from ..fixtures import FIXTURES

TOOLS = [
    # ... existing tools
    {
        "name": "gitlab_new_tool_added",
        "category": "projects",
        "arguments": {"project_id": FIXTURES.project_id},
        "enabled": True
    },
]
```

### 2. Run tests:

```bash
python test_runner.py --tool gitlab_new_tool_added
```

That's it! No test code changes needed.

## Modifying Test Data

Edit `tests/config/fixtures.py`:

```python
@dataclass
class TestFixtures:
    project_id: str = "your/project/path"
    branch_name: str = "main"
    issue_iid: int = 123
    # ... etc
```
All tools automatically use updated fixtures.

## Output

###  Separate Server and Test Logs on same console  

![test_runner_console_view.png](../assets/test_runner_console_view.png)


### CSV Output
```csv
tool_name,category,status,error_type,error_message,response_time,timestamp,raw_response
gitlab_list_projects,projects,success,,,1.234,2025-10-09T16:47:01,"{...}"
gitlab_get_project,projects,failed,404_not_found,Project not found,0.567,2025-10-09T16:47:03,"{...}"
```

## Disabling Tools

Set `enabled: False` in tool config:

```python
{
    "name": "gitlab_flaky_tool",
    "category": "projects",
    "arguments": {...},
    "enabled": False  # Skip this tool
},
```

## Troubleshooting

**Server won't start:**
```bash
# Check server manually
python -m src.server
```

**No tools found:**
```bash
# Verify category name
python test_runner.py --category projects  # ✓ Correct
python test_runner.py --category project   # ✗ Wrong
```

**Import errors:**
```bash
# Run from project root
cd /path/to/gitlab-mcp-server
python tests/test_runner.py
```
