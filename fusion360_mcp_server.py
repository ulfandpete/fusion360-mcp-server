#!/usr/bin/env python3
"""
Fusion 360 MCP Server

A Model Context Protocol server for Autodesk Fusion 360, enabling AI assistants 
to interact with Fusion 360's CAD/CAM functionality.
"""

import logging
from typing import Any, Dict, Optional
from mcp.server.fastmcp import FastMCP
from fusion360_api import Fusion360Manager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create the MCP server
mcp = FastMCP("fusion360-mcp-server")

# Initialize Fusion 360 integration
fusion360_manager = Fusion360Manager()

@mcp.tool()
def hello(name: Optional[str] = None) -> str:
    """
    A simple hello tool to test the MCP connection.
    
    Args:
        name: Optional name to greet. Defaults to "World" if not provided.
        
    Returns:
        A greeting message.
    """
    if name is None:
        name = "World"
    
    message = f"Hello, {name}! The Fusion 360 MCP server is running and ready to help with your CAD/CAM tasks."
    logger.info(f"Hello tool called with name: {name}")
    return message

@mcp.tool()
def get_server_info() -> Dict[str, Any]:
    """
    Get information about the Fusion 360 MCP server.
    
    Returns:
        Dictionary containing server information.
    """
    info = {
        "name": "Fusion 360 MCP Server",
        "version": "2.0.0",
        "description": "Model Context Protocol server for Autodesk Fusion 360 via HTTP Bridge",
        "capabilities": [
            "HTTP bridge connectivity testing",
            "3D model creation (cubes, sketches)",
            "Design information retrieval",
            "Cross-platform support (WSL, Windows, Linux, macOS)",
            "Sketch and feature management"
        ],
        "architecture": "HTTP Bridge (no APS cloud API required)",
        "status": "operational"
    }
    logger.info("Server info requested")
    return info

@mcp.tool()
def check_fusion360_connection() -> Dict[str, Any]:
    """
    Check if Fusion 360 is accessible and running.
    
    Returns:
        Dictionary containing detailed connection status information.
    """
    logger.info("Checking Fusion 360 connection...")
    
    try:
        # Get detailed connection information
        connection_info = fusion360_manager.get_fusion360_info()
        
        # Determine overall connection status
        is_connected = connection_info["process_detected"]
        
        result = {
            "connected": is_connected,
            "process_running": connection_info["process_detected"],
            "process_id": connection_info.get("process_id"),
            "process_name": connection_info.get("process_name"),
            "install_path": connection_info.get("install_path"),
            "version": connection_info.get("version"),
            "platform": connection_info["platform"],
            "architecture": connection_info["architecture"],
            "http_endpoint_available": connection_info["http_endpoint_available"],
            "http_endpoint_port": connection_info.get("http_endpoint_port"),
            "timestamp": connection_info.get("timestamp")
        }
        
        if is_connected:
            result["message"] = "Fusion 360 is running and accessible"
            result["capabilities"] = [
                "Process detection",
                "Basic status monitoring"
            ]
            
            if connection_info["http_endpoint_available"]:
                result["capabilities"].append("HTTP endpoint communication")
                result["message"] += f" with HTTP endpoint on port {connection_info['http_endpoint_port']}"
            else:
                result["next_steps"] = [
                    "Install a Fusion 360 script/add-in with HTTP server",
                    "Configure HTTP endpoint for advanced communication",
                    "Set up OAuth credentials for cloud features"
                ]
        else:
            result["message"] = "Fusion 360 is not running"
            result["next_steps"] = [
                "Start Fusion 360 application",
                "Ensure Fusion 360 is properly installed",
                "Check system compatibility"
            ]
        
        logger.info(f"Connection check completed: {result['message']}")
        return result
        
    except Exception as e:
        logger.error(f"Error checking Fusion 360 connection: {e}")
        return {
            "connected": False,
            "message": f"Error checking connection: {str(e)}",
            "error": str(e),
            "next_steps": [
                "Check system permissions",
                "Verify psutil library installation",
                "Review error logs"
            ]
        }

