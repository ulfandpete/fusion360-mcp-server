"""
Unit tests for individual MCP tools in the Fusion 360 MCP server.

These tests focus on testing each tool's functionality in isolation,
without the overhead of the full MCP protocol stack.
"""

import json
import pytest
import sys
from pathlib import Path
from unittest.mock import Mock, patch

# Import our server module
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import fusion360_mcp_server


@pytest.mark.unit
class TestHelloTool:
    """Test the hello tool functionality."""
    
    def test_hello_with_name(self):
        """Test hello tool with a provided name."""
        result = fusion360_mcp_server.hello("TestUser")
        
        assert isinstance(result, str)
        assert "Hello, TestUser!" in result
        assert "Fusion 360 MCP server" in result
        assert "ready to help with your CAD/CAM tasks" in result
    
    def test_hello_without_name(self):
        """Test hello tool without providing a name."""
        result = fusion360_mcp_server.hello()
        
        assert isinstance(result, str)
        assert "Hello, World!" in result
        assert "Fusion 360 MCP server" in result
    
    def test_hello_with_none_name(self):
        """Test hello tool with None as name."""
        result = fusion360_mcp_server.hello(None)
        
        assert isinstance(result, str)
        assert "Hello, World!" in result
    
    def test_hello_with_empty_string_name(self):
        """Test hello tool with empty string as name."""
        result = fusion360_mcp_server.hello("")
        
        assert isinstance(result, str)
        # Empty string should be treated as provided, not default to World
        assert "Hello, !" in result
    
    def test_hello_with_special_characters(self):
        """Test hello tool with special characters in name."""
        special_name = "User123!@#$%^&*()"
        result = fusion360_mcp_server.hello(special_name)
        
        assert isinstance(result, str)
        assert f"Hello, {special_name}!" in result
    
    @patch('fusion360_mcp_server.logger')
    def test_hello_logs_correctly(self, mock_logger):
        """Test that hello tool logs the correct information."""
        test_name = "LogTestUser"
        fusion360_mcp_server.hello(test_name)
        
        # Verify that logger.info was called with correct message
        mock_logger.info.assert_called_once_with(f"Hello tool called with name: {test_name}")


@pytest.mark.unit
class TestGetServerInfoTool:
    """Test the get_server_info tool functionality."""
    
    def test_get_server_info_structure(self):
        """Test that get_server_info returns proper structure."""
        result = fusion360_mcp_server.get_server_info()
        
        assert isinstance(result, dict)
        
        # Check required fields
        required_fields = ["name", "version", "description", "capabilities", "status"]
        for field in required_fields:
            assert field in result, f"Missing required field: {field}"
    
    def test_get_server_info_values(self):
        """Test that get_server_info returns expected values."""
        result = fusion360_mcp_server.get_server_info()
        
        assert result["name"] == "Fusion 360 MCP Server"
        assert result["version"] == "1.0.0"
        assert result["status"] == "operational"
        assert "Model Context Protocol server for Autodesk Fusion 360" in result["description"]
    
    def test_get_server_info_capabilities(self):
        """Test that get_server_info includes expected capabilities."""
        result = fusion360_mcp_server.get_server_info()
        
        capabilities = result["capabilities"]
        assert isinstance(capabilities, list)
        assert len(capabilities) > 0
        
        # Check for expected capabilities
        capability_text = " ".join(capabilities)
        assert "Basic connection testing" in capability_text
        assert "3D modeling operations" in capability_text
        assert "CAM toolpath generation" in capability_text
    
    def test_get_server_info_consistency(self):
        """Test that get_server_info returns consistent results."""
        result1 = fusion360_mcp_server.get_server_info()
        result2 = fusion360_mcp_server.get_server_info()
        
        assert result1 == result2
    
    @patch('fusion360_mcp_server.logger')
    def test_get_server_info_logs_correctly(self, mock_logger):
        """Test that get_server_info logs correctly."""
        fusion360_mcp_server.get_server_info()
        
        mock_logger.info.assert_called_once_with("Server info requested")


@pytest.mark.unit
class TestCheckFusion360ConnectionTool:
    """Test the check_fusion360_connection tool functionality."""
    
    def test_check_fusion360_connection_structure(self):
        """Test that check_fusion360_connection returns proper structure."""
        result = fusion360_mcp_server.check_fusion360_connection()
        
        assert isinstance(result, dict)
        
        # Check required fields
        required_fields = ["connected", "message", "next_steps"]
        for field in required_fields:
            assert field in result, f"Missing required field: {field}"
    
    def test_check_fusion360_connection_values(self):
        """Test that check_fusion360_connection returns expected values."""
        result = fusion360_mcp_server.check_fusion360_connection()
        
        # Should be False since Fusion 360 is not running in test environment
        assert result["connected"] is False
        assert isinstance(result["message"], str)
        assert len(result["message"]) > 0
        assert "not running" in result["message"].lower()
    
    def test_check_fusion360_connection_next_steps(self):
        """Test that check_fusion360_connection provides next steps."""
        result = fusion360_mcp_server.check_fusion360_connection()
        
        next_steps = result["next_steps"]
        assert isinstance(next_steps, list)
        assert len(next_steps) > 0
        
        # Check for expected next steps (updated for new functionality)
        steps_text = " ".join(next_steps)
        assert "Start Fusion 360" in steps_text or "Fusion 360" in steps_text
    
    def test_check_fusion360_connection_consistency(self):
        """Test that check_fusion360_connection returns consistent results."""
        result1 = fusion360_mcp_server.check_fusion360_connection()
        result2 = fusion360_mcp_server.check_fusion360_connection()
        
        assert result1 == result2
    
    @patch('fusion360_mcp_server.logger')
    def test_check_fusion360_connection_logs_correctly(self, mock_logger):
        """Test that check_fusion360_connection logs correctly."""
        fusion360_mcp_server.check_fusion360_connection()
        
        # Check that logging was called (updated for new implementation)
        assert mock_logger.info.called
        call_args = [call[0][0] for call in mock_logger.info.call_args_list]
        assert any("Checking Fusion 360 connection" in arg for arg in call_args)


