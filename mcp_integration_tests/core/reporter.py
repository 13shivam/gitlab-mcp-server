"""Reporter"""
import csv
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import List

GREEN = '\033[92m'
CYAN = '\033[94m'
RESET = '\033[0m'


@dataclass
class TestResult:
    tool_name: str
    category: str
    status: str
    error_type: str = ""
    error_message: str = ""
    response_time: float = 0.0
    timestamp: str = ""
    raw_response: str = ""


class Reporter:
    """Handles console and CSV reporting."""
    
    def __init__(self, csv_path: Path):
        self.csv_path = csv_path
        self.results: List[TestResult] = []
    
    def test_log(self, msg: str):
        """Green test runner logs."""
        print(f"{GREEN}[TEST-RUNNER] {msg}{RESET}", file=sys.stderr)
    
    def server_log(self, msg: str):
        """Cyan server logs."""
        print(f"{CYAN}[GITLAB-MCP-SERVER] {msg}{RESET}", file=sys.stderr)
    
    def write_result(self, result: TestResult):
        """Stream result to CSV immediately."""
        file_exists = self.csv_path.exists()
        with open(self.csv_path, 'a', newline='') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["tool_name", "category", "status", "error_type", 
                               "error_message", "response_time", "timestamp", "raw_response"])
            writer.writerow([result.tool_name, result.category, result.status, 
                           result.error_type, result.error_message, result.response_time,
                           result.timestamp, result.raw_response])
        self.results.append(result)
    
    def print_progress(self, current: int, total: int, result: TestResult):
        """Print progress with icons."""
        progress = f"[{current}/{total}]"
        icon = "✓" if result.status == "success" else "✗" if result.status == "failed" else "?"
        category = result.category[:8].ljust(8)
        
        self.test_log(f"{progress} {icon} {category} {result.tool_name} ({result.response_time}s)")
        
        if result.status == "failed" and result.error_message:
            self.test_log(f"    └─ {result.error_type}: {result.error_message[:80]}...")
    
    def print_summary(self):
        """Print final summary with error breakdown."""
        total = len(self.results)
        success = sum(1 for r in self.results if r.status == "success")
        failed = total - success
        avg_time = sum(r.response_time for r in self.results) / total if total > 0 else 0
        
        self.test_log("=" * 80)
        self.test_log("📈 TEST SUMMARY")
        self.test_log("=" * 80)
        self.test_log(f"Total: {total} | Success: {success} ({success/total*100:.1f}%) | "
                     f"Failed: {failed} ({failed/total*100:.1f}%)")
        self.test_log(f"Avg Response Time: {avg_time:.2f}s")
        
        # Error breakdown
        error_counts = {}
        for r in self.results:
            if r.error_type:
                error_counts[r.error_type] = error_counts.get(r.error_type, 0) + 1
        
        if error_counts:
            self.test_log("🔍 Error Breakdown:")
            for error_type, count in sorted(error_counts.items(), key=lambda x: x[1], reverse=True):
                self.test_log(f"  {error_type}: {count}")
        
        self.test_log(f"📁 Report: {self.csv_path}")
        self.test_log("=" * 80)