@mcp.tool()
def get_fusion360_status() -> Dict[str, Any]:
    """
    Get detailed Fusion 360 application status and information.
    
    Returns:
        Dictionary containing comprehensive Fusion 360 status.
    """
    logger.info("Getting detailed Fusion 360 status...")
    
    try:
        # Check if Fusion 360 is running
        is_running = fusion360_manager.is_fusion360_running()
        
        if not is_running:
            return {
                "status": "not_running",
                "message": "Fusion 360 is not currently running",
                "running": False,
                "suggestions": [
                    "Launch Fusion 360 from the desktop or start menu",
                    "Check if Fusion 360 is installed properly",
                    "Verify system requirements are met"
                ]
            }
        
        # Get detailed information
        info = fusion360_manager.get_fusion360_info()
        connection = fusion360_manager.check_connection()
        
        status_info = {
            "status": "running",
            "message": "Fusion 360 is active and responsive",
            "running": True,
            "process_details": {
                "process_id": connection.process_id,
                "process_name": connection.process_name,
                "install_path": connection.install_path
            },
            "system_info": {
                "platform": info["platform"],
                "architecture": info["architecture"]
            },
            "connectivity": {
                "http_endpoint_available": connection.http_endpoint_available,
                "http_endpoint_port": connection.http_endpoint_port
            },
            "capabilities": []
        }
        
        # Add detected capabilities
        if connection.is_running:
            status_info["capabilities"].append("Process monitoring")
        
        if connection.http_endpoint_available:
            status_info["capabilities"].extend([
                "HTTP communication",
                "Script/Add-in integration"
            ])
        else:
            status_info["recommendations"] = [
                "Install HTTP server script for enhanced communication",
                "Configure Fusion 360 add-ins for advanced features"
            ]
        
        # Add version if available
        if info.get("version"):
            status_info["version"] = info["version"]
        
        logger.info("Fusion 360 status check completed successfully")
        return status_info
        
    except Exception as e:
        logger.error(f"Error getting Fusion 360 status: {e}")
        return {
            "status": "error",
            "message": f"Failed to get Fusion 360 status: {str(e)}",
            "running": False,
            "error": str(e)
        }


