"""Response analyzer."""
import json
from datetime import datetime
from .reporter import TestResult


class ResponseAnalyzer:
    """Analyzes MCP responses and categorizes errors."""
    
    @staticmethod
    def analyze(response: dict, tool_name: str, category: str, elapsed: float) -> TestResult:
        result = TestResult(
            tool_name=tool_name,
            category=category,
            status="unknown",
            response_time=round(elapsed, 3),
            timestamp=datetime.now().isoformat(),
            raw_response=json.dumps(response).replace('"', '""')
        )
        
        if "result" in response:
            content = response["result"].get("content", [])
            if content and len(content) > 0:
                text = content[0].get("text", "")
                try:
                    parsed = json.loads(text)
                    if "error" in parsed:
                        result.status = "failed"
                        result.error_message = parsed["error"]
                        result.error_type = ResponseAnalyzer._categorize_error(result.error_message)
                    else:
                        result.status = "success"
                except json.JSONDecodeError:
                    result.status = "success" if text and "error" not in text.lower() else "failed"
                    if result.status == "failed":
                        result.error_type = "parse_error"
        elif "error" in response:
            result.status = "failed"
            result.error_type = "jsonrpc_error"
            result.error_message = response["error"].get("message", "Unknown error")
        
        return result
    
    @staticmethod
    def _categorize_error(error_msg: str) -> str:
        """Categorize error by HTTP code or type."""
        if any(code in error_msg for code in ["403", "Forbidden"]):
            return "403_forbidden"
        elif any(code in error_msg for code in ["401", "Unauthorized"]):
            return "401_unauthorized"
        elif any(code in error_msg for code in ["404", "Not Found"]):
            return "404_not_found"
        else:
            return "api_error"
