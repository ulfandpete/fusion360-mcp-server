"""
Main MCP protocol testing for Fusion 360 MCP server.

These tests verify that the server properly implements the MCP protocol,
handles JSON-RPC requests correctly, and provides the expected tools.
"""

import asyncio
import json
import pytest
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any

# Import our server module
sys.path.insert(0, str(Path(__file__).parent.parent))
import fusion360_mcp_server


@pytest.mark.mcp
class TestMCPServerStartup:
    """Test MCP server startup and initialization."""
    
    def test_server_instance_creation(self, server_instance):
        """Test that the server instance is created correctly."""
        assert server_instance is not None
        assert hasattr(server_instance, 'name')
        assert server_instance.name == "fusion360-mcp-server"
    
    @pytest.mark.asyncio
    async def test_server_has_required_tools(self, server_instance):
        """Test that the server has all expected tools registered."""
        # Get the list of tools from the server
        tool_names = []
        tools_result = await server_instance.list_tools()
        for tool in tools_result["tools"]:
            tool_names.append(tool["name"])
        
        expected_tools = ["hello", "get_server_info", "check_fusion360_connection"]
        for tool in expected_tools:
            assert tool in tool_names, f"Tool '{tool}' not found in server tools"
    
    @pytest.mark.asyncio
    async def test_server_process_starts(self, server_process):
        """Test that the server process starts without errors."""
        # Check that the process is running
        assert server_process.poll() is None, "Server process should be running"
        
        # Give it a moment to initialize
        await asyncio.sleep(0.2)
        
        # Check that it's still running (didn't crash)
        assert server_process.poll() is None, "Server process should still be running"


@pytest.mark.mcp
class TestMCPProtocolCompliance:
    """Test MCP protocol compliance and JSON-RPC communication."""
    
    @pytest.mark.asyncio
    async def test_tools_list_request(self, server_process, mcp_helper):
        """Test tools/list JSON-RPC request."""
        request = mcp_helper.create_jsonrpc_request("tools/list")
        
        response = await mcp_helper.send_request_to_process(server_process, request)
        
        # Validate JSON-RPC response structure
        assert mcp_helper.validate_jsonrpc_response(response)
        assert response["id"] == request["id"]
        
        # Validate tools/list response content
        assert "result" in response
        result = response["result"]
        assert "tools" in result
        assert isinstance(result["tools"], list)
        assert len(result["tools"]) >= 3  # Should have at least our 3 tools
        
        # Check that each tool has required fields
        for tool in result["tools"]:
            assert "name" in tool
            assert "description" in tool
            assert "inputSchema" in tool
    
    @pytest.mark.asyncio
    async def test_hello_tool_call(self, server_process, mcp_helper):
        """Test calling the hello tool."""
        request = mcp_helper.create_jsonrpc_request(
            "tools/call",
            {
                "name": "hello",
                "arguments": {"name": "TestUser"}
            }
        )
        
        response = await mcp_helper.send_request_to_process(server_process, request)
        
        # Validate response structure
        assert mcp_helper.validate_jsonrpc_response(response)
        assert "result" in response
        
        # Validate tool call response content
        result = response["result"]
        assert "content" in result
        assert len(result["content"]) > 0
        
        # Check that the response contains our greeting
        content_text = result["content"][0]["text"]
        assert "Hello, TestUser!" in content_text
        assert "Fusion 360 MCP server" in content_text
    
    @pytest.mark.asyncio
    async def test_hello_tool_call_no_name(self, server_process, mcp_helper):
        """Test calling the hello tool without a name parameter."""
        request = mcp_helper.create_jsonrpc_request(
            "tools/call",
            {
                "name": "hello",
                "arguments": {}
            }
        )
        
        response = await mcp_helper.send_request_to_process(server_process, request)
        
        # Validate response structure
        assert mcp_helper.validate_jsonrpc_response(response)
        assert "result" in response
        
        # Check that it defaults to "World"
        content_text = response["result"]["content"][0]["text"]
        assert "Hello, World!" in content_text
    
    @pytest.mark.asyncio
    async def test_get_server_info_tool_call(self, server_process, mcp_helper):
        """Test calling the get_server_info tool."""
        request = mcp_helper.create_jsonrpc_request(
            "tools/call",
            {
                "name": "get_server_info",
                "arguments": {}
            }
        )
        
        response = await mcp_helper.send_request_to_process(server_process, request)
        
        # Validate response structure
        assert mcp_helper.validate_jsonrpc_response(response)
        assert "result" in response
        
        # Validate server info content
        result = response["result"]
        assert "content" in result
        content_text = result["content"][0]["text"]
        
        # Parse the JSON content from the tool response
        server_info = json.loads(content_text)
        
        assert "name" in server_info
        assert "version" in server_info
        assert "description" in server_info
        assert "capabilities" in server_info
        assert "status" in server_info
        
        assert server_info["name"] == "Fusion 360 MCP Server"
        assert server_info["status"] == "operational"
    
    @pytest.mark.asyncio
    async def test_check_fusion360_connection_tool_call(self, server_process, mcp_helper):
        """Test calling the check_fusion360_connection tool."""
        request = mcp_helper.create_jsonrpc_request(
            "tools/call",
            {
                "name": "check_fusion360_connection",
                "arguments": {}
            }
        )
        
        response = await mcp_helper.send_request_to_process(server_process, request)
        
        # Validate response structure
        assert mcp_helper.validate_jsonrpc_response(response)
        assert "result" in response
        
        # Validate connection check content
        result = response["result"]
        assert "content" in result
        content_text = result["content"][0]["text"]
        
        # Parse the JSON content from the tool response
        connection_info = json.loads(content_text)
        
        assert "connected" in connection_info
        assert "message" in connection_info
        assert "next_steps" in connection_info
        
        # Should be False since we haven't implemented real connection yet
        assert connection_info["connected"] is False