@pytest.mark.unit
class TestToolInputValidation:
    """Test input validation for all tools."""
    
    def test_hello_type_validation(self):
        """Test hello tool with different input types."""
        # Should handle various types gracefully
        test_inputs = [
            "string", 
            123,  # number
            True,  # boolean
            None,  # None
        ]
        
        for test_input in test_inputs:
            try:
                result = fusion360_mcp_server.hello(test_input)
                assert isinstance(result, str)
            except Exception as e:
                pytest.fail(f"hello tool failed with input {test_input}: {e}")
    
    def test_tools_return_serializable_data(self):
        """Test that all tools return JSON-serializable data."""
        tools_to_test = [
            (fusion360_mcp_server.hello, ("TestUser",)),
            (fusion360_mcp_server.get_server_info, ()),
            (fusion360_mcp_server.check_fusion360_connection, ()),
        ]
        
        for tool_func, args in tools_to_test:
            result = tool_func(*args)
            
            try:
                # Try to serialize the result
                json.dumps(result)
            except (TypeError, ValueError) as e:
                pytest.fail(f"Tool {tool_func.__name__} returned non-serializable data: {e}")


@pytest.mark.unit
class TestToolDocumentation:
    """Test that tools have proper documentation."""
    
    def test_all_tools_have_docstrings(self):
        """Test that all tool functions have docstrings."""
        tools = [
            fusion360_mcp_server.hello,
            fusion360_mcp_server.get_server_info,
            fusion360_mcp_server.check_fusion360_connection,
        ]
        
        for tool in tools:
            assert tool.__doc__ is not None, f"Tool {tool.__name__} missing docstring"
            assert len(tool.__doc__.strip()) > 0, f"Tool {tool.__name__} has empty docstring"
    
    def test_docstrings_contain_required_sections(self):
        """Test that docstrings contain required sections."""
        tools = [
            fusion360_mcp_server.hello,
            fusion360_mcp_server.get_server_info,
            fusion360_mcp_server.check_fusion360_connection,
        ]
        
        for tool in tools:
            docstring = tool.__doc__.strip()
            
            # Should have a description
            lines = docstring.split('\n')
            assert len(lines) > 0, f"Tool {tool.__name__} docstring too short"
            
            # For tools with parameters, should have Args section
            if tool == fusion360_mcp_server.hello:
                assert "Args:" in docstring, f"Tool {tool.__name__} missing Args section"
            
            # All tools should have Returns section
            assert "Returns:" in docstring, f"Tool {tool.__name__} missing Returns section"


@pytest.mark.unit
class TestToolPerformance:
    """Test performance characteristics of individual tools."""
    
    def test_tools_execute_quickly(self):
        """Test that tools execute in reasonable time."""
        import time
        
        tools_to_test = [
            (fusion360_mcp_server.hello, ("PerfTestUser",)),
            (fusion360_mcp_server.get_server_info, ()),
            (fusion360_mcp_server.check_fusion360_connection, ()),
        ]
        
        max_execution_time = 1.0  # 1 second should be plenty
        
        for tool_func, args in tools_to_test:
            start_time = time.time()
            tool_func(*args)
            end_time = time.time()
            
            execution_time = end_time - start_time
            assert execution_time < max_execution_time, \
                f"Tool {tool_func.__name__} took {execution_time:.3f}s (max: {max_execution_time}s)"
    
    def test_tools_memory_efficient(self):
        """Test that tools don't create excessive memory usage."""
        import sys
        import gc
        
        # Get initial memory references
        initial_objects = len(gc.get_objects())
        
        # Run tools multiple times
        for _ in range(100):
            fusion360_mcp_server.hello("MemTestUser")
            fusion360_mcp_server.get_server_info()
            fusion360_mcp_server.check_fusion360_connection()
        
        # Check that we haven't created excessive objects
        final_objects = len(gc.get_objects())
        object_growth = final_objects - initial_objects
        
        # Allow some growth but not excessive (increased limit due to new API modules)
        assert object_growth < 2000, f"Tool execution created {object_growth} new objects"