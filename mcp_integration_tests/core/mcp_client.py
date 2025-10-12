"""MCP client subprocess stdio protocol handling."""
import subprocess
import threading
import json
from typing import Dict, Any, Callable, List


class MCPClient:
    """Handles MCP protocol over subprocess stdio."""
    
    def __init__(self, server_cmd: List[str], log_callback: Callable[[str], None], test_log_callback: Callable[[str], None] = None):
        self.process = None
        self.log_callback = log_callback
        self.test_log_callback = test_log_callback or log_callback
        self.server_cmd = server_cmd
    
    def start(self):
        """Start server and forward logs."""
        self.process = subprocess.Popen(
            self.server_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        # Log forwarding thread
        def forward_logs():
            for line in iter(self.process.stderr.readline, ''):
                if line.strip():
                    self.log_callback(line.strip())
        
        threading.Thread(target=forward_logs, daemon=True).start()
    
    def initialize(self):
        """MCP handshake."""
        init_msg = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1.0"}
            }
        }
        response = self.send(init_msg)
        
        # Send initialized notification (no response expected)
        notify_msg = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        self.send(notify_msg, expect_response=False)
        
        return response
    
    def call_tool(self, name: str, arguments: dict, msg_id: int) -> Dict[str, Any]:
        """Call a tool and return response."""
        msg = {
            "jsonrpc": "2.0",
            "id": msg_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments}
        }
        return self.send(msg)
    
    def send(self, msg: dict, expect_response: bool = True) -> Dict[str, Any]:
        """Send message and optionally read response."""
        if not self.process:
            return {"error": {"message": "Server not started"}}
        
        try:
            msg_str = json.dumps(msg)
            
            # Log sending
            method = msg.get('method', 'unknown')
            msg_id = msg.get('id', 'N/A')
            self.test_log_callback(f"Sending: {method} (id: {msg_id})")
            
            self.process.stdin.write(msg_str + "\n")
            self.process.stdin.flush()
            
            if expect_response:
                response_line = self.process.stdout.readline().strip()
                
                # Log response
                self.test_log_callback(f"Response received: {len(response_line)} chars")
                
                return json.loads(response_line) if response_line else {}
            return {}
        except Exception as e:
            self.test_log_callback(f"Error in send_message: {e}")
            return {"error": {"message": str(e)}}
    
    def stop(self):
        """Terminate server."""
        if self.process:
            self.process.terminate()
            self.process.wait()