@mcp.tool()
def create_fusion360_cube(size: Optional[float] = 5.0, name: Optional[str] = "MCP_Cube") -> Dict[str, Any]:
    """
    Create a parametric cube in Fusion 360.
    
    Args:
        size: Cube size in current design units (default 5.0)
        name: Name for the cube (default "MCP_Cube")
        
    Returns:
        Dictionary containing cube creation result.
    """
    logger.info(f"Creating cube in Fusion 360: {name} (size: {size})")
    
    try:
        # Check if bridge is available
        if not fusion360_manager.is_fusion360_running():
            return {
                "success": False,
                "message": "Fusion 360 is not running",
                "error": "Fusion 360 process not detected",
                "next_steps": ["Start Fusion 360", "Install and run MCP Bridge add-in"]
            }
        
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available on expected ports",
                "next_steps": [
                    "Install the MCP Bridge add-in in Fusion 360",
                    "Restart the MCP Bridge add-in",
                    "Check that port 18080 is available"
                ]
            }
        
        # Create the cube
        result = fusion360_manager.create_cube(size or 5.0, name or "MCP_Cube")
        
        logger.info(f"Cube creation result: {result.get('status', 'unknown')}")
        return {
            "success": True,
            "message": f"Successfully created cube '{name}'",
            "result": result,
            "cube_info": {
                "name": name,
                "size": size,
                "created_via": "MCP Bridge"
            }
        }
        
    except ConnectionError as e:
        logger.error(f"Connection error creating cube: {e}")
        return {
            "success": False,
            "message": "Failed to connect to Fusion 360 bridge",
            "error": str(e),
            "next_steps": [
                "Ensure MCP Bridge add-in is running",
                "Check Fusion 360 is responsive",
                "Verify network connectivity"
            ]
        }
    except Exception as e:
        logger.error(f"Error creating cube: {e}")
        return {
            "success": False,
            "message": f"Failed to create cube: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def create_fusion360_sketch(name: Optional[str] = "MCP_Sketch", plane: Optional[str] = "xy") -> Dict[str, Any]:
    """
    Create a new sketch in Fusion 360.
    
    Args:
        name: Name for the sketch (default "MCP_Sketch")
        plane: Construction plane - 'xy', 'xz', or 'yz' (default 'xy')
        
    Returns:
        Dictionary containing sketch creation result.
    """
    logger.info(f"Creating sketch in Fusion 360: {name} on {plane} plane")
    
    try:
        # Check if bridge is available
        if not fusion360_manager.is_fusion360_running():
            return {
                "success": False,
                "message": "Fusion 360 is not running",
                "error": "Fusion 360 process not detected"
            }
        
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Create the sketch
        result = fusion360_manager.create_sketch(name or "MCP_Sketch", plane or "xy")
        
        logger.info(f"Sketch creation result: {result.get('status', 'unknown')}")
        return {
            "success": True,
            "message": f"Successfully created sketch '{name}'",
            "result": result,
            "sketch_info": {
                "name": name,
                "plane": plane,
                "created_via": "MCP Bridge"
            }
        }
        
    except Exception as e:
        logger.error(f"Error creating sketch: {e}")
        return {
            "success": False,
            "message": f"Failed to create sketch: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def get_fusion360_design_info() -> Dict[str, Any]:
    """
    Get information about the active Fusion 360 design.
    
    Returns:
        Dictionary containing design information.
    """
    logger.info("Getting Fusion 360 design information...")
    
    try:
        # Check if bridge is available
        if not fusion360_manager.is_fusion360_running():
            return {
                "success": False,
                "message": "Fusion 360 is not running",
                "design": None
            }
        
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "design": None
            }
        
        # Get design info
        design_info = fusion360_manager.get_design_info()
        
        logger.info(f"Retrieved design info for: {design_info.get('name', 'unknown')}")
        return {
            "success": True,
            "message": "Successfully retrieved design information",
            "design": design_info
        }
        
    except Exception as e:
        logger.error(f"Error getting design info: {e}")
        return {
            "success": False,
            "message": f"Failed to get design info: {str(e)}",
            "error": str(e),
            "design": None
        }

@mcp.tool()
def list_fusion360_sketches() -> Dict[str, Any]:
    """
    List all sketches in the active Fusion 360 design.
    
    Returns:
        Dictionary containing list of sketches.
    """
    logger.info("Listing Fusion 360 sketches...")
    
    try:
        # Check if bridge is available
        if not fusion360_manager.is_fusion360_running():
            return {
                "success": False,
                "message": "Fusion 360 is not running",
                "sketches": []
            }
        
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "sketches": []
            }
        
        # Get sketches
        sketches_data = fusion360_manager.list_sketches()
        
        logger.info(f"Found {sketches_data.get('count', 0)} sketches")
        return {
            "success": True,
            "message": f"Found {sketches_data.get('count', 0)} sketches",
            "sketches": sketches_data.get('sketches', []),
            "count": sketches_data.get('count', 0)
        }
        
    except Exception as e:
        logger.error(f"Error listing sketches: {e}")
        return {
            "success": False,
            "message": f"Failed to list sketches: {str(e)}",
            "error": str(e),
            "sketches": []
        }

@mcp.tool()
def list_fusion360_features() -> Dict[str, Any]:
    """
    List all features in the active Fusion 360 design.
    
    Returns:
        Dictionary containing list of features.
    """
    logger.info("Listing Fusion 360 features...")
    
    try:
        # Check if bridge is available
        if not fusion360_manager.is_fusion360_running():
            return {
                "success": False,
                "message": "Fusion 360 is not running",
                "features": []
            }
        
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "features": []
            }
        
        # Get features
        features_data = fusion360_manager.list_features()
        
        logger.info(f"Found {features_data.get('count', 0)} features")
        return {
            "success": True,
            "message": f"Found {features_data.get('count', 0)} features",
            "features": features_data.get('features', []),
            "count": features_data.get('count', 0)
        }
        
    except Exception as e:
        logger.error(f"Error listing features: {e}")
        return {
            "success": False,
            "message": f"Failed to list features: {str(e)}",
            "error": str(e),
            "features": []
        }

def main():
    """
    Main entry point for the MCP server.
    """
    logger.info("Starting Fusion 360 MCP Server...")
    
    try:
        # In a real implementation, you might want to add startup checks here
        # such as verifying Fusion 360 installation, API credentials, etc.
        logger.info("Fusion 360 MCP Server initialized successfully")
        logger.info("Server ready to accept MCP connections...")
        
        # Start the FastMCP server - this will block and wait for connections
        # Default: stdio transport (for local use)
        mcp.run()
        
        # Alternative: HTTP transport (uncomment for network access)
        # mcp.run(transport="streamable-http", host="127.0.0.1", port=8000)
        
    except Exception as e:
        logger.error(f"Failed to start Fusion 360 MCP Server: {e}")
        raise

if __name__ == "__main__":
    main()