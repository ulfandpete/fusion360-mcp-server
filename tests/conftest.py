"""
Pytest configuration and fixtures for Fusion 360 MCP server tests.
"""

import asyncio
import json
import pytest
import pytest_asyncio
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import AsyncGenerator, Dict, Any
from unittest.mock import AsyncMock, MagicMock

# Add the project root to Python path so we can import our server
sys.path.insert(0, str(Path(__file__).parent.parent))

from fusion360_mcp_server import mcp as fusion360_server


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def server_instance():
    """Provide the FastMCP server instance for testing."""
    return fusion360_server


@pytest_asyncio.fixture
async def mock_mcp_server():
    """Create a mock MCP server for testing."""
    mock_server = AsyncMock()
    mock_server.name = "test-fusion360-mcp-server"
    mock_server.list_tools.return_value = {
        "tools": [
            {
                "name": "hello",
                "description": "A simple hello tool to test the MCP connection.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Optional name to greet"}
                    }
                }
            },
            {
                "name": "get_server_info",
                "description": "Get information about the Fusion 360 MCP server.",
                "inputSchema": {"type": "object", "properties": {}}
            },
            {
                "name": "check_fusion360_connection", 
                "description": "Check if Fusion 360 is accessible (placeholder implementation).",
                "inputSchema": {"type": "object", "properties": {}}
            }
        ]
    }
    return mock_server


@pytest_asyncio.fixture
async def server_process():
    """Start a real MCP server process for integration testing."""
    server_script = Path(__file__).parent.parent / "fusion360_mcp_server.py"
    
    # Start the server process
    process = subprocess.Popen(
        [sys.executable, str(server_script)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=0
    )
    
    # Give the server a moment to start
    await asyncio.sleep(0.1)
    
    yield process
    
    # Clean up
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


@pytest.fixture
def sample_mcp_request():
    """Provide a sample MCP JSON-RPC request."""
    return {
        "jsonrpc": "2.0",
        "method": "tools/list",
        "id": 1
    }


@pytest.fixture
def sample_tool_call_request():
    """Provide a sample MCP tool call request."""
    return {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {
            "name": "hello",
            "arguments": {"name": "Test"}
        },
        "id": 2
    }


@pytest.fixture
def mock_fusion360_api():
    """Mock Fusion 360 API for testing integration."""
    mock_api = MagicMock()
    mock_api.is_connected.return_value = False
    mock_api.get_version.return_value = "1.0.0"
    mock_api.create_sketch.return_value = {"sketch_id": "test_sketch_001"}
    return mock_api


@pytest.fixture
def temp_test_dir():
    """Create a temporary directory for test files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir)


@pytest_asyncio.fixture
async def mcp_client_session():
    """Create a mock MCP client session for testing."""
    session = AsyncMock()
    session.call_tool = AsyncMock()
    session.list_tools = AsyncMock()
    session.list_resources = AsyncMock()
    return session


class MCPTestHelper:
    """Helper class for MCP protocol testing."""
    
    @staticmethod
    def create_jsonrpc_request(method: str, params: Dict[str, Any] = None, request_id: int = 1) -> Dict[str, Any]:
        """Create a JSON-RPC request."""
        request = {
            "jsonrpc": "2.0", 
            "method": method,
            "id": request_id
        }
        if params:
            request["params"] = params
        return request
    
    @staticmethod
    def validate_jsonrpc_response(response: Dict[str, Any]) -> bool:
        """Validate a JSON-RPC response structure."""
        required_fields = ["jsonrpc", "id"]
        if not all(field in response for field in required_fields):
            return False
        
        if response["jsonrpc"] != "2.0":
            return False
            
        # Must have either result or error, but not both
        has_result = "result" in response
        has_error = "error" in response
        
        return has_result != has_error  # XOR - exactly one should be True
    
    @staticmethod
    async def send_request_to_process(process: subprocess.Popen, request: Dict[str, Any]) -> Dict[str, Any]:
        """Send a JSON-RPC request to a server process and get response."""
        request_json = json.dumps(request) + "\n"
        
        # Send request
        process.stdin.write(request_json)
        process.stdin.flush()
        
        # Read response
        response_line = process.stdout.readline()
        if not response_line:
            raise Exception("No response received from server")
            
        return json.loads(response_line.strip())


@pytest.fixture
def mcp_helper():
    """Provide the MCP test helper."""
    return MCPTestHelper()


# Async test utilities
@pytest_asyncio.fixture
async def async_test_timeout():
    """Provide a standard timeout for async tests."""
    return 5.0  # 5 seconds


# Markers for different test types
def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line("markers", "unit: Unit tests for individual components")
    config.addinivalue_line("markers", "integration: Integration tests for external systems") 
    config.addinivalue_line("markers", "mcp: MCP protocol specific tests")
    config.addinivalue_line("markers", "slow: Tests that take longer to run")
    config.addinivalue_line("markers", "asyncio: Async tests")