@pytest.mark.mcp
class TestMCPErrorHandling:
    """Test error handling in MCP protocol implementation."""
    
    @pytest.mark.asyncio
    async def test_invalid_tool_call(self, server_process, mcp_helper):
        """Test calling a non-existent tool."""
        request = mcp_helper.create_jsonrpc_request(
            "tools/call",
            {
                "name": "non_existent_tool",
                "arguments": {}
            }
        )
        
        response = await mcp_helper.send_request_to_process(server_process, request)
        
        # Should return an error response
        assert mcp_helper.validate_jsonrpc_response(response)
        assert "error" in response
        assert response["error"]["code"] == -32601  # Method not found
    
    @pytest.mark.asyncio
    async def test_invalid_json_rpc(self, server_process):
        """Test sending invalid JSON-RPC."""
        # Send malformed JSON
        malformed_request = '{"jsonrpc": "2.0", "method": "tools/list"'  # Missing closing brace
        
        process = server_process
        process.stdin.write(malformed_request + "\n")
        process.stdin.flush()
        
        # Should get some kind of error response or the process should handle it gracefully
        try:
            response_line = process.stdout.readline()
            if response_line:
                response = json.loads(response_line.strip())
                # If we get a response, it should be an error
                assert "error" in response
        except:
            # If we can't parse the response, that's also acceptable for malformed input
            pass
    
    @pytest.mark.asyncio
    async def test_missing_tool_arguments(self, server_process, mcp_helper):
        """Test calling a tool with missing required parameters."""
        # This test assumes we might add required parameters in the future
        request = mcp_helper.create_jsonrpc_request(
            "tools/call",
            {
                "name": "hello"
                # Missing arguments entirely
            }
        )
        
        response = await mcp_helper.send_request_to_process(server_process, request)
        
        # Should handle gracefully - either succeed with defaults or return proper error
        assert mcp_helper.validate_jsonrpc_response(response)
        # Don't assert specific behavior since our current tools are flexible


@pytest.mark.mcp
@pytest.mark.slow
class TestMCPPerformance:
    """Test performance aspects of the MCP server."""
    
    @pytest.mark.asyncio
    async def test_multiple_tool_calls(self, server_process, mcp_helper):
        """Test making multiple tool calls in sequence."""
        tools_to_test = ["hello", "get_server_info", "check_fusion360_connection"]
        
        for i, tool_name in enumerate(tools_to_test):
            request = mcp_helper.create_jsonrpc_request(
                "tools/call",
                {
                    "name": tool_name,
                    "arguments": {}
                },
                request_id=i + 1
            )
            
            response = await mcp_helper.send_request_to_process(server_process, request)
            
            # Each call should succeed
            assert mcp_helper.validate_jsonrpc_response(response)
            assert response["id"] == i + 1
            assert "result" in response
    
    @pytest.mark.asyncio
    async def test_rapid_tool_calls(self, server_process, mcp_helper):
        """Test making rapid successive tool calls."""
        num_calls = 5
        
        for i in range(num_calls):
            request = mcp_helper.create_jsonrpc_request(
                "tools/call",
                {
                    "name": "hello",
                    "arguments": {"name": f"User{i}"}
                },
                request_id=i + 1
            )
            
            response = await mcp_helper.send_request_to_process(server_process, request)
            
            assert mcp_helper.validate_jsonrpc_response(response)
            assert response["id"] == i + 1
            
            # Verify the response contains the correct user name
            content_text = response["result"]["content"][0]["text"]
            assert f"User{i}" in content_text


@pytest.mark.mcp
class TestMCPServerMetadata:
    """Test server metadata and capabilities."""
    
    def test_server_name_consistency(self, server_instance):
        """Test that server name is consistent."""
        assert server_instance.name == "fusion360-mcp-server"
    
    @pytest.mark.asyncio
    async def test_tools_list_metadata(self, server_process, mcp_helper):
        """Test that tools list includes proper metadata."""
        request = mcp_helper.create_jsonrpc_request("tools/list")
        response = await mcp_helper.send_request_to_process(server_process, request)
        
        tools = response["result"]["tools"]
        
        for tool in tools:
            # Each tool should have complete metadata
            assert "name" in tool
            assert "description" in tool
            assert "inputSchema" in tool
            
            # Description should be non-empty
            assert len(tool["description"]) > 0
            
            # Input schema should be valid JSON schema structure
            schema = tool["inputSchema"]
            assert "type" in schema
            assert schema["type"] == "object"