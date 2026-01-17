"""
Comprehensive test script for FastAPI MCP Multi-Agent System.
Tests all endpoints and functionality.
"""

import sys
import io

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import requests
import json
import time
import sys
from typing import Dict, Any, Optional
from datetime import datetime


class Colors:
    """ANSI color codes for terminal output."""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


class TestRunner:
    """Test runner for the FastAPI MCP application."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.results = []
        self.session_id: Optional[str] = None
        
    def log(self, message: str, color: str = Colors.RESET):
        """Print colored log message."""
        print(f"{color}{message}{Colors.RESET}")
        
    def test_result(self, test_name: str, passed: bool, details: str = ""):
        """Record test result."""
        status = "[PASS]" if passed else "[FAIL]"
        color = Colors.GREEN if passed else Colors.RED
        self.log(f"{status}: {test_name}", color)
        if details:
            self.log(f"  {details}", Colors.CYAN)
        self.results.append({
            "test": test_name,
            "passed": passed,
            "details": details,
            "timestamp": datetime.now().isoformat()
        })
        return passed
        
    def test_health_check(self) -> bool:
        """Test gateway health endpoint."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("TEST 1: Gateway Health Check", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            if response.status_code == 200:
                data = response.json()
                return self.test_result(
                    "Gateway Health Check",
                    data.get("status") == "healthy",
                    f"Status: {data.get('status')}"
                )
            else:
                return self.test_result(
                    "Gateway Health Check",
                    False,
                    f"HTTP {response.status_code}: {response.text}"
                )
        except requests.exceptions.ConnectionError:
            return self.test_result(
                "Gateway Health Check",
                False,
                "Cannot connect to gateway. Is it running?"
            )
        except Exception as e:
            return self.test_result(
                "Gateway Health Check",
                False,
                f"Error: {str(e)}"
            )
    
    def test_agents_health(self) -> bool:
        """Test agents health endpoint."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("TEST 2: Agents Health Check", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        
        try:
            response = requests.get(f"{self.base_url}/api/agents/health", timeout=10)
            if response.status_code == 200:
                data = response.json()
                agents = data.get("agents", {})
                
                all_healthy = True
                details = []
                for agent_name, agent_info in agents.items():
                    status = agent_info.get("status", "unknown")
                    latency = agent_info.get("latency_ms", 0)
                    is_healthy = status == "healthy"
                    all_healthy = all_healthy and is_healthy
                    details.append(f"{agent_name}: {status} ({latency}ms)")
                
                return self.test_result(
                    "Agents Health Check",
                    all_healthy,
                    "; ".join(details)
                )
            else:
                return self.test_result(
                    "Agents Health Check",
                    False,
                    f"HTTP {response.status_code}: {response.text}"
                )
        except Exception as e:
            return self.test_result(
                "Agents Health Check",
                False,
                f"Error: {str(e)}"
            )
    
    def test_index_repository(self) -> Optional[str]:
        """Test repository indexing."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("TEST 3: Repository Indexing", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        
        try:
            # Use a small test repository for faster testing
            test_repo = "https://github.com/tiangolo/fastapi.git"
            
            self.log(f"Indexing repository: {test_repo}", Colors.CYAN)
            
            response = requests.post(
                f"{self.base_url}/api/index",
                json={
                    "repository_url": test_repo,
                    "incremental": False
                },
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                job_id = data.get("job_id")
                status = data.get("status")
                
                if job_id:
                    self.test_result(
                        "Index Request Submitted",
                        True,
                        f"Job ID: {job_id}, Status: {status}"
                    )
                    
                    # Monitor indexing progress
                    self.log("\nMonitoring indexing progress...", Colors.YELLOW)
                    max_wait = 300  # 5 minutes max
                    start_time = time.time()
                    last_progress = 0
                    
                    while time.time() - start_time < max_wait:
                        status_response = requests.get(
                            f"{self.base_url}/api/index/status/{job_id}",
                            timeout=10
                        )
                        
                        if status_response.status_code == 200:
                            status_data = status_response.json()
                            current_status = status_data.get("status")
                            progress = status_data.get("progress_percentage", 0)
                            files_processed = status_data.get("files_processed", 0)
                            total_files = status_data.get("total_files", 0)
                            
                            if progress != last_progress:
                                self.log(
                                    f"  Progress: {progress:.1f}% "
                                    f"({files_processed}/{total_files} files)",
                                    Colors.CYAN
                                )
                                last_progress = progress
                            
                            if current_status == "completed":
                                entities = status_data.get("entities_created", 0)
                                relationships = status_data.get("relationships_created", 0)
                                self.test_result(
                                    "Indexing Completed",
                                    True,
                                    f"Entities: {entities}, Relationships: {relationships}"
                                )
                                return job_id
                            elif current_status == "failed":
                                error = status_data.get("error", "Unknown error")
                                self.test_result(
                                    "Indexing Failed",
                                    False,
                                    f"Error: {error}"
                                )
                                return None
                        
                        time.sleep(3)
                    
                    self.test_result(
                        "Indexing Timeout",
                        False,
                        "Indexing did not complete within timeout period"
                    )
                    return None
                else:
                    return self.test_result(
                        "Index Request",
                        False,
                        "No job_id returned"
                    )
            else:
                return self.test_result(
                    "Index Request",
                    False,
                    f"HTTP {response.status_code}: {response.text}"
                )
        except Exception as e:
            self.test_result(
                "Index Request",
                False,
                f"Error: {str(e)}"
            )
            return None
    
    def test_graph_statistics(self) -> bool:
        """Test graph statistics endpoint."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("TEST 4: Graph Statistics", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        
        try:
            response = requests.get(f"{self.base_url}/api/graph/statistics", timeout=10)
            if response.status_code == 200:
                data = response.json()
                total_nodes = data.get("total_nodes", 0)
                total_relationships = data.get("total_relationships", 0)
                
                return self.test_result(
                    "Graph Statistics",
                    True,
                    f"Nodes: {total_nodes}, Relationships: {total_relationships}"
                )
            else:
                return self.test_result(
                    "Graph Statistics",
                    False,
                    f"HTTP {response.status_code}: {response.text}"
                )
        except Exception as e:
            return self.test_result(
                "Graph Statistics",
                False,
                f"Error: {str(e)}"
            )
    
    def test_chat_simple(self) -> bool:
        """Test simple chat query."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("TEST 5: Simple Chat Query", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        
        try:
            query = "What is FastAPI?"
            self.log(f"Query: {query}", Colors.CYAN)
            
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={"message": query},
                timeout=60
            )
            
            if response.status_code == 200:
                data = response.json()
                self.session_id = data.get("session_id")
                message = data.get("message", "")
                agents_used = data.get("agents_used", [])
                execution_time = data.get("execution_time_ms", 0)
                
                # Convert agents_used to strings for display
                agents_str = [str(a) for a in agents_used] if agents_used else []
                
                has_response = len(message) > 0
                
                return self.test_result(
                    "Simple Chat Query",
                    has_response,
                    f"Response length: {len(message)} chars, "
                    f"Agents: {', '.join(agents_str)}, "
                    f"Time: {execution_time:.2f}ms"
                )
            else:
                return self.test_result(
                    "Simple Chat Query",
                    False,
                    f"HTTP {response.status_code}: {response.text}"
                )
        except Exception as e:
            return self.test_result(
                "Simple Chat Query",
                False,
                f"Error: {str(e)}"
            )
    
    def test_chat_followup(self) -> bool:
        """Test follow-up chat query with session."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("TEST 6: Follow-up Chat Query", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        
        if not self.session_id:
            return self.test_result(
                "Follow-up Chat Query",
                False,
                "No session ID available from previous test"
            )
        
        try:
            query = "What are its main features?"
            self.log(f"Follow-up Query: {query}", Colors.CYAN)
            
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={
                    "message": query,
                    "session_id": self.session_id
                },
                timeout=60
            )
            
            if response.status_code == 200:
                data = response.json()
                message = data.get("message", "")
                agents_used = data.get("agents_used", [])
                
                # Convert agents_used to strings for display
                agents_str = [str(a) for a in agents_used] if agents_used else []
                
                has_response = len(message) > 0
                
                return self.test_result(
                    "Follow-up Chat Query",
                    has_response,
                    f"Response length: {len(message)} chars, "
                    f"Agents: {', '.join(agents_str)}"
                )
            else:
                return self.test_result(
                    "Follow-up Chat Query",
                    False,
                    f"HTTP {response.status_code}: {response.text}"
                )
        except Exception as e:
            return self.test_result(
                "Follow-up Chat Query",
                False,
                f"Error: {str(e)}"
            )
    
    def test_chat_history(self) -> bool:
        """Test chat history retrieval."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("TEST 7: Chat History", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        
        if not self.session_id:
            return self.test_result(
                "Chat History",
                False,
                "No session ID available"
            )
        
        try:
            response = requests.get(
                f"{self.base_url}/api/chat/history/{self.session_id}",
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                messages = data.get("messages", [])
                message_count = len(messages)
                
                return self.test_result(
                    "Chat History",
                    message_count >= 4,  # At least 2 user + 2 assistant messages
                    f"Found {message_count} messages in history"
                )
            else:
                return self.test_result(
                    "Chat History",
                    False,
                    f"HTTP {response.status_code}: {response.text}"
                )
        except Exception as e:
            return self.test_result(
                "Chat History",
                False,
                f"Error: {str(e)}"
            )
    
    def test_complex_query(self) -> bool:
        """Test complex query."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("TEST 8: Complex Query", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        
        try:
            query = "How does FastAPI handle request validation?"
            self.log(f"Complex Query: {query}", Colors.CYAN)
            
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={"message": query},
                timeout=90
            )
            
            if response.status_code == 200:
                data = response.json()
                message = data.get("message", "")
                agents_used = data.get("agents_used", [])
                
                # Convert agents_used to strings for display
                agents_str = [str(a) for a in agents_used] if agents_used else []
                
                has_response = len(message) > 50  # Complex queries should have longer responses
                
                return self.test_result(
                    "Complex Query",
                    has_response,
                    f"Response length: {len(message)} chars, "
                    f"Agents: {', '.join(agents_str)}"
                )
            else:
                return self.test_result(
                    "Complex Query",
                    False,
                    f"HTTP {response.status_code}: {response.text}"
                )
        except Exception as e:
            return self.test_result(
                "Complex Query",
                False,
                f"Error: {str(e)}"
            )
    
    def run_all_tests(self, skip_indexing: bool = False):
        """Run all tests."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("FASTAPI MCP APPLICATION TEST SUITE", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        self.log(f"Base URL: {self.base_url}", Colors.CYAN)
        self.log(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", Colors.CYAN)
        
        # Test 1: Health checks
        health_ok = self.test_health_check()
        if not health_ok:
            self.log("\n[WARNING] Gateway is not healthy. Some tests may fail.", Colors.YELLOW)
        
        agents_ok = self.test_agents_health()
        
        # Test 2: Graph statistics (may be empty if not indexed)
        self.test_graph_statistics()
        
        # Test 3: Indexing (optional, can be skipped)
        job_id = None
        if not skip_indexing:
            job_id = self.test_index_repository()
            if job_id:
                # Wait a bit for indexing to be fully processed
                time.sleep(2)
                # Check statistics again after indexing
                self.test_graph_statistics()
        else:
            self.log("\n[SKIP] Skipping indexing test", Colors.YELLOW)
        
        # Test 4: Chat queries
        self.test_chat_simple()
        self.test_chat_followup()
        self.test_chat_history()
        self.test_complex_query()
        
        # Summary
        self.print_summary()
    
    def print_summary(self):
        """Print test summary."""
        self.log("\n" + "="*60, Colors.BOLD)
        self.log("TEST SUMMARY", Colors.BOLD)
        self.log("="*60, Colors.BOLD)
        
        total = len(self.results)
        passed = sum(1 for r in self.results if r["passed"])
        failed = total - passed
        
        self.log(f"Total Tests: {total}", Colors.CYAN)
        self.log(f"Passed: {passed}", Colors.GREEN)
        self.log(f"Failed: {failed}", Colors.RED if failed > 0 else Colors.GREEN)
        
        if failed > 0:
            self.log("\nFailed Tests:", Colors.RED)
            for result in self.results:
                if not result["passed"]:
                    self.log(f"  [FAIL] {result['test']}: {result['details']}", Colors.RED)
        
        # Save results to file
        report_file = f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump({
                "summary": {
                    "total": total,
                    "passed": passed,
                    "failed": failed,
                    "timestamp": datetime.now().isoformat()
                },
                "results": self.results
            }, f, indent=2)
        
        self.log(f"\n[REPORT] Detailed report saved to: {report_file}", Colors.CYAN)
        
        # Exit code
        sys.exit(0 if failed == 0 else 1)


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Test FastAPI MCP Application")
    parser.add_argument(
        "--url",
        default="http://localhost:8000",
        help="Base URL of the gateway (default: http://localhost:8000)"
    )
    parser.add_argument(
        "--skip-indexing",
        action="store_true",
        help="Skip repository indexing test"
    )
    
    args = parser.parse_args()
    
    runner = TestRunner(base_url=args.url)
    runner.run_all_tests(skip_indexing=args.skip_indexing)


if __name__ == "__main__":
    main()
