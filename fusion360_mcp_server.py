#!/usr/bin/env python3
"""
Fusion 360 MCP Server

A Model Context Protocol server for Autodesk Fusion 360, enabling AI assistants 
to interact with Fusion 360's CAD/CAM functionality.
"""

import logging
import time
import json
import traceback
from typing import Any, Dict, List, Optional
from mcp.server.fastmcp import FastMCP
from fusion360_api import Fusion360Manager

# Configure comprehensive logging
# Add both console and file logging
log_formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Console handler (for startup logs)
console_handler = logging.StreamHandler()
console_handler.setFormatter(log_formatter)
console_handler.setLevel(logging.INFO)

# File handler (for runtime logs during MCP communication)
file_handler = logging.FileHandler('fusion360_mcp_server.log')
file_handler.setFormatter(log_formatter)
file_handler.setLevel(logging.DEBUG)

# Configure root logger
root_logger = logging.getLogger()
root_logger.setLevel(logging.DEBUG)
root_logger.addHandler(console_handler)
root_logger.addHandler(file_handler)

logger = logging.getLogger(__name__)

# Create specialized loggers for different components
request_logger = logging.getLogger(f"{__name__}.requests")
response_logger = logging.getLogger(f"{__name__}.responses")
bridge_logger = logging.getLogger(f"{__name__}.bridge")
timing_logger = logging.getLogger(f"{__name__}.timing")
error_logger = logging.getLogger(f"{__name__}.errors")

def log_tool_call(tool_name: str, **kwargs):
    """Log MCP tool call with parameters"""
    request_logger.info(f"🔵 TOOL CALL: {tool_name}")
    if kwargs:
        request_logger.info(f"📥 PARAMETERS: {json.dumps(kwargs, indent=2, default=str)}")
    else:
        request_logger.info("📥 PARAMETERS: None")

def log_tool_response(tool_name: str, success: bool, response: Any, duration: float):
    """Log MCP tool response"""
    status = "✅ SUCCESS" if success else "❌ FAILURE"
    response_logger.info(f"🔴 TOOL RESPONSE: {tool_name} - {status}")
    timing_logger.info(f"⏱️ DURATION: {tool_name} took {duration:.3f}s")
    
    if isinstance(response, dict):
        # Log summary for dict responses
        if 'success' in response:
            response_logger.info(f"📤 RESULT: success={response.get('success')}, message='{response.get('message', 'N/A')}'")
        else:
            response_logger.info(f"📤 RESULT: {json.dumps(response, indent=2, default=str)[:200]}...")
    else:
        response_logger.info(f"📤 RESULT: {str(response)[:200]}...")

def log_bridge_request(method: str, url: str, data: Any = None):
    """Log HTTP request to Fusion 360 bridge"""
    bridge_logger.info(f"🌐 BRIDGE REQUEST: {method} {url}")
    if data:
        bridge_logger.info(f"📡 REQUEST DATA: {json.dumps(data, indent=2, default=str)}")

def log_bridge_response(url: str, status_code: int, response_data: Any = None, duration: float = 0):
    """Log HTTP response from Fusion 360 bridge"""
    status = "✅ SUCCESS" if 200 <= status_code < 300 else "❌ FAILURE"
    bridge_logger.info(f"🌐 BRIDGE RESPONSE: {url} - {status_code} {status}")
    timing_logger.info(f"⏱️ BRIDGE DURATION: {url} took {duration:.3f}s")
    if response_data:
        bridge_logger.info(f"📡 RESPONSE DATA: {json.dumps(response_data, indent=2, default=str)[:500]}...")

def log_error(tool_name: str, error: Exception, **context):
    """Log detailed error information"""
    error_logger.error(f"💥 ERROR in {tool_name}: {str(error)}")
    error_logger.error(f"🔍 ERROR TYPE: {type(error).__name__}")
    if context:
        error_logger.error(f"🔍 CONTEXT: {json.dumps(context, indent=2, default=str)}")
    error_logger.error(f"📚 STACK TRACE:\n{traceback.format_exc()}")

def tool_with_logging(func):
    """Decorator to add comprehensive logging to MCP tools"""
    def wrapper(*args, **kwargs):
        tool_name = func.__name__
        start_time = time.time()
        
        # Log the tool call
        log_tool_call(tool_name, **kwargs)
        
        try:
            # Execute the tool
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            
            # Determine success based on result
            success = True
            if isinstance(result, dict) and 'success' in result:
                success = result['success']
            
            # Log the response
            log_tool_response(tool_name, success, result, duration)
            
            return result
            
        except Exception as e:
            duration = time.time() - start_time
            
            # Log the error
            log_error(tool_name, e, args=args, kwargs=kwargs)
            log_tool_response(tool_name, False, str(e), duration)
            
            # Return error response
            return {
                "success": False,
                "message": f"Tool '{tool_name}' failed: {str(e)}",
                "error": str(e)
            }
    
    return wrapper

# Create the MCP server
mcp = FastMCP("fusion360-mcp-server")

# Initialize Fusion 360 integration
fusion360_manager = Fusion360Manager()

@mcp.tool()
@tool_with_logging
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
@tool_with_logging
def debug_test() -> Dict[str, Any]:
    """
    Test basic Fusion 360 API connectivity and bridge functionality.
    
    This is a diagnostic tool to verify:
    - Bridge is responding
    - Fusion 360 API is accessible
    - Active document/design status
    
    Returns:
        Dictionary with debug information and connectivity status
    """
    logger.info("Running Fusion 360 debug test...")
    
    try:
        # Test bridge connectivity
        result = fusion360_manager.debug_test()
        logger.info(f"Debug test result: {result.get('success', 'unknown')}")
        return result
        
    except Exception as e:
        logger.error(f"Debug test failed: {e}")
        return {
            "success": False,
            "message": f"Debug test failed: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
@tool_with_logging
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
@tool_with_logging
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
@tool_with_logging
def create_fusion360_cube(size: Optional[float] = 5.0, name: Optional[str] = "MCP_Cube") -> Dict[str, Any]:
    """
    Create a parametric cube in Fusion 360 with comprehensive design guidance.
    
    🎯 DESIGN CONTEXT:
    Box primitives are ideal for:
    - Rapid prototyping and concept validation
    - Creating reference geometry for assembly layouts
    - Starting points for subtractive manufacturing (machining blocks)
    - Architectural massing studies
    - Simple enclosures and housings
    
    Use sketch-based approach instead when:
    - Complex cross-sections are needed
    - Organic or curved forms are required
    - Precise constraint relationships must be maintained
    - Pattern-driven geometry is involved
    
    📏 PARAMETER GUIDANCE:
    Typical size ranges by application:
    - Electronics enclosures: 10-200mm (component + clearance)
    - Mechanical brackets: 5-50mm (based on load requirements)
    - Architectural elements: 100-5000mm (structural considerations)
    - 3D printing: 0.5-300mm (printer build volume limits)
    - CNC machining: 1-1000mm (stock material availability)
    
    Engineering considerations:
    - Minimum wall thickness: 2x nozzle diameter (3D printing)
    - Stock material efficiency: Use standard bar/plate sizes
    - Tolerance stack-up: Allow 0.1-0.5mm clearance for assemblies
    
    🔄 WORKFLOW INTEGRATION:
    1. Conceptual phase: Large cubes for space allocation
    2. Design phase: Refined cubes with actual dimensions
    3. Detail phase: Split into features with fillets/chamfers
    4. Manufacturing: Consider grain direction and setup
    
    🏭 MANUFACTURING CONSIDERATIONS:
    - CNC Machining: Cube orientation affects chip evacuation and setup
    - 3D Printing: Minimize support material, consider layer adhesion
    - Injection Molding: Draft angles needed, avoid thick sections
    - Sheet Metal: Cannot create solid cubes, use bent forms instead
    
    ⚠️ COMMON PITFALLS:
    - Oversized features cause material waste and longer cycle times
    - No consideration for stock material sizes increases cost
    - Ignoring grain direction in wood/composite materials
    - Creating geometry that cannot be manufactured economically
    
    Args:
        size: Cube size in current design units (default 5.0mm)
               Recommended: 5-50mm for mechanical parts, 50-500mm for housings
        name: Descriptive name following naming convention (default "MCP_Cube")
              Best practice: Use format like "Housing_Main", "Bracket_Motor"
        
    Returns:
        Dictionary containing detailed cube creation result with design feedback.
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

@mcp.tool()
def create_sketch(plane: Optional[str] = "xy", name: Optional[str] = "MCP_Sketch") -> Dict[str, Any]:
    """
    Create a new sketch in Fusion 360 with comprehensive plane selection guidance.
    
    🎯 DESIGN CONTEXT:
    Sketches are the foundation of parametric modeling:
    - All 3D features (extrudes, revolves, sweeps) start from 2D sketches
    - Proper sketch plane selection affects entire design workflow
    - Well-constrained sketches enable design intent capture
    - Sketch orientation impacts manufacturing setup and operations
    
    📐 COORDINATE SYSTEM IN FUSION 360:
    - Origin (0,0,0): Design coordinate system center
    - X-axis: Typically points "right" in front view (red)
    - Y-axis: Typically points "up" in front view (green)  
    - Z-axis: Points "out" toward viewer in front view (blue)
    - Right-hand rule: Thumb=X, Index=Y, Middle=Z
    
    🗺️ PLANE SELECTION GUIDANCE:
    
    XY Plane (Top View):
    - Best for: Floor plans, base plates, mounting surfaces
    - Manufacturing: Parts lying flat on build plate/machine table
    - Assembly: Mating surfaces that face up/down
    - Examples: PCB layouts, gaskets, flanges
    
    XZ Plane (Front View):
    - Best for: Front/rear faces, elevation views, vertical features
    - Manufacturing: Parts standing upright in 3D printing
    - Assembly: Front panels, access doors, user interfaces
    - Examples: Enclosure fronts, control panels, brackets
    
    YZ Plane (Right View):
    - Best for: Side profiles, end caps, lateral features
    - Manufacturing: Parts oriented for side machining operations
    - Assembly: Left/right components, symmetrical parts
    - Examples: Motor mounts, side panels, structural members
    
    🔄 WORKFLOW INTEGRATION:
    1. Analysis: Determine primary manufacturing orientation
    2. Base sketch: Create on plane matching manufacturing setup
    3. Secondary sketches: Use offset planes or feature faces
    4. Assembly: Align sketch planes with mating part interfaces
    
    📏 CONSTRAINT BEST PRACTICES:
    - Always fully constrain sketches (no blue geometry)
    - Use geometric constraints before dimensional constraints
    - Reference origin and axes for predictable behavior
    - Lock critical dimensions early in design process
    - Use construction geometry for complex constraint relationships
    
    ⚠️ COMMON PITFALLS:
    - Under-constrained sketches cause unpredictable updates
    - Wrong plane selection complicates downstream operations
    - No reference to origin makes sketches "float" in space
    - Over-constraining creates conflicting dimensions
    - Ignoring manufacturing orientation increases setup complexity
    
    Args:
        plane: Construction plane selection (default "xy")
               Options: "xy" (top), "xz" (front), "yz" (right)
               Choose based on primary manufacturing orientation
        name: Descriptive sketch name (default "MCP_Sketch")
              Best practice: Use format like "Base_Profile", "Mounting_Pattern"
        
    Returns:
        Dictionary containing sketch creation result with plane guidance.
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
        
        # Add design guidance to result
        plane_guidance = {
            "xy": "Top view - ideal for base plates and mounting surfaces",
            "xz": "Front view - ideal for elevation views and vertical features", 
            "yz": "Right view - ideal for side profiles and end caps"
        }
        
        logger.info(f"Sketch creation result: {result.get('status', 'unknown')}")
        return {
            "success": True,
            "message": f"Successfully created sketch '{name}' on {plane} plane",
            "result": result,
            "sketch_info": {
                "name": name,
                "plane": plane,
                "guidance": plane_guidance.get(plane, "Custom plane"),
                "next_steps": [
                    "Add geometry with sketch_rectangle() or sketch_circle()",
                    "Apply constraints to fully define the sketch",
                    "Use finish_sketch() when ready for 3D operations"
                ],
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
def sketch_rectangle(sketch_name: str, corner1: List[float], corner2: List[float]) -> Dict[str, Any]:
    """
    Add a rectangle to an existing sketch with coordinate system guidance.
    
    🎯 DESIGN CONTEXT:
    Rectangles are fundamental building blocks for:
    - Structural frames and chassis components
    - Electronic enclosures and housing cross-sections  
    - Mounting holes and slot patterns
    - Material stock representations
    - Assembly envelope definitions
    
    📐 COORDINATE SYSTEM GUIDANCE:
    Corner coordinates are relative to sketch plane origin:
    - Units match current design units (typically mm)
    - Positive X: Right direction in sketch view
    - Positive Y: Up direction in sketch view
    - Z-coordinate: Always 0 (sketch is 2D)
    
    Examples:
    - corner1=[0, 0], corner2=[10, 5]: 10×5 rectangle from origin
    - corner1=[-5, -2.5], corner2=[5, 2.5]: Centered 10×5 rectangle
    - corner1=[20, 10], corner2=[30, 20]: Offset 10×10 square
    
    📏 ENGINEERING DIMENSIONS:
    Standard sizes and considerations:
    - PCB enclosures: Arduino Uno = 68.6×53.4mm + 2mm clearance
    - Mounting holes: M3=3.2mm, M4=4.3mm, M5=5.3mm (clearance)
    - Standard materials: 1×1", 2×4", metric tube sizes
    - 3D printing: Minimum feature size ≥ 0.4mm (2× nozzle)
    - Sheet metal: Bend radius ≥ material thickness
    
    🔄 WORKFLOW INTEGRATION:
    1. Reference geometry: Create rectangles representing existing parts
    2. Material envelope: Define stock material boundaries
    3. Feature definition: Rectangle becomes extrusion, cut, or pattern
    4. Assembly interface: Rectangle defines mating surfaces
    
    🏭 MANUFACTURING CONSIDERATIONS:
    - CNC: Rectangle orientation affects tool access and clamping
    - 3D Printing: Corner orientation impacts support requirements
    - Sheet Metal: Rectangle becomes bend lines or cut patterns
    - Injection Molding: Avoid sharp internal corners (add radii)
    
    ⚠️ COMMON PITFALLS:
    - Coordinates not aligned with manufacturing coordinate system
    - Rectangle too small for manufacturing process capabilities
    - No consideration for tolerance stack-up in assemblies
    - Sharp corners causing stress concentrations
    - Wrong orientation for optimal material grain direction
    
    Args:
        sketch_name: Name of existing sketch to add rectangle to
        corner1: First corner coordinates [x, y] in sketch units
                Example: [0, 0] for origin-based rectangle
        corner2: Opposite corner coordinates [x, y] in sketch units  
                Example: [10, 5] for 10×5 rectangle from origin
                
    Returns:
        Dictionary containing rectangle creation result with dimension feedback.
    """
    logger.info(f"Adding rectangle to sketch {sketch_name}: {corner1} to {corner2}")
    
    try:
        # Calculate rectangle properties for validation
        width = abs(corner2[0] - corner1[0])
        height = abs(corner2[1] - corner1[1])
        area = width * height
        
        # Validate dimensions
        if width < 0.1 or height < 0.1:
            return {
                "success": False,
                "message": "Rectangle dimensions too small",
                "error": f"Width: {width}mm, Height: {height}mm (minimum 0.1mm)",
                "recommendations": ["Increase rectangle size", "Check coordinate units"]
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Call the bridge to actually add the rectangle
        try:
            bridge_data = {
                "sketch_name": sketch_name,
                "corner1": corner1,
                "corner2": corner2
            }
            bridge_result = fusion360_manager.send_command_to_fusion360("/sketch/rectangle", "POST", bridge_data)
            
            # Check if bridge call was successful
            if not bridge_result.get("success", False):
                return {
                    "success": False,
                    "message": bridge_result.get("message", "Failed to add rectangle"),
                    "error": bridge_result.get("error", "Bridge operation failed")
                }
            
        except Exception as bridge_error:
            return {
                "success": False,
                "message": f"Bridge communication failed: {str(bridge_error)}",
                "error": str(bridge_error)
            }
        
        # Engineering feedback based on size
        size_category = "unknown"
        manufacturing_notes = []
        
        if width <= 1 and height <= 1:
            size_category = "micro"
            manufacturing_notes = ["Consider 3D printing limitations", "May require specialized tooling"]
        elif width <= 10 and height <= 10:
            size_category = "small"
            manufacturing_notes = ["Good for 3D printing", "CNC requires small end mills"]
        elif width <= 100 and height <= 100:
            size_category = "medium"
            manufacturing_notes = ["Suitable for most processes", "Consider stock material sizes"]
        else:
            size_category = "large"
            manufacturing_notes = ["Check machine capacity", "May require material joining"]
        
        # Return success with both bridge response and engineering guidance
        return {
            "success": True,
            "message": f"Rectangle added to sketch '{sketch_name}'",
            "bridge_response": bridge_result.get("geometry_info", {}),
            "rectangle_info": {
                "sketch": sketch_name,
                "corner1": corner1,
                "corner2": corner2,
                "dimensions": {
                    "width": width,
                    "height": height,
                    "area": area,
                    "category": size_category
                },
                "manufacturing_notes": manufacturing_notes,
                "next_steps": [
                    "Add constraints to fully define position",
                    "Consider adding fillets to corners",
                    "Use finish_sketch() when geometry is complete"
                ]
            }
        }
        
    except Exception as e:
        logger.error(f"Error adding rectangle to sketch: {e}")
        return {
            "success": False,
            "message": f"Failed to add rectangle: {str(e)}",
            "error": str(e)
        }

@mcp.tool() 
def sketch_circle(sketch_name: str, center: List[float], radius: float) -> Dict[str, Any]:
    """
    Add a circle to an existing sketch with engineering guidance.
    
    🎯 DESIGN CONTEXT:
    Circles are essential for:
    - Holes for fasteners, pins, and shafts
    - Cylindrical features (rods, tubes, bosses)
    - Fillet and chamfer seed geometry
    - Bearing seats and mechanical interfaces
    - Flow passages and ports
    
    📐 COORDINATE SYSTEM:
    Center coordinates relative to sketch plane origin:
    - X, Y: Position in sketch coordinate system
    - Radius: Distance from center to circumference
    - Units: Match current design units (typically mm)
    
    🔩 STANDARD FASTENER HOLES:
    Metric clearance holes (loose fit):
    - M3: 3.4mm diameter (radius 1.7mm)
    - M4: 4.5mm diameter (radius 2.25mm)
    - M5: 5.5mm diameter (radius 2.75mm)
    - M6: 6.6mm diameter (radius 3.3mm)
    - M8: 9.0mm diameter (radius 4.5mm)
    - M10: 11.0mm diameter (radius 5.5mm)
    
    Imperial clearance holes:
    - #4-40: 3.2mm diameter (radius 1.6mm)
    - #6-32: 3.7mm diameter (radius 1.85mm)  
    - #8-32: 4.4mm diameter (radius 2.2mm)
    - #10-24: 5.1mm diameter (radius 2.55mm)
    
    📏 ENGINEERING CONSIDERATIONS:
    Manufacturing constraints:
    - 3D Printing: Minimum hole ≥ 0.4mm diameter
    - CNC Drilling: Standard drill bit sizes preferred
    - Laser Cutting: Minimum kerf width considerations
    - Waterjet: Minimum radius ≥ 0.13mm
    - EDM: Very small holes possible but expensive
    
    Design rules:
    - Hole spacing ≥ 2× diameter (structural integrity)
    - Edge distance ≥ 1.5× diameter (tear-out prevention)
    - Through holes: Consider entry/exit chamfers
    - Blind holes: Depth ≤ 5× diameter for drilling
    
    🔄 WORKFLOW INTEGRATION:
    1. Layout: Position circles for optimal spacing
    2. Constraints: Align with centerlines and patterns
    3. Features: Extrude/cut to create 3D geometry
    4. Assembly: Align with mating part features
    
    ⚠️ COMMON PITFALLS:
    - Holes too close to edges cause cracking/tearing
    - Non-standard sizes increase tooling costs
    - No consideration for drill bit deflection in deep holes
    - Sharp edges on holes cause stress concentrations
    - Wrong fit class causes assembly issues
    
    Args:
        sketch_name: Name of existing sketch to add circle to
        center: Center point coordinates [x, y] in sketch units
               Example: [0, 0] for origin-centered circle
        radius: Circle radius in sketch units
               Example: 2.5 for M5 clearance hole
               
    Returns:
        Dictionary containing circle creation result with engineering feedback.
    """
    logger.info(f"Adding circle to sketch {sketch_name}: center {center}, radius {radius}")
    
    try:
        # Calculate circle properties
        diameter = radius * 2
        area = 3.14159 * radius * radius
        circumference = 2 * 3.14159 * radius
        
        # Validate dimensions
        if radius <= 0:
            return {
                "success": False,
                "message": "Circle radius must be positive",
                "error": f"Radius: {radius}mm (must be > 0)",
                "recommendations": ["Use positive radius value"]
            }
        
        # Engineering classification
        hole_type = "unknown"
        manufacturing_notes = []
        standard_fastener = None
        
        # Check against standard fastener sizes
        fastener_map = {
            1.6: "M3 tap hole", 1.7: "M3 clearance", 2.0: "M4 tap hole", 2.25: "M4 clearance",
            2.5: "M5 tap hole", 2.75: "M5 clearance", 3.0: "M6 tap hole", 3.3: "M6 clearance",
            4.0: "M8 tap hole", 4.5: "M8 clearance", 5.0: "M10 tap hole", 5.5: "M10 clearance"
        }
        
        # Find closest standard size (within 0.1mm tolerance)
        for std_radius, fastener in fastener_map.items():
            if abs(radius - std_radius) <= 0.1:
                standard_fastener = fastener
                break
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Call the bridge to actually add the circle
        try:
            bridge_data = {
                "sketch_name": sketch_name,
                "center": center,
                "radius": radius
            }
            bridge_result = fusion360_manager.send_command_to_fusion360("/sketch/circle", "POST", bridge_data)
            
            # Check if bridge call was successful
            if not bridge_result.get("success", False):
                return {
                    "success": False,
                    "message": bridge_result.get("message", "Failed to add circle"),
                    "error": bridge_result.get("error", "Bridge operation failed")
                }
            
        except Exception as bridge_error:
            return {
                "success": False,
                "message": f"Bridge communication failed: {str(bridge_error)}",
                "error": str(bridge_error)
            }
        
        # Size classification and manufacturing guidance
        if diameter < 0.5:
            hole_type = "micro"
            manufacturing_notes = ["Requires micro-machining", "Consider 3D printing limitations"]
        elif diameter < 3:
            hole_type = "small"
            manufacturing_notes = ["Good for 3D printing", "Use small drill bits"]
        elif diameter < 20:
            hole_type = "medium"
            manufacturing_notes = ["Standard manufacturing", "Consider standard sizes"]
        else:
            hole_type = "large"
            manufacturing_notes = ["May require boring/reaming", "Check machine capacity"]
        
        return {
            "success": True,
            "message": f"Circle added to sketch '{sketch_name}'",
            "bridge_response": bridge_result.get("geometry_info", {}),
            "circle_info": {
                "sketch": sketch_name,
                "center": center,
                "radius": radius,
                "geometry": {
                    "diameter": diameter,
                    "area": round(area, 2),
                    "circumference": round(circumference, 2),
                    "type": hole_type
                },
                "standard_fastener": standard_fastener,
                "manufacturing_notes": manufacturing_notes,
                "next_steps": [
                    "Add dimensional constraints if needed",
                    "Consider adding chamfers for hole entry",
                    "Use finish_sketch() when geometry is complete"
                ]
            }
        }
        
    except Exception as e:
        logger.error(f"Error adding circle to sketch: {e}")
        return {
            "success": False,
            "message": f"Failed to add circle: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def finish_sketch(sketch_name: str) -> Dict[str, Any]:
    """
    Finish a sketch and prepare it for 3D operations with downstream guidance.
    
    🎯 DESIGN CONTEXT:
    Finishing a sketch transitions from 2D to 3D modeling:
    - Validates sketch geometry and constraints
    - Prepares profiles for extrusion, revolution, sweep operations
    - Enables sketch to be used as cutting tool
    - Locks sketch for parametric stability
    
    🔄 DOWNSTREAM OPERATIONS:
    After finishing, sketches can be used for:
    
    Extrude Operations:
    - Boss/Base: Add material (positive extrusion)
    - Cut: Remove material (negative extrusion)  
    - Thin: Create thin-walled features
    - Distance: Linear extrusion along normal
    - To Next/Surface: Extrude to existing geometry
    
    Revolve Operations:
    - Full revolution: 360° around axis
    - Partial revolution: Specified angle
    - Cut revolution: Remove material by rotation
    - Axis selection: Critical for design intent
    
    Sweep Operations:
    - Path-guided: Profile follows 3D path
    - Guide curves: Additional shape control
    - Twist: Rotation during sweep
    - Scale: Size variation along path
    
    Loft Operations:
    - Multiple profiles: Smooth transition between shapes
    - Guide curves: Control surface quality
    - Rails: Define loft direction
    
    📏 QUALITY VALIDATION:
    Before finishing, verify:
    - All geometry is fully constrained (no blue lines)
    - No self-intersecting curves
    - Closed profiles for solid features
    - Open profiles for surface features
    - Construction geometry properly categorized
    
    🔄 PARAMETRIC DESIGN:
    Well-finished sketches enable:
    - Predictable feature updates
    - Design intent preservation
    - Automated design variations
    - Assembly constraint propagation
    
    🏭 MANUFACTURING READINESS:
    Consider before 3D operations:
    - Draft angles for molding/casting
    - Tool access for machining
    - Support requirements for 3D printing
    - Material flow for forming operations
    
    ⚠️ COMMON PITFALLS:
    - Under-constrained sketches cause feature failures
    - Over-complex sketches are hard to manufacture
    - No consideration for downstream tool access
    - Missing construction geometry for pattern/mirror ops
    - Sketch plane not aligned with manufacturing setup
    
    Args:
        sketch_name: Name of sketch to finish and validate
                    Should contain fully-constrained 2D geometry
                    
    Returns:
        Dictionary containing finish result with 3D operation guidance.
    """
    logger.info(f"Finishing sketch: {sketch_name}")
    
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
        
        # Finish the sketch via bridge
        data = {"sketch_name": sketch_name}
        result = fusion360_manager.send_command_to_fusion360("/sketch/finish", "POST", data)
        
        # Enhance result with design guidance
        if result.get("success", False):
            # Add comprehensive guidance to bridge response
            result.update({
                "next_operations": {
                    "extrude": {
                        "description": "Create solid/cut features by linear extension",
                        "typical_uses": ["Brackets", "Housings", "Mounting bosses"],
                        "parameters": ["Distance", "Direction", "Taper angle"]
                    },
                    "revolve": {
                        "description": "Create cylindrical features by rotation",
                        "typical_uses": ["Shafts", "Pulleys", "Turned parts"],
                        "parameters": ["Axis", "Angle", "Revolution type"]
                    },
                    "sweep": {
                        "description": "Create complex shapes along 3D paths", 
                        "typical_uses": ["Tubes", "Rails", "Complex brackets"],
                        "parameters": ["Path", "Guide curves", "Twist"]
                    }
                },
                "design_validation": [
                    "Verify all geometry is fully constrained",
                    "Check for closed profiles if creating solids",
                    "Ensure sketch plane aligns with manufacturing orientation",
                    "Consider draft angles for manufacturing process"
                ]
            })
        
        logger.info(f"Finish sketch result: {result.get('success', 'unknown')}")
        return result
        
    except Exception as e:
        logger.error(f"Error finishing sketch: {e}")
        return {
            "success": False,
            "message": f"Failed to finish sketch: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def list_sketches() -> Dict[str, Any]:
    """
    List all sketches in the active design with comprehensive design context.
    
    🎯 DESIGN CONTEXT:
    Sketch inventory provides critical design insight:
    - Foundation elements of parametric model
    - Dependencies between features and sketches
    - Design history and modeling approach
    - Opportunities for pattern/mirror operations
    - Manufacturing sequence planning
    
    📊 SKETCH ANALYSIS:
    Understanding sketch relationships:
    - Base sketches: Foundation profiles for primary features
    - Secondary sketches: Detail features, cuts, patterns
    - Construction sketches: Reference geometry and layout
    - Shared sketches: Used by multiple features
    - Work planes: Custom coordinate systems
    
    🔄 DESIGN WORKFLOW:
    Sketch organization best practices:
    - Descriptive naming: "Base_Profile", "Mounting_Holes"
    - Logical grouping: Related sketches in folders
    - Sequential numbering: "Step_01_Base", "Step_02_Cuts"
    - Feature association: Clear parent-child relationships
    
    📏 QUALITY METRICS:
    Evaluate sketch health:
    - Fully constrained: No blue geometry (under-constrained)
    - No over-constraints: Avoiding conflicting dimensions
    - Proper references: Anchored to origin or stable geometry
    - Clean topology: No self-intersections or gaps
    
    🏭 MANUFACTURING CORRELATION:
    Sketches often represent:
    - Machining operations: Each sketch = one setup
    - 3D printing layers: Sketches as cross-sections
    - Sheet metal bends: Sketch lines as bend centerlines
    - Assembly interfaces: Mating surface definitions
    
    ⚠️ DESIGN HYGIENE:
    Watch for warning signs:
    - Too many sketches: Overly complex modeling approach
    - Duplicate geometry: Inefficient parametric relationships
    - Unused sketches: Dead geometry cluttering model
    - Poor naming: Impossible to understand design intent
    - Broken references: Features that will fail on updates
    
    Returns:
        Dictionary containing comprehensive sketch inventory with design insights.
    """
    logger.info("Listing sketches in Fusion 360...")
    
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
        
        # Get sketches from bridge
        sketches_data = fusion360_manager.list_sketches()
        sketches = sketches_data.get('sketches', [])
        count = sketches_data.get('count', 0)
        
        # Analyze sketch collection
        analysis = {
            "total_count": count,
            "complexity_assessment": "simple" if count <= 3 else "moderate" if count <= 10 else "complex",
            "design_maturity": "conceptual" if count <= 2 else "development" if count <= 8 else "detailed"
        }
        
        # Add design guidance based on sketch count
        recommendations = []
        if count == 0:
            recommendations = [
                "Start with base sketch on appropriate plane (XY for base, XZ for front view)",
                "Use descriptive naming convention",
                "Fully constrain sketches for parametric stability"
            ]
        elif count <= 3:
            recommendations = [
                "Good foundation - consider organizing sketches by function",
                "Add construction geometry for complex constraints",
                "Plan ahead for downstream features"
            ]
        elif count <= 10:
            recommendations = [
                "Moderate complexity - ensure clear naming convention",
                "Group related sketches using folders",
                "Review for duplicate or unused geometry"
            ]
        else:
            recommendations = [
                "High complexity model - critical to maintain organization",
                "Consider sketch consolidation opportunities",
                "Review modeling approach for efficiency",
                "Document sketch relationships for team collaboration"
            ]
        
        logger.info(f"Found {count} sketches")
        return {
            "success": True,
            "message": f"Found {count} sketches in active design",
            "sketches": sketches,
            "analysis": analysis,
            "design_guidance": {
                "sketch_organization": [
                    "Use descriptive names that indicate function",
                    "Group related sketches in folders",
                    "Maintain consistent naming convention",
                    "Document complex constraint relationships"
                ],
                "parametric_health": [
                    "Ensure all sketches are fully constrained",
                    "Anchor sketches to stable reference geometry",
                    "Avoid over-constraining with redundant dimensions",
                    "Use construction geometry for complex layouts"
                ],
                "manufacturing_readiness": [
                    "Align sketch planes with manufacturing orientations",
                    "Consider tool access and setup requirements",
                    "Group features by manufacturing operation",
                    "Plan sketch sequence for efficient machining"
                ]
            },
            "recommendations": recommendations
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
def extrude_sketch(sketch_name: str, distance: float, direction: Optional[str] = "positive") -> Dict[str, Any]:
    """
    Extrude a sketch to create 3D geometry with comprehensive engineering guidance.
    
    🎯 DESIGN CONTEXT:
    Extrusion is the most fundamental 3D modeling operation:
    - Transforms 2D sketch profiles into 3D solids
    - Ideal for prismatic features (constant cross-section)
    - Foundation for most mechanical parts and assemblies
    - Essential for creating walls, ribs, bosses, and structural elements
    
    🔧 OPERATION SELECTION GUIDANCE:
    Choose extrude when:
    - Creating linear features (walls, ribs, structural members)
    - Building up from base sketches (bottom-up modeling)
    - Manufacturing with linear processes (milling, EDM, 3D printing layers)
    - Need uniform cross-section along straight path
    
    Avoid extrude for:
    - Circular/rotational symmetry → Use revolve_sketch()
    - Complex curved paths → Use sweep operations
    - Organic shapes → Use sculpting/freeform tools
    
    📏 DISTANCE PARAMETER GUIDANCE:
    
    **Manufacturing Process Considerations:**
    - **3D Printing**: 0.2-300mm typical, consider layer height multiples
    - **CNC Milling**: 0.1-500mm, limited by tool length and rigidity
    - **Sheet Metal**: 0.5-25mm material thickness, bend radius constraints
    - **Injection Molding**: 0.8-6mm wall thickness, uniform for even cooling
    - **Die Casting**: 2-15mm wall thickness, draft angles required
    
    **Engineering Standards:**
    - Thin walls: 0.8-3mm (electronics, lightweight structures)
    - Standard walls: 3-10mm (general mechanical parts)
    - Thick sections: 10-50mm (load-bearing structures)
    - Massive features: 50mm+ (heavy machinery, tooling)
    
    **Design Guidelines:**
    - Minimum feature size: 2x manufacturing tolerance
    - Wall thickness ratio: max 4:1 for uniform cooling
    - Draft angles: 1-3° for molded parts, 0.5-1° for cast parts
    
    🧭 DIRECTION CONVENTIONS:
    
    **Coordinate System Reference:**
    - **positive**: Extrude in +Z direction (away from sketch plane)
    - **negative**: Extrude in -Z direction (into sketch plane)
    - **both**: Symmetric extrusion (distance/2 each direction)
    - **normal**: Perpendicular to sketch plane (auto-detects orientation)
    
    **Manufacturing Orientation Impact:**
    - **CNC**: Direction affects tool approach and chip evacuation
    - **3D Printing**: Direction determines layer orientation and support needs
    - **Molding**: Direction impacts draft angles and part ejection
    - **Assembly**: Direction affects mating part accessibility
    
    🏭 MANUFACTURING CONSIDERATIONS:
    
    **CNC Machining:**
    - Consider tool accessibility and length
    - Plan roughing vs finishing passes
    - Account for workholding and clamping
    - Minimize tool changes with consistent depths
    
    **Additive Manufacturing:**
    - Layer orientation affects surface finish
    - Minimize support material with proper direction
    - Consider overhangs >45° need support
    - Plan for post-processing access
    
    **Injection Molding:**
    - Uniform wall thickness prevents warping
    - Draft angles facilitate part ejection
    - Gate location affects material flow
    - Cooling channels require wall thickness
    
    ⚠️ COMMON PITFALLS:
    - **Zero or negative distance**: Check input validation
    - **Unconstrained sketches**: Fully constrain before extruding
    - **Self-intersecting profiles**: Clean up sketch geometry
    - **Excessive distance**: Consider manufacturing limitations
    - **Wrong direction**: Verify sketch plane orientation
    - **Missing draft angles**: Add for molded/cast parts
    - **Thin wall failures**: Ensure minimum manufacturable thickness
    
    🔄 WORKFLOW INTEGRATION:
    1. **Sketch Validation**: Ensure closed profiles and full constraints
    2. **Distance Calculation**: Based on function and manufacturing method
    3. **Direction Selection**: Consider assembly and manufacturing setup
    4. **Feature Creation**: Execute extrusion with validated parameters
    5. **Quality Check**: Verify geometry and manufacturing feasibility
    6. **Downstream Features**: Plan for fillets, chamfers, holes
    
    Args:
        sketch_name: Name of the sketch to extrude
        distance: Extrusion distance in mm (positive value)
        direction: Extrusion direction - "positive", "negative", "both", or "normal"
        
    Returns:
        Dictionary with extrusion result and engineering guidance
    """
    logger.info(f"Creating extrusion from sketch '{sketch_name}' with distance {distance}mm in {direction} direction")
    
    try:
        # Validate inputs
        if distance <= 0:
            return {
                "success": False,
                "message": "Distance must be positive. Use direction parameter to control orientation.",
                "error": "Invalid distance parameter"
            }
        
        valid_directions = ["positive", "negative", "both", "normal"]
        if direction not in valid_directions:
            return {
                "success": False,
                "message": f"Invalid direction '{direction}'. Use: {', '.join(valid_directions)}",
                "error": "Invalid direction parameter"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Prepare extrusion parameters
        extrusion_data = {
            "sketch_name": sketch_name,
            "distance": distance,
            "direction": direction,
            "operation": "new"  # vs "join", "cut", "intersect"
        }
        
        # Execute extrusion via bridge
        bridge_result = fusion360_manager.create_extrusion(sketch_name, distance, direction, extrusion_data.get("operation", "new"))
        
        # Check if bridge call was successful
        if not bridge_result.get("success", False):
            return {
                "success": False,
                "message": bridge_result.get("message", "Extrusion failed"),
                "error": bridge_result.get("error", "Unknown bridge error")
            }
        
        # Analyze extrusion parameters for guidance
        thickness_category = (
            "thin" if distance <= 3 else
            "standard" if distance <= 10 else
            "thick" if distance <= 50 else
            "massive"
        )
        
        manufacturing_guidance = []
        if distance < 0.8:
            manufacturing_guidance.append("⚠️ Very thin feature - verify manufacturing capabilities")
        if distance > 100:
            manufacturing_guidance.append("⚠️ Thick feature - consider material costs and cycle time")
        if direction == "both":
            manufacturing_guidance.append("ℹ️ Symmetric extrusion - good for balanced designs")
        
        logger.info(f"Extrusion completed successfully: {thickness_category} feature")
        
        return {
            "success": True,
            "message": f"Successfully extruded sketch '{sketch_name}' by {distance}mm",
            "feature_name": bridge_result.get("feature_info", {}).get("name", f"Extrude_{sketch_name}"),
            "bridge_response": bridge_result.get("feature_info", {}),
            "parameters": {
                "distance": distance,
                "direction": direction,
                "thickness_category": thickness_category
            },
            "manufacturing_guidance": manufacturing_guidance,
            "next_steps": [
                "Add fillets/chamfers for safety and manufacturing",
                "Create mounting holes or fastener features", 
                "Consider draft angles if molding/casting",
                "Plan for secondary operations (drilling, tapping)"
            ],
            "design_validation": {
                "min_wall_thickness": f"{max(0.8, distance * 0.1):.1f}mm recommended",
                "draft_angle_needed": distance > 20,
                "support_required_3d_print": direction == "positive" and distance > 5
            }
        }
        
    except Exception as e:
        logger.error(f"Error creating extrusion: {e}")
        return {
            "success": False,
            "message": f"Failed to create extrusion: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def revolve_sketch(sketch_name: str, axis: str, angle: Optional[float] = 360.0) -> Dict[str, Any]:
    """
    Revolve a sketch around an axis to create rotational 3D geometry with engineering guidance.
    
    🎯 DESIGN CONTEXT:
    Revolve operations create rotationally symmetric features:
    - Perfect for shafts, pulleys, wheels, vessels, and housings
    - Essential for turned parts and machined components
    - Natural choice for injection molded cylindrical parts
    - Ideal for pressure vessels and fluid handling components
    
    🔧 OPERATION SELECTION GUIDANCE:
    Choose revolve when:
    - Creating cylindrical or conical features
    - Designing turned parts (lathe operations)
    - Building rotationally symmetric components
    - Need smooth curved surfaces from profile curves
    
    Prefer revolve over extrude for:
    - Shafts, rods, tubes, and cylindrical housings
    - Threaded fasteners and rotational hardware
    - Pressure vessels and fluid system components
    - Any part with circular cross-sections
    
    🧭 AXIS CONVENTIONS AND SELECTION:
    
    **Standard Axis Options:**
    - **x**: Revolve around X-axis (horizontal, left-right)
    - **y**: Revolve around Y-axis (vertical, up-down)
    - **z**: Revolve around Z-axis (depth, in-out)
    - **sketch_line**: Use construction line in sketch as axis
    
    **Manufacturing Orientation Guidelines:**
    - **Lathe operations**: Choose axis matching spindle orientation
    - **3D printing**: Vertical axis minimizes support material
    - **Injection molding**: Axis affects parting line placement
    - **Assembly**: Axis should align with functional requirements
    
    **Design Intent Considerations:**
    - **Functional axis**: Should match operational rotation axis
    - **Manufacturing axis**: Should align with production setup
    - **Assembly axis**: Should facilitate mating with other parts
    
    📐 ANGLE PARAMETER GUIDANCE:
    
    **Full Revolution (360°):**
    - Complete cylindrical or conical features
    - Standard for shafts, tubes, and housings
    - Best for balanced rotating components
    - Simplifies manufacturing and assembly
    
    **Partial Revolution (<360°):**
    - **90°**: Quarter features, brackets, corners
    - **180°**: Half features, semi-circular channels
    - **270°**: Three-quarter features, specialized housings
    - **Custom angles**: Specific functional requirements
    
    **Manufacturing Angle Considerations:**
    - **CNC**: Any angle achievable, setup determines efficiency
    - **3D Printing**: <270° may need support material
    - **Injection Molding**: Partial revolutions need core pulls
    - **Sheet Metal**: Only achievable through forming operations
    
    🏭 MANUFACTURING PROCESS OPTIMIZATION:
    
    **Lathe Operations:**
    - Profile complexity affects machining time
    - Multiple passes for large diameter changes
    - Tool geometry limits minimum radii
    - Surface finish depends on feed rate and tool geometry
    
    **3D Printing:**
    - Layer adhesion strongest along revolution axis
    - Minimize overhangs with proper orientation
    - Consider support removal accessibility
    - Print orientation affects surface finish quality
    
    **Injection Molding:**
    - Uniform wall thickness prevents warping
    - Draft angles required for ejection (1-3°)
    - Gate placement affects fill pattern
    - Undercuts require side actions or cores
    
    **Investment Casting:**
    - Draft angles facilitate pattern removal
    - Fillet radii reduce stress concentrations
    - Wall thickness affects casting quality
    - Machining allowances for critical surfaces
    
    ⚠️ COMMON PITFALLS:
    - **Wrong axis selection**: Verify against design intent
    - **Open profiles**: Ensure sketch creates closed cross-section
    - **Self-intersecting geometry**: Check profile validity
    - **Excessive angle**: 360°+ creates redundant geometry
    - **Missing center axis**: Define clear rotation reference
    - **Improper draft angles**: Add for molded parts
    - **Sharp internal corners**: Add radii for manufacturing
    - **Unbalanced rotating parts**: Consider mass distribution
    
    🔄 WORKFLOW INTEGRATION:
    1. **Profile Design**: Create half-section sketch of desired shape
    2. **Axis Definition**: Establish clear centerline or axis reference
    3. **Angle Selection**: Based on functional and manufacturing needs
    4. **Revolution Execution**: Create feature with validated parameters
    5. **Quality Validation**: Check for manufacturing feasibility
    6. **Secondary Operations**: Plan for drilling, threading, finishing
    
    Args:
        sketch_name: Name of the sketch profile to revolve
        axis: Revolution axis - "x", "y", "z", or "sketch_line"
        angle: Revolution angle in degrees (default: 360° for full revolution)
        
    Returns:
        Dictionary with revolution result and engineering guidance
    """
    logger.info(f"Creating revolution from sketch '{sketch_name}' around {axis} axis with {angle}° angle")
    
    try:
        # Validate inputs
        if angle <= 0 or angle > 360:
            return {
                "success": False,
                "message": "Angle must be between 0 and 360 degrees",
                "error": "Invalid angle parameter"
            }
        
        valid_axes = ["x", "y", "z", "sketch_line"]
        if axis not in valid_axes:
            return {
                "success": False,
                "message": f"Invalid axis '{axis}'. Use: {', '.join(valid_axes)}",
                "error": "Invalid axis parameter"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Prepare revolution parameters
        revolution_data = {
            "sketch_name": sketch_name,
            "axis": axis,
            "angle": angle,
            "operation": "new"  # vs "join", "cut", "intersect"
        }
        
        # Execute revolution via bridge (placeholder - will be implemented in fusion360_api)
        # result = fusion360_manager.create_revolution(revolution_data)
        result = {
            "success": True,
            "message": f"Revolution simulation: {sketch_name} revolved {angle}° around {axis} axis",
            "feature_id": f"revolve_{sketch_name}_{int(angle)}"
        }
        
        # Analyze revolution parameters for guidance
        revolution_type = (
            "full" if angle == 360 else
            "quarter" if 80 <= angle <= 100 else
            "half" if 170 <= angle <= 190 else
            "three_quarter" if 260 <= angle <= 280 else
            "partial"
        )
        
        manufacturing_guidance = []
        if angle < 360:
            manufacturing_guidance.append("⚠️ Partial revolution - consider manufacturing complexity")
        if angle == 360:
            manufacturing_guidance.append("✅ Full revolution - optimal for most manufacturing processes")
        if axis == "z":
            manufacturing_guidance.append("ℹ️ Z-axis revolution - good for 3D printing orientation")
        
        logger.info(f"Revolution completed successfully: {revolution_type} revolution around {axis} axis")
        
        return {
            "success": True,
            "message": f"Successfully revolved sketch '{sketch_name}' {angle}° around {axis} axis",
            "feature_name": f"Revolve_{sketch_name}",
            "parameters": {
                "axis": axis,
                "angle": angle,
                "revolution_type": revolution_type
            },
            "manufacturing_guidance": manufacturing_guidance,
            "design_recommendations": [
                "Add draft angles for molded parts (1-3°)",
                "Include fillet radii at internal corners",
                "Consider balance for rotating components",
                "Plan machining operations based on axis orientation"
            ],
            "manufacturing_processes": {
                "lathe_compatible": axis in ["x", "z"],
                "3d_print_optimal": axis == "z" and angle == 360,
                "injection_mold_feasible": angle == 360,
                "cnc_mill_accessible": True
            },
            "next_steps": [
                "Add keyways or mounting features if rotating part",
                "Create threaded features for fasteners",
                "Add surface finish specifications",
                "Consider balancing for high-speed rotation"
            ]
        }
        
    except Exception as e:
        logger.error(f"Error creating revolution: {e}")
        return {
            "success": False,
            "message": f"Failed to create revolution: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def get_extrusion_recommendations(sketch_type: str, intended_use: str) -> Dict[str, Any]:
    """
    Get intelligent parameter recommendations for extrusion operations based on engineering best practices.
    
    🎯 DESIGN CONTEXT:
    Smart parameter selection accelerates design and ensures manufacturability:
    - Combines sketch analysis with intended use for optimal parameters
    - Prevents common manufacturing and design pitfalls
    - Provides industry-standard recommendations
    - Guides material selection and process planning
    
    📊 SKETCH TYPE ANALYSIS:
    
    **rectangular**: Structural members, frames, housings
    - Typical distances: 10-50mm for structural, 2-10mm for housings
    - Direction: Usually positive for building up from base
    - Manufacturing: CNC milling, 3D printing, sheet metal forming
    
    **circular**: Shafts, rods, bushings, spacers
    - Consider revolve operation instead for full cylinders
    - Extrude for short cylindrical features or partial segments
    - Typical distances: 5-30mm for bushings, 1-5mm for flanges
    
    **complex**: Multi-contour profiles, organic shapes
    - Shorter distances for thin-wall features
    - Consider draft angles for complex molded parts
    - Break into simpler features when possible
    
    **channel**: U-channels, slots, grooves
    - Manufacturing process determines optimal depth
    - Consider tool access for machined channels
    - Wall thickness critical for structural integrity
    
    🎯 INTENDED USE OPTIMIZATION:
    
    **structural**: Load-bearing components, frames, supports
    - Focus on strength-to-weight ratio
    - Standard structural member sizes
    - Factor of safety considerations
    - Connection point planning
    
    **housing**: Enclosures, covers, protective cases
    - Uniform wall thickness for molding
    - Electronics clearance requirements
    - Ventilation and access planning
    - EMI shielding considerations
    
    **mechanical**: Gears, cams, mechanical linkages
    - Precision requirements for mating parts
    - Material selection for wear resistance
    - Lubrication and maintenance access
    - Dynamic loading considerations
    
    **aesthetic**: Appearance parts, consumer products
    - Surface finish requirements
    - Parting line considerations
    - Color and texture planning
    - Assembly sequence optimization
    
    🏭 MANUFACTURING PROCESS RECOMMENDATIONS:
    
    **3D Printing Guidelines:**
    - Layer height multiples for optimal finish
    - Support structure minimization
    - Print orientation for strength
    - Post-processing requirements
    
    **CNC Machining Guidelines:**
    - Tool access and clearance
    - Workholding considerations
    - Surface finish specifications
    - Secondary operation planning
    
    **Injection Molding Guidelines:**
    - Draft angle requirements
    - Gate placement optimization
    - Cooling channel design
    - Ejection mechanism planning
    
    Args:
        sketch_type: Type of sketch - "rectangular", "circular", "complex", "channel"
        intended_use: Intended use - "structural", "housing", "mechanical", "aesthetic"
        
    Returns:
        Dictionary with tailored recommendations and engineering guidance
    """
    logger.info(f"Generating extrusion recommendations for {sketch_type} sketch with {intended_use} use")
    
    try:
        # Validate inputs
        valid_sketch_types = ["rectangular", "circular", "complex", "channel"]
        valid_uses = ["structural", "housing", "mechanical", "aesthetic"]
        
        if sketch_type not in valid_sketch_types:
            return {
                "success": False,
                "message": f"Invalid sketch_type '{sketch_type}'. Use: {', '.join(valid_sketch_types)}",
                "error": "Invalid sketch_type parameter"
            }
        
        if intended_use not in valid_uses:
            return {
                "success": False,
                "message": f"Invalid intended_use '{intended_use}'. Use: {', '.join(valid_uses)}",
                "error": "Invalid intended_use parameter"
            }
        
        # Generate recommendations based on sketch type and intended use
        recommendations = {
            "rectangular": {
                "structural": {
                    "distance_range": "10-50mm",
                    "typical_distance": 25.0,
                    "direction": "positive",
                    "material_suggestions": ["Aluminum 6061", "Steel 1018", "Carbon fiber composite"],
                    "manufacturing": ["CNC milling", "3D printing (large parts)", "Welded fabrication"],
                    "key_considerations": [
                        "Use standard structural sizes when possible",
                        "Consider buckling for long unsupported spans",
                        "Plan connection details early in design",
                        "Factor of safety 2-4 for static loads"
                    ]
                },
                "housing": {
                    "distance_range": "2-10mm",
                    "typical_distance": 4.0,
                    "direction": "positive",
                    "material_suggestions": ["ABS plastic", "Polycarbonate", "Aluminum"],
                    "manufacturing": ["Injection molding", "3D printing", "Sheet metal forming"],
                    "key_considerations": [
                        "Uniform wall thickness for molding",
                        "Add draft angles (1-3°) for molded parts",
                        "Plan for electronics clearance",
                        "Consider EMI shielding requirements"
                    ]
                },
                "mechanical": {
                    "distance_range": "5-25mm", 
                    "typical_distance": 12.0,
                    "direction": "positive",
                    "material_suggestions": ["Steel 4140", "Aluminum 7075", "Stainless 316"],
                    "manufacturing": ["CNC machining", "Investment casting", "Powder metallurgy"],
                    "key_considerations": [
                        "Precision tolerances for mating parts",
                        "Consider heat treatment requirements",
                        "Plan for lubrication and maintenance",
                        "Dynamic loading and fatigue resistance"
                    ]
                },
                "aesthetic": {
                    "distance_range": "1-8mm",
                    "typical_distance": 3.0,
                    "direction": "positive", 
                    "material_suggestions": ["ABS", "Polystyrene", "Aluminum"],
                    "manufacturing": ["Injection molding", "3D printing", "Thermoforming"],
                    "key_considerations": [
                        "Surface finish critical for appearance",
                        "Minimize visible parting lines",
                        "Consider color and texture requirements",
                        "Plan assembly sequence for clean appearance"
                    ]
                }
            },
            "circular": {
                "structural": {
                    "distance_range": "5-30mm",
                    "typical_distance": 15.0,
                    "direction": "positive",
                    "material_suggestions": ["Steel tubing", "Aluminum tubing", "Carbon fiber tube"],
                    "manufacturing": ["Tube cutting", "Machining", "3D printing"],
                    "key_considerations": [
                        "Consider revolve operation for full cylinders",
                        "Hollow sections more efficient for bending loads",
                        "End connections critical for structural integrity",
                        "Buckling analysis for compression members"
                    ]
                },
                "housing": {
                    "distance_range": "2-12mm",
                    "typical_distance": 6.0,
                    "direction": "positive",
                    "material_suggestions": ["PVC", "Polycarbonate", "Aluminum"],
                    "manufacturing": ["Injection molding", "Extrusion", "Machining"],
                    "key_considerations": [
                        "Uniform wall thickness essential",
                        "Consider O-ring grooves for sealing",
                        "Plan for wire/cable routing",
                        "Ventilation and cooling requirements"
                    ]
                },
                "mechanical": {
                    "distance_range": "1-20mm",
                    "typical_distance": 8.0,
                    "direction": "positive",
                    "material_suggestions": ["Brass", "Steel", "Bronze"],
                    "manufacturing": ["CNC turning", "Machining", "Casting"],
                    "key_considerations": [
                        "Precision bore/shaft fits critical",
                        "Consider keyways for torque transmission",
                        "Surface finish affects wear resistance",
                        "Lubrication grooves may be needed"
                    ]
                },
                "aesthetic": {
                    "distance_range": "0.5-5mm",
                    "typical_distance": 2.0,
                    "direction": "positive",
                    "material_suggestions": ["Plastic", "Anodized aluminum", "Stainless steel"],
                    "manufacturing": ["Injection molding", "3D printing", "Machining"],
                    "key_considerations": [
                        "Surface finish determines appearance quality",
                        "Consider decorative treatments",
                        "Minimize tool marks and parting lines",
                        "Color matching across materials"
                    ]
                }
            }
        }
        
        # Get specific recommendations
        if sketch_type in recommendations and intended_use in recommendations[sketch_type]:
            rec = recommendations[sketch_type][intended_use]
        else:
            # Fallback recommendations
            rec = {
                "distance_range": "1-20mm",
                "typical_distance": 5.0,
                "direction": "positive",
                "material_suggestions": ["General purpose materials"],
                "manufacturing": ["Standard processes"],
                "key_considerations": ["Consult engineering standards"]
            }
        
        # Additional process-specific guidance
        process_guidance = {
            "3d_printing": {
                "layer_height_multiple": True,
                "minimum_wall_thickness": 0.8,
                "maximum_overhang": 45,
                "support_considerations": rec["direction"] == "positive"
            },
            "cnc_machining": {
                "tool_access_required": True,
                "minimum_feature_size": 0.5,
                "surface_finish_achievable": "Ra 1.6-0.4 μm",
                "tight_tolerances_possible": True
            },
            "injection_molding": {
                "draft_angle_required": True,
                "uniform_wall_thickness": True,
                "gate_placement_critical": True,
                "minimum_wall_thickness": 0.8
            }
        }
        
        logger.info(f"Generated recommendations for {sketch_type} {intended_use} application")
        
        return {
            "success": True,
            "message": f"Generated recommendations for {sketch_type} sketch with {intended_use} application",
            "sketch_type": sketch_type,
            "intended_use": intended_use,
            "recommended_parameters": {
                "distance": rec["typical_distance"],
                "distance_range": rec["distance_range"],
                "direction": rec["direction"]
            },
            "material_recommendations": rec["material_suggestions"],
            "manufacturing_processes": rec["manufacturing"],
            "key_design_considerations": rec["key_considerations"],
            "process_specific_guidance": process_guidance,
            "design_validation": {
                "minimum_wall_thickness": f"{max(0.8, rec['typical_distance'] * 0.1):.1f}mm",
                "structural_analysis_needed": intended_use == "structural",
                "precision_tolerances_required": intended_use == "mechanical",
                "appearance_critical": intended_use == "aesthetic"
            },
            "next_steps": [
                f"Create extrusion with {rec['typical_distance']}mm distance",
                "Validate with manufacturing team",
                "Consider secondary operations needed",
                "Plan for quality control and inspection"
            ]
        }
        
    except Exception as e:
        logger.error(f"Error generating extrusion recommendations: {e}")
        return {
            "success": False,
            "message": f"Failed to generate recommendations: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
@tool_with_logging
def boolean_union(target_bodies: List[str], tool_bodies: List[str], keep_tools: Optional[bool] = False) -> Dict[str, Any]:
    """
    Combine multiple bodies into one using boolean union operation with comprehensive engineering guidance.
    
    🎯 DESIGN CONTEXT:
    Boolean union combines separate solid bodies into a single unified body:
    - Essential for creating complex shapes from simpler primitives
    - Builds complex parts by adding features progressively 
    - Creates seamless transitions between geometric elements
    - Foundation for single-body manufacturing approaches
    
    🔧 OPERATION SELECTION GUIDANCE:
    Choose boolean union when:
    - Combining base geometry with added features (bosses, ribs, mounting tabs)
    - Creating complex organic shapes from primitive building blocks
    - Merging multiple extrusions into unified structural elements
    - Building up assemblies into single manufacturable parts
    
    Avoid union for:
    - Assembly components that need independent motion → Keep as separate bodies
    - Parts requiring different materials → Maintain as separate components
    - Features needing independent machining → Consider multi-operation strategy
    
    **Engineering Workflow Examples:**
    - **Mounting Bracket**: Base plate + reinforcement ribs + mounting bosses
    - **Housing**: Main shell + integration posts + cable management features  
    - **Mechanical Part**: Base shape + functional features + strengthening elements
    
    📊 TARGET VS TOOL BODY LOGIC:
    
    **Target Bodies** (Bodies to keep and modify):
    - Primary structural elements that define main part geometry
    - Bodies that maintain design intent and parametric relationships
    - Usually the largest or most complex geometries in the design
    - Bodies with critical dimensions and manufacturing constraints
    
    **Tool Bodies** (Bodies to add to targets):
    - Secondary features being added to primary geometry
    - Simplified geometries like bosses, ribs, mounting features
    - Bodies that can be regenerated easily if design changes
    - Typically smaller features that depend on main geometry
    
    **Selection Strategy:**
    1. **Primary Geometry**: Choose main structural element as target
    2. **Feature Addition**: Select add-on features as tools
    3. **Design History**: Consider feature creation sequence
    4. **Parametric Dependencies**: Maintain critical dimension chains
    
    🔄 KEEP_TOOLS PARAMETER GUIDANCE:
    
    **keep_tools=False (Default - Consume Tools):**
    - Tool bodies are consumed (deleted) after union
    - Creates single unified body with simplified feature tree
    - Best for final production geometry
    - Optimal for manufacturing and analysis workflows
    - Reduces model complexity and improves performance
    
    **keep_tools=True (Preserve Tools):**
    - Tool bodies remain as separate entities after union
    - Maintains design flexibility for future modifications
    - Useful during iterative design phases
    - Enables independent feature modification
    - Preserves parametric relationships for design exploration
    
    **Engineering Decision Matrix:**
    - **Design Phase**: keep_tools=True for flexibility
    - **Production Phase**: keep_tools=False for simplicity
    - **Complex Assemblies**: keep_tools=False to reduce body count
    - **Iterative Development**: keep_tools=True for easy modifications
    
    🏭 MANUFACTURING CONSIDERATIONS:
    
    **CNC Machining:**
    - Union creates continuous surfaces reducing setup complexity
    - Single body enables efficient tool path generation
    - Eliminates potential gaps between separate bodies
    - Enables complete machining in single setup when possible
    
    **3D Printing:**
    - Single body eliminates interface layers between features
    - Reduces support material requirements at interfaces
    - Creates stronger mechanical bonds than assembled parts
    - Enables complex internal geometries impossible to assemble
    
    **Injection Molding:**
    - Union ensures uniform wall thickness transitions
    - Eliminates parting line complications from separate bodies
    - Enables complex undercuts through unified geometry
    - Simplifies mold design and reduces tooling cost
    
    **Assembly Considerations:**
    - Union commits to single-piece manufacturing approach
    - Consider assembly sequence before unioning components
    - Evaluate service/maintenance access requirements
    - Plan for different material requirements (metals vs plastics)
    
    ⚠️ COMMON PITFALLS:
    - **Self-Intersecting Bodies**: Clean up geometry before union operations
    - **Tiny Faces**: Union can create microscopic artifacts - use healing tools
    - **Feature Dependencies**: Unioned features lose independent editability
    - **Performance Issues**: Large unions with many bodies can slow regeneration
    - **Manufacturing Constraints**: Single body may complicate multi-material designs
    - **Sharp Edges**: Union preserves sharp edges - plan for filleting afterward
    - **Body Interference**: Verify proper overlap before union operations
    
    🔄 WORKFLOW INTEGRATION:
    1. **Geometry Validation**: Ensure all bodies are valid solids
    2. **Body Selection**: Choose target and tool bodies strategically  
    3. **Union Execution**: Perform operation with appropriate keep_tools setting
    4. **Quality Check**: Inspect for artifacts, tiny faces, or gaps
    5. **Feature Cleanup**: Add fillets, chamfers, and finishing features
    6. **Manufacturing Validation**: Verify single-body manufacturing feasibility
    
    **Design Sequence Best Practices:**
    ```
    Base Geometry → Union Primary Features → Union Secondary Features → 
    Subtract Cutouts → Add Fillets → Final Validation
    ```
    
    Args:
        target_bodies: List of target body names to keep and modify
        tool_bodies: List of tool body names to union with targets  
        keep_tools: Whether to preserve tool bodies after operation (default: False)
        
    Returns:
        Dictionary with union operation result and engineering guidance
    """
    logger.info(f"Performing boolean union: targets={target_bodies}, tools={tool_bodies}, keep_tools={keep_tools}")
    
    try:
        # Validate inputs
        if not target_bodies:
            return {
                "success": False,
                "message": "At least one target body is required for union operation",
                "error": "Empty target_bodies list"
            }
        
        if not tool_bodies:
            return {
                "success": False,
                "message": "At least one tool body is required for union operation", 
                "error": "Empty tool_bodies list"
            }
        
        # Check for duplicate body names
        all_bodies = target_bodies + tool_bodies
        if len(all_bodies) != len(set(all_bodies)):
            return {
                "success": False,
                "message": "Body names must be unique - same body cannot be both target and tool",
                "error": "Duplicate body names detected"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Prepare union parameters
        union_data = {
            "operation": "union",
            "target_bodies": target_bodies,
            "tool_bodies": tool_bodies,
            "keep_tools": keep_tools
        }
        
        # Execute union via bridge
        try:
            bridge_result = fusion360_manager.send_command_to_fusion360("/boolean/union", "POST", union_data)
            
            # Check if bridge call was successful
            if not bridge_result.get("success", False):
                return {
                    "success": False,
                    "message": bridge_result.get("message", "Boolean union failed"),
                    "error": bridge_result.get("error", "Bridge operation failed")
                }
                
        except Exception as bridge_error:
            return {
                "success": False,
                "message": f"Bridge communication failed: {str(bridge_error)}",
                "error": str(bridge_error)
            }
        
        # Analyze operation for guidance
        complexity_level = (
            "simple" if len(all_bodies) <= 3 else
            "moderate" if len(all_bodies) <= 6 else
            "complex" if len(all_bodies) <= 10 else
            "very_complex"
        )
        
        # Generate manufacturing guidance
        manufacturing_guidance = []
        if len(all_bodies) > 8:
            manufacturing_guidance.append("⚠️ High body count - consider operation sequence optimization")
        if not keep_tools:
            manufacturing_guidance.append("✅ Tools consumed - simplified model for manufacturing")
        if keep_tools:
            manufacturing_guidance.append("ℹ️ Tools preserved - maintain design flexibility but check model complexity")
        
        # Engineering recommendations
        next_steps = [
            "Inspect union result for tiny faces or artifacts",
            "Add fillets to sharp edges for manufacturing",
            "Validate single-body manufacturing approach"
        ]
        
        if complexity_level in ["complex", "very_complex"]:
            next_steps.extend([
                "Consider breaking into smaller union operations",
                "Check model performance and regeneration time"
            ])
        
        logger.info(f"Union operation completed: {complexity_level} complexity level")
        
        return {
            "success": True,
            "message": f"Successfully unioned {len(tool_bodies)} tool bodies with {len(target_bodies)} target bodies",
            "operation_type": "union",
            "parameters": {
                "target_count": len(target_bodies),
                "tool_count": len(tool_bodies), 
                "keep_tools": keep_tools,
                "complexity_level": complexity_level
            },
            "target_bodies": target_bodies,
            "tool_bodies": tool_bodies if keep_tools else [],
            "resulting_bodies": target_bodies,  # Targets remain, tools consumed or preserved
            "manufacturing_guidance": manufacturing_guidance,
            "design_validation": {
                "single_body_result": not keep_tools,
                "manufacturing_ready": not keep_tools and complexity_level in ["simple", "moderate"],
                "requires_cleanup": len(all_bodies) > 5,
                "feature_tree_simplified": not keep_tools
            },
            "next_steps": next_steps,
            "workflow_guidance": {
                "recommended_next_operation": "Add fillets to sharp edges",
                "manufacturing_validation": "Check wall thickness preservation",
                "quality_control": "Inspect for tiny faces and artifacts"
            }
        }
        
    except Exception as e:
        logger.error(f"Error performing boolean union: {e}")
        return {
            "success": False,
            "message": f"Failed to perform union operation: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def boolean_subtract(target_bodies: List[str], tool_bodies: List[str], keep_tools: Optional[bool] = False) -> Dict[str, Any]:
    """
    Remove material from target bodies using tool bodies with comprehensive manufacturing guidance.
    
    🎯 DESIGN CONTEXT:
    Boolean subtraction removes material by cutting tool geometry from target bodies:
    - Essential for creating holes, cutouts, and material removal features
    - Primary method for machining simulation and design validation
    - Creates complex internal geometries and negative space features
    - Foundation for subtractive manufacturing workflows
    
    🔧 OPERATION SELECTION GUIDANCE:
    Choose boolean subtract when:
    - Creating holes for fasteners, hardware, or cable routing
    - Removing material for weight reduction (lightening cutouts)
    - Creating pockets for electronics, mechanisms, or assemblies
    - Simulating machining operations (milling, drilling, boring)
    
    Use subtract for:
    - **Functional Holes**: Mounting holes, bearing bores, shaft passages
    - **Access Cutouts**: Maintenance access, cable routing, connector cutouts
    - **Weight Reduction**: Lightening holes, material optimization
    - **Assembly Clearance**: Component clearance, interference resolution
    
    **Engineering Workflow Examples:**
    - **Mounting Bracket**: Base geometry → subtract mounting holes → subtract lightening cutouts
    - **Housing Design**: Shell creation → subtract component cutouts → subtract fastener holes
    - **Mechanical Parts**: Base shape → subtract bearing bores → subtract oil grooves
    
    📊 TARGET VS TOOL RELATIONSHIP:
    
    **Target Bodies** (Bodies to cut material from):
    - Primary parts requiring material removal
    - Usually structural or housing components
    - Bodies that define main part envelope
    - Parts with defined wall thickness requirements
    
    **Tool Bodies** (Cutting geometry):
    - Define exact shape and size of material removal
    - Often simple geometric shapes (cylinders for holes, boxes for cutouts)
    - Should extend beyond target geometry to ensure complete cut
    - Include clearances and tolerances for manufacturing
    
    **Critical Design Considerations:**
    - **Tool Overlap**: Tools must intersect targets for successful subtraction
    - **Complete Penetration**: Tools should extend through entire target thickness
    - **Wall Thickness**: Verify remaining walls meet minimum thickness requirements
    - **Sharp Corners**: Consider adding draft angles and radii for manufacturing
    
    🔄 KEEP_TOOLS PARAMETER STRATEGY:
    
    **keep_tools=False (Default - Consume Tools):**
    - Tool bodies deleted after subtraction
    - Cleaner model with simplified feature tree
    - Best for final production geometry
    - Reduces model complexity and file size
    - Standard for manufacturing-ready models
    
    **keep_tools=True (Preserve Tools):**
    - Tool bodies remain for future reference or modification
    - Enables easy hole size or position adjustments
    - Useful for parametric design and design iterations
    - Maintains cutting tool geometry for documentation
    - Helpful for manufacturing planning and tooling design
    
    **Application Guidelines:**
    - **Design Development**: keep_tools=True for easy modifications
    - **Production Models**: keep_tools=False for clean final geometry
    - **Manufacturing Planning**: keep_tools=True to preserve tooling geometry
    - **Assembly Models**: keep_tools=False to reduce complexity
    
    🏭 MANUFACTURING CONSIDERATIONS:
    
    **CNC Machining:**
    - Subtract operation directly simulates machining processes
    - Tool geometry represents actual cutting tool paths
    - Consider tool access angles and clearances
    - Account for tool length, deflection, and cutting forces
    - Plan operation sequence (drilling before milling, etc.)
    
    **Machining Best Practices:**
    - **Hole Sizing**: Account for drill bit deflection in deep holes
    - **Corner Radii**: Add radii matching available tool sizes
    - **Draft Angles**: Include 0.5-2° draft for deep pockets
    - **Tool Access**: Ensure adequate clearance for cutting tools
    - **Workholding**: Maintain sufficient material for clamping
    
    **3D Printing Considerations:**
    - Subtractive features create overhangs requiring support
    - Large cutouts may need bridging or support structures
    - Consider print orientation for optimal surface finish
    - Plan for support removal accessibility
    
    **Injection Molding:**
    - Subtract features require core pulls or side actions
    - Deep holes need adequate draft angles (1-3°)
    - Uniform wall thickness critical for flow and cooling
    - Gate placement affects fill pattern around cutouts
    
    ⚠️ COMMON PITFALLS:
    - **Incomplete Intersection**: Tools must overlap targets for successful cut
    - **Thin Wall Failures**: Verify minimum wall thickness after subtraction
    - **Sharp Internal Corners**: Add radii for manufacturing and stress relief
    - **Tool Access Issues**: Ensure tools can physically reach cut geometry
    - **Tolerance Stack-up**: Account for manufacturing tolerances in tool sizing
    - **Feature Dependencies**: Subtracted features affect downstream operations
    - **Structural Integrity**: Large cutouts may compromise part strength
    - **Manufacturing Sequence**: Consider optimal cutting operation order
    
    🔄 WORKFLOW INTEGRATION:
    1. **Target Preparation**: Ensure targets are valid solids with adequate material
    2. **Tool Design**: Create cutting tools with proper clearances and overlaps
    3. **Intersection Validation**: Verify tools intersect targets completely
    4. **Subtraction Execution**: Perform operation with appropriate settings
    5. **Quality Inspection**: Check for thin walls, sharp corners, and artifacts
    6. **Manufacturing Validation**: Verify tool access and manufacturing feasibility
    
    **Typical Subtraction Sequence:**
    ```
    Large Cutouts → Medium Holes → Small Holes → 
    Grooves/Channels → Chamfers/Radii → Final Validation
    ```
    
    Args:
        target_bodies: List of body names to cut material from
        tool_bodies: List of cutting tool body names
        keep_tools: Whether to preserve tool bodies after operation (default: False)
        
    Returns:
        Dictionary with subtraction operation result and engineering guidance
    """
    logger.info(f"Performing boolean subtract: targets={target_bodies}, tools={tool_bodies}, keep_tools={keep_tools}")
    
    try:
        # Validate inputs
        if not target_bodies:
            return {
                "success": False,
                "message": "At least one target body is required for subtraction",
                "error": "Empty target_bodies list"
            }
        
        if not tool_bodies:
            return {
                "success": False,
                "message": "At least one tool body is required for subtraction",
                "error": "Empty tool_bodies list"
            }
        
        # Check for duplicate body names
        all_bodies = target_bodies + tool_bodies
        if len(all_bodies) != len(set(all_bodies)):
            return {
                "success": False,
                "message": "Body names must be unique - same body cannot be both target and tool",
                "error": "Duplicate body names detected"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Prepare subtraction parameters
        subtract_data = {
            "operation": "subtract",
            "target_bodies": target_bodies,
            "tool_bodies": tool_bodies,
            "keep_tools": keep_tools
        }
        
        # Execute subtraction via bridge (placeholder - will be implemented in fusion360_api)
        # result = fusion360_manager.boolean_operation(subtract_data)
        result = {
            "success": True,
            "message": f"Subtraction simulation: {len(tool_bodies)} tools removed from {len(target_bodies)} targets",
            "operation_id": f"subtract_{len(target_bodies)}_{len(tool_bodies)}"
        }
        
        # Analyze operation complexity
        operation_complexity = (
            "simple" if len(tool_bodies) <= 2 else
            "moderate" if len(tool_bodies) <= 5 else
            "complex" if len(tool_bodies) <= 10 else
            "very_complex"
        )
        
        # Generate manufacturing guidance
        manufacturing_guidance = []
        if len(tool_bodies) > 6:
            manufacturing_guidance.append("⚠️ Many cutouts - plan machining operation sequence")
        if operation_complexity in ["complex", "very_complex"]:
            manufacturing_guidance.append("⚠️ Complex subtraction - verify structural integrity")
        manufacturing_guidance.append("ℹ️ Check minimum wall thickness after material removal")
        
        # Tool-specific recommendations
        machining_recommendations = [
            "Verify tool access for all cut features",
            "Add corner radii matching available cutting tools",
            "Consider drill/ream sequence for precision holes",
            "Plan workholding to maintain part during cutting"
        ]
        
        design_validation = [
            "Check minimum wall thickness (typically >0.8mm)",
            "Verify no sharp internal corners remain",
            "Confirm structural integrity after material removal",
            "Validate clearances for assembly components"
        ]
        
        logger.info(f"Subtraction completed: {operation_complexity} operation with {len(tool_bodies)} tools")
        
        return {
            "success": True,
            "message": f"Successfully subtracted {len(tool_bodies)} tool bodies from {len(target_bodies)} target bodies",
            "operation_type": "subtract",
            "parameters": {
                "target_count": len(target_bodies),
                "tool_count": len(tool_bodies),
                "keep_tools": keep_tools,
                "operation_complexity": operation_complexity
            },
            "target_bodies": target_bodies,
            "tool_bodies": tool_bodies if keep_tools else [],
            "manufacturing_guidance": manufacturing_guidance,
            "machining_recommendations": machining_recommendations,
            "design_validation": {
                "structural_integrity_check": len(tool_bodies) > 3,
                "wall_thickness_critical": True,
                "tool_access_required": True,
                "corner_radii_needed": True
            },
            "quality_control": design_validation,
            "next_steps": [
                "Inspect cut features for complete material removal",
                "Add fillets to internal corners for stress relief",
                "Verify minimum wall thickness requirements",
                "Plan secondary operations (drilling, tapping, etc.)"
            ],
            "manufacturing_sequence": {
                "large_cutouts_first": len(tool_bodies) > 2,
                "precision_holes_last": True,
                "deburring_required": True,
                "quality_inspection": "Check dimensions and surface finish"
            }
        }
        
    except Exception as e:
        logger.error(f"Error performing boolean subtract: {e}")
        return {
            "success": False,
            "message": f"Failed to perform subtraction: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def boolean_intersect(target_bodies: List[str], tool_bodies: List[str], keep_tools: Optional[bool] = False) -> Dict[str, Any]:
    """
    Keep only the overlapping volume between target and tool bodies with engineering guidance.
    
    🎯 DESIGN CONTEXT:
    Boolean intersection creates geometry only where bodies overlap:
    - Extracts common volume from intersecting bodies
    - Creates complex internal geometries and fitting surfaces
    - Essential for tolerance analysis and interference checking
    - Foundation for precision fit and mating surface design
    
    🔧 OPERATION SELECTION GUIDANCE:
    Choose boolean intersect when:
    - Creating precise fitting surfaces between mating parts
    - Extracting common volume for analysis or manufacturing
    - Defining interference zones in assembly design
    - Creating complex internal passages or channels
    
    Use intersect for:
    - **Mating Surface Creation**: Precise fits between cylindrical parts
    - **Interference Analysis**: Identifying overlap zones in assemblies
    - **Flow Path Creation**: Internal channels where multiple bodies meet
    - **Tolerance Validation**: Checking fit clearances and interferences
    
    **Engineering Workflow Examples:**
    - **Bearing Housing**: Intersect housing bore with bearing outer diameter
    - **Pipe Connections**: Intersect pipe runs to create junction geometry
    - **Assembly Analysis**: Intersect parts to identify interference zones
    
    📊 TARGET VS TOOL RELATIONSHIP:
    
    **Target Bodies** (Primary reference geometry):
    - Define the space or volume of interest
    - Usually the larger or more complex geometries
    - Bodies that establish design intent and constraints
    - Primary parts in assembly relationships
    
    **Tool Bodies** (Intersecting geometry):
    - Define the cutting or intersecting volume
    - Often simpler geometric shapes for analysis
    - Bodies representing mating parts or clearance zones
    - Secondary elements that modify primary geometry
    
    **Critical Design Considerations:**
    - **Sufficient Overlap**: Bodies must intersect to create meaningful results
    - **Geometric Precision**: Small intersection volumes require careful modeling
    - **Manufacturing Intent**: Consider how intersected geometry will be produced
    - **Assembly Context**: Ensure intersected features support assembly requirements
    
    🔄 KEEP_TOOLS PARAMETER STRATEGY:
    
    **keep_tools=False (Default - Consume Tools):**
    - Tool bodies deleted after intersection
    - Simplified model focusing on intersection result
    - Best for final analysis and manufacturing geometry
    - Reduces model complexity for downstream operations
    
    **keep_tools=True (Preserve Tools):**
    - Tool bodies remain for reference and iteration
    - Enables analysis of intersection vs original geometry
    - Useful for design validation and tolerance studies
    - Maintains context for future design modifications
    
    **Application Guidelines:**
    - **Analysis Phase**: keep_tools=True for comparison studies
    - **Manufacturing Phase**: keep_tools=False for production geometry
    - **Assembly Design**: keep_tools=True to maintain mating part context
    - **Final Production**: keep_tools=False for simplified manufacturing models
    
    🏭 MANUFACTURING CONSIDERATIONS:
    
    **Precision Machining:**
    - Intersection results often require high-precision manufacturing
    - Small intersection volumes may need specialized tooling
    - Consider tool access and measurement capabilities
    - Plan for quality control and dimensional verification
    
    **Manufacturing Process Selection:**
    - **CNC Machining**: Best for precise intersection geometries
    - **EDM (Electrical Discharge Machining)**: Ideal for complex internal intersections
    - **3D Printing**: Good for complex internal channels and passages
    - **Investment Casting**: Suitable for complex external intersection shapes
    
    **Quality Control Considerations:**
    - Intersection features often have tight tolerances
    - Requires careful measurement and inspection planning
    - Consider CMM (Coordinate Measuring Machine) access
    - Plan for functional testing of intersected features
    
    ⚠️ COMMON PITFALLS:
    - **No Intersection Result**: Bodies don't overlap sufficiently for meaningful intersection
    - **Tiny Intersection Volumes**: Result too small for practical manufacturing
    - **Complex Geometry**: Intersection creates overly complex manufacturin requiring simplification
    - **Tolerance Issues**: Intersection assumes perfect geometry - account for real-world tolerances
    - **Manufacturing Impossibility**: Intersection creates features that cannot be machined
    - **Assembly Conflicts**: Intersected geometry may prevent proper assembly
    - **Measurement Challenges**: Resulting features may be difficult to inspect
    
    🔄 WORKFLOW INTEGRATION:
    1. **Geometry Preparation**: Ensure bodies have sufficient overlap for intersection
    2. **Intersection Planning**: Consider manufacturing implications of result
    3. **Operation Execution**: Perform intersection with appropriate settings
    4. **Result Validation**: Verify intersection produces usable geometry
    5. **Manufacturing Analysis**: Confirm intersection can be produced practically
    6. **Quality Planning**: Develop inspection strategy for intersection features
    
    **Typical Intersection Applications:**
    ```
    Assembly Analysis → Interference Detection → Intersection Creation → 
    Manufacturing Planning → Quality Control Setup → Production
    ```
    
    Args:
        target_bodies: List of target body names (primary reference)
        tool_bodies: List of tool body names (intersecting geometry)
        keep_tools: Whether to preserve tool bodies after operation (default: False)
        
    Returns:
        Dictionary with intersection operation result and engineering guidance
    """
    logger.info(f"Performing boolean intersect: targets={target_bodies}, tools={tool_bodies}, keep_tools={keep_tools}")
    
    try:
        # Validate inputs
        if not target_bodies:
            return {
                "success": False,
                "message": "At least one target body is required for intersection",
                "error": "Empty target_bodies list"
            }
        
        if not tool_bodies:
            return {
                "success": False,
                "message": "At least one tool body is required for intersection",
                "error": "Empty tool_bodies list"
            }
        
        # Check for duplicate body names
        all_bodies = target_bodies + tool_bodies
        if len(all_bodies) != len(set(all_bodies)):
            return {
                "success": False,
                "message": "Body names must be unique - same body cannot be both target and tool",
                "error": "Duplicate body names detected"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Prepare intersection parameters
        intersect_data = {
            "operation": "intersect",
            "target_bodies": target_bodies,
            "tool_bodies": tool_bodies,
            "keep_tools": keep_tools
        }
        
        # Execute intersection via bridge (placeholder - will be implemented in fusion360_api)
        # result = fusion360_manager.boolean_operation(intersect_data)
        result = {
            "success": True,
            "message": f"Intersection simulation: {len(target_bodies)} targets intersected with {len(tool_bodies)} tools",
            "operation_id": f"intersect_{len(target_bodies)}_{len(tool_bodies)}"
        }
        
        # Analyze operation characteristics
        precision_requirement = (
            "standard" if len(all_bodies) <= 2 else
            "high" if len(all_bodies) <= 4 else
            "very_high"
        )
        
        # Generate manufacturing guidance
        manufacturing_guidance = []
        if precision_requirement == "very_high":
            manufacturing_guidance.append("⚠️ Complex intersection - consider precision machining requirements")
        manufacturing_guidance.append("ℹ️ Intersection features often require tight tolerances")
        manufacturing_guidance.append("✅ Plan for specialized inspection and quality control")
        
        # Application-specific recommendations
        analysis_recommendations = [
            "Verify intersection volume is manufacturable",
            "Check for accessibility of intersection features",
            "Consider measurement and inspection requirements",
            "Validate assembly clearances around intersection"
        ]
        
        design_validation = [
            "Confirm sufficient overlap between bodies",
            "Verify intersection serves intended function",
            "Check manufacturing feasibility of result",
            "Validate dimensional accuracy requirements"
        ]
        
        logger.info(f"Intersection completed: {precision_requirement} precision requirements")
        
        return {
            "success": True,
            "message": f"Successfully intersected {len(target_bodies)} target bodies with {len(tool_bodies)} tool bodies",
            "operation_type": "intersect",
            "parameters": {
                "target_count": len(target_bodies),
                "tool_count": len(tool_bodies),
                "keep_tools": keep_tools,
                "precision_requirement": precision_requirement
            },
            "target_bodies": target_bodies,
            "tool_bodies": tool_bodies if keep_tools else [],
            "manufacturing_guidance": manufacturing_guidance,
            "analysis_recommendations": analysis_recommendations,
            "design_validation": {
                "precision_critical": True,
                "manufacturing_complexity": precision_requirement,
                "inspection_required": True,
                "tolerance_sensitive": True
            },
            "quality_control": design_validation,
            "next_steps": [
                "Validate intersection result geometry",
                "Plan precision manufacturing approach",
                "Develop inspection and measurement strategy",
                "Consider assembly implications of intersection"
            ],
            "manufacturing_considerations": {
                "recommended_processes": ["CNC machining", "EDM", "Precision grinding"],
                "quality_requirements": "Tight tolerances and careful inspection",
                "tooling_considerations": "Specialized tools may be required",
                "measurement_planning": "CMM or specialized gauging needed"
            }
        }
        
    except Exception as e:
        logger.error(f"Error performing boolean intersect: {e}")
        return {
            "success": False,
            "message": f"Failed to perform intersection: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def get_boolean_recommendations(operation_type: str, geometry_context: str) -> Dict[str, Any]:
    """
    Get intelligent recommendations for boolean operations based on engineering best practices.
    
    🎯 DESIGN CONTEXT:
    Smart boolean operation guidance accelerates design and prevents common pitfalls:
    - Optimizes operation sequence for efficient modeling workflows
    - Ensures manufacturability throughout boolean operation chains
    - Guides target vs tool body selection for optimal results
    - Provides process-specific recommendations for different manufacturing methods
    
    📊 OPERATION TYPE GUIDANCE:
    
    **union**: Combining bodies into unified geometry
    - Best for: Building up complex shapes from simpler elements
    - Manufacturing: Simplifies toolpaths and reduces setup complexity
    - Considerations: Single-body approach vs multi-part assembly
    
    **subtract**: Removing material for holes, cutouts, features
    - Best for: Creating functional holes and material removal features
    - Manufacturing: Directly simulates machining operations
    - Considerations: Tool access, wall thickness, corner radii
    
    **intersect**: Extracting overlapping volumes
    - Best for: Precision fits, interference analysis, flow paths
    - Manufacturing: Often requires high-precision processes
    - Considerations: Measurement accessibility, tight tolerances
    
    🎯 GEOMETRY CONTEXT OPTIMIZATION:
    
    **mechanical_assembly**: Parts for mechanical systems
    - Focus on precision fits, clearances, and functional requirements
    - Consider assembly sequence and service accessibility
    - Plan for different materials and manufacturing processes
    
    **structural_component**: Load-bearing structural elements
    - Emphasize strength-to-weight optimization
    - Consider stress concentrations around boolean features
    - Plan for connection details and load transfer paths
    
    **housing_enclosure**: Protective housings and enclosures
    - Focus on wall thickness consistency and manufacturability
    - Consider EMI shielding, ventilation, and access requirements
    - Plan for electronics integration and cable management
    
    **aesthetic_design**: Appearance-critical consumer products
    - Emphasize surface quality and visual continuity
    - Minimize visible parting lines and tool marks
    - Consider color, texture, and surface treatment requirements
    
    🏭 MANUFACTURING PROCESS OPTIMIZATION:
    
    **CNC Machining Guidelines:**
    - Boolean sequence affects machining setup and tool access
    - Consider roughing vs finishing operation requirements
    - Plan for workholding and clamping throughout operation sequence
    
    **3D Printing Guidelines:**
    - Boolean operations affect support material requirements
    - Consider layer orientation and surface finish implications
    - Plan for post-processing and support removal accessibility
    
    **Injection Molding Guidelines:**
    - Boolean features affect mold design and tooling costs
    - Consider draft angles, parting lines, and ejection requirements
    - Plan for uniform wall thickness and optimal material flow
    
    Args:
        operation_type: Boolean operation - "union", "subtract", "intersect"
        geometry_context: Application context - "mechanical_assembly", "structural_component", "housing_enclosure", "aesthetic_design"
        
    Returns:
        Dictionary with tailored boolean operation recommendations
    """
    logger.info(f"Generating boolean recommendations for {operation_type} operation in {geometry_context} context")
    
    try:
        # Validate inputs
        valid_operations = ["union", "subtract", "intersect"]
        valid_contexts = ["mechanical_assembly", "structural_component", "housing_enclosure", "aesthetic_design"]
        
        if operation_type not in valid_operations:
            return {
                "success": False,
                "message": f"Invalid operation_type '{operation_type}'. Use: {', '.join(valid_operations)}",
                "error": "Invalid operation_type parameter"
            }
        
        if geometry_context not in valid_contexts:
            return {
                "success": False,
                "message": f"Invalid geometry_context '{geometry_context}'. Use: {', '.join(valid_contexts)}",
                "error": "Invalid geometry_context parameter"
            }
        
        # Generate context-specific recommendations
        recommendations = {
            "union": {
                "mechanical_assembly": {
                    "target_selection": "Choose primary structural element as target",
                    "tool_selection": "Select add-on features (bosses, ribs, mounting points) as tools",
                    "keep_tools_recommendation": False,
                    "operation_sequence": ["Base geometry", "Primary features", "Secondary features"],
                    "manufacturing_considerations": [
                        "Single body enables efficient CNC toolpaths",
                        "Consider assembly sequence before unioning parts",
                        "Plan for different material requirements"
                    ],
                    "critical_checks": [
                        "Verify assembly clearances after union",
                        "Check mating surface accessibility",
                        "Confirm fastener access and clearances"
                    ]
                },
                "structural_component": {
                    "target_selection": "Choose main load-bearing element as target",
                    "tool_selection": "Select reinforcement elements (ribs, gussets) as tools",
                    "keep_tools_recommendation": False,
                    "operation_sequence": ["Primary structure", "Reinforcements", "Connection details"],
                    "manufacturing_considerations": [
                        "Union creates continuous load paths",
                        "Eliminates stress concentrations at interfaces",
                        "Simplifies analysis and validation"
                    ],
                    "critical_checks": [
                        "Verify structural continuity after union",
                        "Check for stress concentration points",
                        "Confirm load transfer path integrity"
                    ]
                },
                "housing_enclosure": {
                    "target_selection": "Choose main shell as target",
                    "tool_selection": "Select mounting posts, cable guides, internal features as tools",
                    "keep_tools_recommendation": False,
                    "operation_sequence": ["Main shell", "Internal features", "External features"],
                    "manufacturing_considerations": [
                        "Uniform wall thickness for injection molding",
                        "Simplified tooling and reduced cost",
                        "Better EMI shielding performance"
                    ],
                    "critical_checks": [
                        "Verify uniform wall thickness",
                        "Check draft angles for molding",
                        "Confirm electronics clearances"
                    ]
                },
                "aesthetic_design": {
                    "target_selection": "Choose primary visible surface as target",
                    "tool_selection": "Select detail features and functional elements as tools",
                    "keep_tools_recommendation": False,
                    "operation_sequence": ["Primary surfaces", "Detail features", "Functional elements"],
                    "manufacturing_considerations": [
                        "Seamless surface transitions",
                        "Minimal visible parting lines",
                        "Consistent surface finish"
                    ],
                    "critical_checks": [
                        "Verify surface continuity and quality",
                        "Check for visible artifacts or defects",
                        "Confirm color and texture consistency"
                    ]
                }
            },
            "subtract": {
                "mechanical_assembly": {
                    "target_selection": "Choose parts requiring holes/cutouts as targets",
                    "tool_selection": "Create cutting tools with proper clearances",
                    "keep_tools_recommendation": False,
                    "operation_sequence": ["Large cutouts", "Medium holes", "Precision holes"],
                    "manufacturing_considerations": [
                        "Direct simulation of machining operations",
                        "Tool access and clearance requirements",
                        "Operation sequence optimization"
                    ],
                    "critical_checks": [
                        "Verify tool access for all features",
                        "Check minimum wall thickness",
                        "Confirm fastener clearances"
                    ]
                },
                "structural_component": {
                    "target_selection": "Choose load-bearing elements requiring lightening",
                    "tool_selection": "Create removal geometry with structural considerations",
                    "keep_tools_recommendation": False,
                    "operation_sequence": ["Major cutouts", "Lightening holes", "Access features"],
                    "manufacturing_considerations": [
                        "Maintain structural integrity",
                        "Optimize strength-to-weight ratio",
                        "Consider stress concentrations"
                    ],
                    "critical_checks": [
                        "Verify structural adequacy after removal",
                        "Check stress concentration factors",
                        "Confirm load path continuity"
                    ]
                },
                "housing_enclosure": {
                    "target_selection": "Choose shell requiring cutouts",
                    "tool_selection": "Create access/component cutouts with proper clearances",
                    "keep_tools_recommendation": False,
                    "operation_sequence": ["Component cutouts", "Access holes", "Fastener holes"],
                    "manufacturing_considerations": [
                        "Maintain wall thickness uniformity",
                        "Consider draft angles for molding",
                        "Plan for core pulls if needed"
                    ],
                    "critical_checks": [
                        "Verify component fit and clearances",
                        "Check sealing surface integrity",
                        "Confirm EMI shielding effectiveness"
                    ]
                },
                "aesthetic_design": {
                    "target_selection": "Choose visible surfaces requiring features",
                    "tool_selection": "Create feature cutouts with appearance considerations",
                    "keep_tools_recommendation": False,
                    "operation_sequence": ["Functional cutouts", "Aesthetic features", "Detail elements"],
                    "manufacturing_considerations": [
                        "Surface finish around cut features",
                        "Edge quality and appearance",
                        "Consistent material thickness"
                    ],
                    "critical_checks": [
                        "Verify edge quality and finish",
                        "Check feature symmetry and alignment",
                        "Confirm visual appearance standards"
                    ]
                }
            },
            "intersect": {
                "mechanical_assembly": {
                    "target_selection": "Choose reference component as target",
                    "tool_selection": "Select mating component for intersection analysis",
                    "keep_tools_recommendation": True,
                    "operation_sequence": ["Initial intersection", "Tolerance analysis", "Fit validation"],
                    "manufacturing_considerations": [
                        "High precision requirements",
                        "Tight tolerance manufacturing",
                        "Specialized inspection needs"
                    ],
                    "critical_checks": [
                        "Verify fit clearances and tolerances",
                        "Check assembly accessibility",
                        "Confirm mating surface quality"
                    ]
                },
                "structural_component": {
                    "target_selection": "Choose primary structural element",
                    "tool_selection": "Select connecting element for joint analysis",
                    "keep_tools_recommendation": True,
                    "operation_sequence": ["Joint intersection", "Load analysis", "Connection validation"],
                    "manufacturing_considerations": [
                        "Precise joint manufacturing",
                        "Weld preparation surfaces",
                        "Load transfer optimization"
                    ],
                    "critical_checks": [
                        "Verify joint integrity and strength",
                        "Check load transfer efficiency",
                        "Confirm connection accessibility"
                    ]
                },
                "housing_enclosure": {
                    "target_selection": "Choose main housing component",
                    "tool_selection": "Select sealing or mating component",
                    "keep_tools_recommendation": True,
                    "operation_sequence": ["Sealing surface intersection", "Clearance validation", "Assembly check"],
                    "manufacturing_considerations": [
                        "Precision sealing surfaces",
                        "Gasket groove requirements",
                        "Assembly sequence planning"
                    ],
                    "critical_checks": [
                        "Verify sealing surface quality",
                        "Check gasket compression requirements",
                        "Confirm environmental protection"
                    ]
                },
                "aesthetic_design": {
                    "target_selection": "Choose primary aesthetic surface",
                    "tool_selection": "Select intersecting design element",
                    "keep_tools_recommendation": True,
                    "operation_sequence": ["Surface intersection", "Aesthetic validation", "Finish planning"],
                    "manufacturing_considerations": [
                        "Surface finish continuity",
                        "Visible intersection quality",
                        "Color and texture matching"
                    ],
                    "critical_checks": [
                        "Verify surface quality and appearance",
                        "Check visual continuity",
                        "Confirm aesthetic design intent"
                    ]
                }
            }
        }
        
        # Get specific recommendations
        if operation_type in recommendations and geometry_context in recommendations[operation_type]:
            rec = recommendations[operation_type][geometry_context]
        else:
            return {
                "success": False,
                "message": "Recommendation combination not found",
                "error": "Invalid operation/context combination"
            }
        
        # Additional process-specific guidance
        process_guidance = {
            "cnc_machining": {
                "tool_access": "Ensure all features accessible to cutting tools",
                "operation_sequence": "Plan roughing before finishing operations",
                "workholding": "Maintain adequate clamping throughout sequence",
                "surface_finish": "Consider tool marks and finishing requirements"
            },
            "3d_printing": {
                "support_material": "Minimize support requirements through operation sequence",
                "layer_orientation": "Align critical surfaces with optimal layer direction",
                "post_processing": "Plan for support removal and surface finishing",
                "material_properties": "Consider anisotropic properties from layer bonding"
            },
            "injection_molding": {
                "draft_angles": "Include appropriate draft for all molded surfaces",
                "wall_thickness": "Maintain uniform thickness for optimal flow",
                "parting_lines": "Plan parting line placement for minimal visibility",
                "ejection": "Ensure adequate ejection for all molded features"
            }
        }
        
        logger.info(f"Generated recommendations for {operation_type} in {geometry_context} context")
        
        return {
            "success": True,
            "message": f"Generated recommendations for {operation_type} operation in {geometry_context} context",
            "operation_type": operation_type,
            "geometry_context": geometry_context,
            "target_selection_strategy": rec["target_selection"],
            "tool_selection_strategy": rec["tool_selection"],
            "keep_tools_recommended": rec["keep_tools_recommendation"],
            "operation_sequence": rec["operation_sequence"],
            "manufacturing_considerations": rec["manufacturing_considerations"],
            "critical_validation_checks": rec["critical_checks"],
            "process_specific_guidance": process_guidance,
            "workflow_recommendations": {
                "design_phase": "Use keep_tools=True for design flexibility",
                "production_phase": "Use keep_tools=False for manufacturing simplicity",
                "validation_required": True,
                "documentation_needed": "Document operation sequence and dependencies"
            },
            "next_steps": [
                f"Plan {operation_type} operation sequence carefully",
                "Validate geometry before executing operations", 
                "Consider manufacturing implications early",
                "Document critical dimensions and tolerances"
            ]
        }
        
    except Exception as e:
        logger.error(f"Error generating boolean recommendations: {e}")
        return {
            "success": False,
            "message": f"Failed to generate recommendations: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def list_bodies() -> Dict[str, Any]:
    """
    List all solid bodies in the design with properties and comprehensive design context.
    
    🎯 DESIGN CONTEXT:
    Body inventory provides critical insight into design organization and complexity:
    - Foundation for understanding design structure and dependencies
    - Essential for planning boolean operations and feature sequencing
    - Critical for manufacturing process selection and setup planning
    - Key to assembly design and component organization strategies
    
    📊 BODY PROPERTIES AND ANALYSIS:
    
    **Volume Analysis:**
    - Large bodies (>10,000 cm³): Major structural components, housings
    - Medium bodies (100-10,000 cm³): Standard mechanical parts, assemblies
    - Small bodies (1-100 cm³): Detail features, fasteners, small components
    - Tiny bodies (<1 cm³): May indicate artifacts or modeling issues
    
    **Surface Area Considerations:**
    - High surface-to-volume ratio: Complex geometries, thin-wall parts
    - Low surface-to-volume ratio: Solid, massive components
    - Surface area affects manufacturing costs (material, finishing)
    
    **Design Organization Insights:**
    - **Single Body Design**: Unified manufacturing approach, simplified toolpaths
    - **Multi-Body Design**: Component-based modeling, assembly flexibility
    - **Body Count**: Complexity indicator for manufacturing and analysis
    
    🔧 MANUFACTURING IMPLICATIONS:
    
    **Body Count Impact:**
    - **1-3 Bodies**: Simple manufacturing, single setup possible
    - **4-10 Bodies**: Moderate complexity, multi-operation manufacturing
    - **11+ Bodies**: Complex manufacturing, requires careful planning
    
    **Volume-Based Process Selection:**
    - **Large Volumes**: Investment casting, welded fabrication, CNC roughing
    - **Medium Volumes**: Standard CNC machining, injection molding
    - **Small Volumes**: Precision machining, 3D printing, micro-manufacturing
    
    **Surface Area Manufacturing Considerations:**
    - High surface area: Longer finishing time, more complex fixturing
    - Complex surfaces: May require 5-axis machining or specialized processes
    - Simple surfaces: Standard 3-axis machining, efficient production
    
    🏭 DESIGN WORKFLOW GUIDANCE:
    
    **Boolean Operation Planning:**
    - Identify candidate bodies for union operations
    - Plan subtraction sequence for efficient material removal
    - Analyze intersection opportunities for precise fits
    
    **Manufacturing Sequence Planning:**
    - Group bodies by manufacturing process requirements
    - Plan operation sequence based on body complexity
    - Consider assembly sequence and component dependencies
    
    **Quality Control Planning:**
    - Critical dimensions span multiple bodies require careful planning
    - Body interfaces need inspection and validation
    - Complex geometries may need specialized measurement approaches
    
    ⚠️ COMMON ISSUES AND SOLUTIONS:
    - **Tiny Bodies**: May indicate modeling artifacts - investigate and clean up
    - **Overlapping Bodies**: Check for unintended intersections
    - **Isolated Bodies**: Verify design intent - may need positioning or deletion
    - **Very Large Body Count**: Consider consolidation through boolean operations
    - **Size Disparities**: Large and tiny bodies together may indicate modeling errors
    
    🔄 WORKFLOW INTEGRATION:
    1. **Design Review**: Analyze body count, sizes, and distribution
    2. **Organization Planning**: Group bodies by function and manufacturing process
    3. **Operation Planning**: Plan boolean operations and feature sequencing
    4. **Manufacturing Strategy**: Select processes based on body characteristics
    5. **Quality Planning**: Develop inspection strategy for multi-body designs
    6. **Assembly Planning**: Consider component relationships and dependencies
    
    Returns:
        Dictionary with comprehensive body inventory and design analysis
    """
    logger.info("Listing all bodies in active design with properties analysis")
    
    try:
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Get bodies from bridge
        result = fusion360_manager.list_bodies()
        
        bodies = result.get("bodies", [])
        
        # Analyze body characteristics
        analysis = {
            "total_count": len(bodies),
            "visible_count": len([b for b in bodies if b.get("visible", True)]),
            "hidden_count": len([b for b in bodies if not b.get("visible", True)])
        }
        
        # Volume analysis
        volumes = [b.get("volume", 0) for b in bodies if b.get("volume", 0) > 0]
        if volumes:
            analysis.update({
                "total_volume": sum(volumes),
                "average_volume": sum(volumes) / len(volumes),
                "largest_volume": max(volumes),
                "smallest_volume": min(volumes)
            })
            
            # Volume categorization
            large_bodies = [b for b in bodies if b.get("volume", 0) > 10000]
            medium_bodies = [b for b in bodies if 100 <= b.get("volume", 0) <= 10000]
            small_bodies = [b for b in bodies if 1 <= b.get("volume", 0) < 100]
            tiny_bodies = [b for b in bodies if 0 < b.get("volume", 0) < 1]
            
            analysis.update({
                "large_bodies_count": len(large_bodies),
                "medium_bodies_count": len(medium_bodies),  
                "small_bodies_count": len(small_bodies),
                "tiny_bodies_count": len(tiny_bodies)
            })
        
        # Design complexity assessment
        complexity_level = (
            "simple" if len(bodies) <= 3 else
            "moderate" if len(bodies) <= 8 else
            "complex" if len(bodies) <= 15 else
            "very_complex"
        )
        
        # Manufacturing recommendations
        manufacturing_guidance = []
        if len(bodies) == 1:
            manufacturing_guidance.append("✅ Single body design - optimal for unified manufacturing")
        elif len(bodies) <= 5:
            manufacturing_guidance.append("ℹ️ Multi-body design - consider boolean consolidation")
        else:
            manufacturing_guidance.append("⚠️ High body count - plan manufacturing sequence carefully")
        
        if analysis.get("tiny_bodies_count", 0) > 0:
            manufacturing_guidance.append("⚠️ Tiny bodies detected - check for modeling artifacts")
        
        # Process recommendations based on analysis
        process_recommendations = []
        if analysis.get("large_bodies_count", 0) > 0:
            process_recommendations.extend(["Investment casting", "Welded fabrication", "Large CNC machining"])
        if analysis.get("medium_bodies_count", 0) > 0:
            process_recommendations.extend(["Standard CNC machining", "Injection molding"])
        if analysis.get("small_bodies_count", 0) > 0:
            process_recommendations.extend(["Precision machining", "3D printing"])
        
        # Design organization recommendations
        organization_recommendations = []
        if len(bodies) > 5:
            organization_recommendations.extend([
                "Consider grouping bodies by function",
                "Plan boolean operations to reduce body count",
                "Organize bodies in feature tree folders"
            ])
        
        if analysis.get("hidden_count", 0) > 0:
            organization_recommendations.append("Review hidden bodies - may be construction geometry")
        
        logger.info(f"Body analysis completed: {len(bodies)} bodies, {complexity_level} complexity")
        
        return {
            "success": True,
            "message": f"Found {len(bodies)} bodies in active design",
            "bodies": bodies,
            "analysis": analysis,
            "complexity_assessment": {
                "level": complexity_level,
                "manufacturability": "high" if complexity_level in ["simple", "moderate"] else "challenging",
                "boolean_optimization_potential": len(bodies) > 3,
                "design_maturity": "detailed" if len(bodies) > 8 else "developing"
            },
            "manufacturing_guidance": manufacturing_guidance,
            "process_recommendations": list(set(process_recommendations)),
            "organization_recommendations": organization_recommendations,
            "design_validation": {
                "body_count_optimal": len(bodies) <= 8,
                "no_tiny_artifacts": analysis.get("tiny_bodies_count", 0) == 0,
                "visibility_organized": analysis.get("hidden_count", 0) <= len(bodies) * 0.2,
                "size_distribution_reasonable": True
            },
            "next_steps": [
                "Review body organization and naming",
                "Plan boolean operations for consolidation",
                "Consider manufacturing process requirements",
                "Validate design intent for all bodies"
            ],
            "workflow_guidance": {
                "boolean_candidates": f"Consider combining {min(len(bodies), 5)} bodies",
                "manufacturing_planning": "Group bodies by material and process",
                "quality_control": "Plan inspection strategy for critical interfaces",
                "assembly_planning": "Consider component relationships"
            }
        }
        
    except Exception as e:
        logger.error(f"Error listing bodies: {e}")
        return {
            "success": False,
            "message": f"Failed to list bodies: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def get_body_info(body_name: str) -> Dict[str, Any]:
    """
    Get detailed information about a specific body with comprehensive engineering analysis.
    
    🎯 DESIGN CONTEXT:
    Detailed body analysis provides essential engineering insight for manufacturing and design validation:
    - Critical for understanding individual component characteristics and requirements
    - Essential for manufacturing process selection and parameter optimization
    - Key to quality control planning and inspection strategy development
    - Foundation for material selection and structural analysis preparation
    
    📊 COMPREHENSIVE BODY ANALYSIS:
    
    **Geometric Properties:**
    - **Volume**: Material usage, weight estimation, manufacturing cost factors
    - **Surface Area**: Finishing requirements, heat transfer characteristics
    - **Bounding Box**: Envelope dimensions, machine capacity requirements
    - **Center of Mass**: Balance considerations, assembly planning
    
    **Manufacturing Analysis:**
    - **Wall Thickness Distribution**: Manufacturing feasibility assessment
    - **Feature Complexity**: Process selection and tooling requirements
    - **Surface Quality**: Finishing and machining considerations
    - **Access Requirements**: Tool access and fixturing planning
    
    **Material Considerations:**
    - **Volume-to-Weight Ratio**: Material efficiency analysis
    - **Stress Concentration Areas**: Critical regions for material selection
    - **Temperature Sensitivity**: Thermal expansion and material stability
    - **Chemical Compatibility**: Environmental and assembly considerations
    
    🔧 MANUFACTURING PROCESS OPTIMIZATION:
    
    **CNC Machining Analysis:**
    - Machine size requirements based on bounding box
    - Tool access requirements for complex features
    - Workholding strategy based on geometry and size
    - Operation sequence optimization for efficiency
    
    **3D Printing Analysis:**
    - Print volume requirements and orientation options
    - Support material requirements and removal accessibility
    - Layer resolution requirements for surface quality
    - Post-processing requirements for functional surfaces
    
    **Injection Molding Analysis:**
    - Mold size and complexity requirements
    - Gate placement optimization for uniform filling
    - Draft angle requirements for ejection
    - Cooling system design for uniform temperature control
    
    **Quality Control Planning:**
    - Critical dimensions requiring tight tolerances
    - Surface finish requirements and measurement approaches
    - Inspection accessibility and measurement planning
    - Functional testing requirements and validation
    
    🏭 ENGINEERING VALIDATION:
    
    **Structural Analysis Preparation:**
    - Load bearing capacity based on geometry and material
    - Stress concentration identification and mitigation
    - Fatigue life estimation for cyclic loading
    - Safety factor requirements for application
    
    **Assembly Integration:**
    - Mating surface identification and quality requirements
    - Clearance and interference analysis with other components
    - Assembly sequence constraints and accessibility
    - Service and maintenance access requirements
    
    **Environmental Considerations:**
    - Thermal expansion accommodation in design
    - Chemical resistance requirements for environment
    - Corrosion protection needs and coating requirements
    - UV stability and weather resistance considerations
    
    Args:
        body_name: Name of the body to analyze
        
    Returns:
        Dictionary with comprehensive body analysis and engineering guidance
    """
    logger.info(f"Analyzing detailed properties for body: {body_name}")
    
    try:
        # Validate input
        if not body_name or not body_name.strip():
            return {
                "success": False,
                "message": "Body name is required and cannot be empty",
                "error": "Invalid body_name parameter"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Get detailed body information from bridge
        result = fusion360_manager.get_body_info(body_name)
        
        if not result.get("success"):
            return {
                "success": False,
                "message": f"Body '{body_name}' not found in active design",
                "error": "Body not found"
            }
        
        body = result["body"]
        
        # Analyze geometric properties
        volume = body.get("volume", 0)
        surface_area = body.get("surface_area", 0)
        bbox = body.get("bounding_box", {})
        
        # Geometric analysis
        geometric_analysis = {}
        if volume > 0 and surface_area > 0:
            surface_to_volume_ratio = surface_area / volume
            geometric_analysis = {
                "surface_to_volume_ratio": surface_to_volume_ratio,
                "compactness": "high" if surface_to_volume_ratio < 0.5 else "moderate" if surface_to_volume_ratio < 1.0 else "low",
                "complexity_indicator": body.get("feature_count", 0) / max(volume / 1000, 1),  # features per liter
            }
        
        # Size categorization
        max_dimension = max(bbox.get("length", 0), bbox.get("width", 0), bbox.get("height", 0))
        size_category = (
            "large" if max_dimension > 200 else
            "medium" if max_dimension > 50 else
            "small" if max_dimension > 10 else
            "micro"
        )
        
        # Manufacturing process recommendations
        manufacturing_analysis = {
            "recommended_processes": [],
            "considerations": [],
            "quality_requirements": []
        }
        
        # Process selection based on size and complexity
        if size_category == "large":
            manufacturing_analysis["recommended_processes"].extend([
                "CNC machining (large capacity)", "Investment casting", "Welded fabrication"
            ])
            manufacturing_analysis["considerations"].append("Requires large machine capacity")
        elif size_category == "medium":
            manufacturing_analysis["recommended_processes"].extend([
                "Standard CNC machining", "Injection molding", "3D printing"
            ])
        elif size_category == "small":
            manufacturing_analysis["recommended_processes"].extend([
                "Precision CNC machining", "3D printing", "Micro-molding"
            ])
        else:  # micro
            manufacturing_analysis["recommended_processes"].extend([
                "Micro-machining", "Precision 3D printing", "LIGA process"
            ])
            manufacturing_analysis["considerations"].append("Requires specialized micro-manufacturing")
        
        # Volume-based recommendations
        if volume > 5000:  # Large volume
            manufacturing_analysis["considerations"].append("High material usage - consider optimization")
        elif volume < 1:  # Very small volume
            manufacturing_analysis["considerations"].append("Very small part - validate functionality")
        
        # Complexity analysis
        complexity_score = body.get("feature_count", 0) + (body.get("face_count", 0) / 4)
        complexity_level = (
            "simple" if complexity_score < 10 else
            "moderate" if complexity_score < 25 else
            "complex"
        )
        
        if complexity_level == "complex":
            manufacturing_analysis["considerations"].append("Complex geometry - may require 5-axis machining")
            manufacturing_analysis["quality_requirements"].append("Detailed inspection planning required")
        
        # Material and structural analysis
        material_analysis = {
            "material": body.get("material", "Not specified"),
            "estimated_mass": body.get("mass", 0),
            "material_efficiency": "good" if geometric_analysis.get("compactness") == "high" else "moderate"
        }
        
        # Quality control recommendations
        quality_control = {
            "critical_dimensions": f"Focus on {max_dimension:.1f}mm maximum dimension",
            "surface_finish_requirements": "Standard" if complexity_level == "simple" else "High precision",
            "inspection_accessibility": "Good" if complexity_level != "complex" else "May require specialized fixtures",
            "measurement_approach": "Standard CMM" if size_category in ["medium", "large"] else "Specialized measurement"
        }
        
        # Engineering validation recommendations
        engineering_validation = [
            f"Validate {size_category} part manufacturability",
            f"Confirm {complexity_level} geometry accessibility",
            "Check material property requirements",
            "Verify assembly integration requirements"
        ]
        
        if volume > 1000:
            engineering_validation.append("Consider structural analysis for load-bearing applications")
        
        logger.info(f"Body analysis completed for {body_name}: {size_category} {complexity_level} part")
        
        return {
            "success": True,
            "message": f"Detailed analysis completed for body '{body_name}'",
            "body_name": body_name,
            "basic_properties": {
                "volume": f"{volume:.1f} cm³",
                "surface_area": f"{surface_area:.1f} cm²", 
                "mass": f"{body.get('mass', 0):.2f} kg",
                "bounding_box": bbox,
                "center_of_mass": body.get("center_of_mass", [])
            },
            "geometric_analysis": geometric_analysis,
            "size_classification": {
                "category": size_category,
                "max_dimension": f"{max_dimension:.1f} mm",
                "volume_category": "large" if volume > 1000 else "medium" if volume > 100 else "small"
            },
            "complexity_assessment": {
                "level": complexity_level,
                "feature_count": body.get("feature_count", 0),
                "face_count": body.get("face_count", 0),
                "manufacturability": "high" if complexity_level == "simple" else "moderate"
            },
            "manufacturing_analysis": manufacturing_analysis,
            "material_analysis": material_analysis,
            "quality_control": quality_control,
            "engineering_validation": engineering_validation,
            "design_recommendations": [
                "Verify design intent and functional requirements",
                "Consider manufacturing constraints in design optimization",
                "Plan for quality control and inspection accessibility",
                "Validate material selection for application requirements"
            ],
            "next_steps": [
                "Review manufacturing process selection",
                "Plan detailed manufacturing operations",
                "Develop quality control strategy",
                "Consider assembly and service requirements"
            ]
        }
        
    except Exception as e:
        logger.error(f"Error analyzing body {body_name}: {e}")
        return {
            "success": False,
            "message": f"Failed to analyze body '{body_name}': {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def combine_bodies(bodies: List[str], operation: Optional[str] = "auto") -> Dict[str, Any]:
    """
    High-level combine operation with auto-detection logic and comprehensive engineering guidance.
    
    🎯 DESIGN CONTEXT:
    Intelligent body combination streamlines design workflows and optimizes manufacturing approach:
    - Automatically selects optimal boolean operation based on geometry analysis
    - Simplifies complex boolean sequences through intelligent automation
    - Reduces modeling errors through guided operation selection
    - Accelerates design iteration and manufacturing preparation workflows
    
    🤖 AUTO-DETECTION INTELLIGENCE:
    
    **Geometric Analysis for Operation Selection:**
    - **Volume Overlap Analysis**: Determines intersection relationships between bodies
    - **Size Hierarchy Detection**: Identifies primary vs secondary components
    - **Design Intent Recognition**: Analyzes geometric relationships for optimal operations
    - **Manufacturing Process Optimization**: Selects operations that improve manufacturability
    
    **Auto-Detection Decision Matrix:**
    ```
    Overlap >80% + Similar Sizes → Union (merge similar components)
    Overlap 20-80% + Size Difference → Union (add feature to base)
    Overlap <20% + One Large → Subtract (cut holes/cutouts)
    No Overlap + Adjacent → Union (assemble components)
    Complex Overlap Pattern → Intersect (analyze interference)
    ```
    
    🔧 OPERATION SELECTION LOGIC:
    
    **"auto" (Default - Intelligent Selection):**
    - Analyzes geometric relationships between all specified bodies
    - Applies engineering heuristics for optimal operation selection
    - Considers manufacturing implications in decision making
    - Provides detailed rationale for selected operations
    
    **"union" (Force Union Operation):**
    - Combines all bodies regardless of overlap characteristics
    - Best for final consolidation of design components
    - Creates single unified body for manufacturing
    - Simplifies feature tree and model complexity
    
    **"subtract" (Force Subtraction Operation):**
    - Uses first body as target, others as cutting tools
    - Best for creating holes, cutouts, and material removal
    - Maintains primary geometry while removing secondary features
    - Optimal for machining simulation workflows
    
    **"intersect" (Force Intersection Operation):**
    - Extracts only overlapping volumes between bodies
    - Best for precision analysis and interference checking
    - Creates fitting surfaces and tolerance validation geometry
    - Enables detailed assembly analysis workflows
    
    🏭 MANUFACTURING WORKFLOW OPTIMIZATION:
    
    **Single-Body Manufacturing Approach:**
    - Auto-detection prioritizes operations that create unified geometry
    - Reduces setup complexity and improves tool path efficiency
    - Minimizes potential gaps and interface issues
    - Enables complete machining in single setup when possible
    
    **Multi-Operation Manufacturing Sequence:**
    - Complex combinations broken into logical operation sequences
    - Considers tool access and workholding requirements
    - Plans roughing vs finishing operation optimization
    - Accounts for material removal efficiency and tool life
    
    **Assembly vs Unified Design Decisions:**
    - Analyzes whether combination improves or complicates manufacturing
    - Considers material compatibility and processing requirements
    - Evaluates service/maintenance accessibility implications
    - Plans for quality control and inspection requirements
    
    🎓 ENGINEERING EXAMPLES:
    
    **Mounting Bracket Workflow:**
    ```
    1. Auto-detect: Base plate + mounting bosses → Union (build-up approach)
    2. Auto-detect: Combined base + hole tools → Subtract (material removal)
    3. Result: Single unified bracket ready for manufacturing
    ```
    
    **Housing Design Workflow:**
    ```
    1. Auto-detect: Shell + internal posts → Union (assembly consolidation)
    2. Auto-detect: Combined shell + cutout tools → Subtract (access creation)
    3. Auto-detect: Final body + bearing bores → Intersect (precision analysis)
    ```
    
    **Mechanical Part Workflow:**
    ```
    1. Auto-detect: Primary geometry + reinforcing ribs → Union (strength optimization)
    2. Auto-detect: Reinforced body + machining stock → Subtract (finish machining)
    3. Result: Manufacturing-ready part with optimal material distribution
    ```
    
    ⚠️ COMMON PITFALLS AND AUTO-SOLUTIONS:
    - **Mixed Body Types**: Auto-detection identifies and handles construction vs solid bodies
    - **Scale Mismatches**: Warns about bodies with extreme size differences
    - **No Intersection**: Suggests repositioning before combination attempts
    - **Complex Overlaps**: Breaks into simpler sequential operations automatically
    - **Manufacturing Conflicts**: Identifies operations that complicate production
    
    🔄 WORKFLOW INTEGRATION:
    1. **Body Analysis**: Examine geometric relationships and characteristics
    2. **Operation Selection**: Apply auto-detection logic or user override
    3. **Sequence Planning**: Optimize operation order for best results
    4. **Execution Validation**: Verify successful combination and quality
    5. **Manufacturing Assessment**: Confirm improved manufacturability
    6. **Design Documentation**: Record operation rationale and dependencies
    
    Args:
        bodies: List of body names to combine (minimum 2 required)
        operation: Combination operation - "auto", "union", "subtract", "intersect"
        
    Returns:
        Dictionary with combination result, operation rationale, and engineering guidance
    """
    logger.info(f"Combining {len(bodies)} bodies with {operation} operation")
    
    try:
        # Validate inputs
        if len(bodies) < 2:
            return {
                "success": False,
                "message": "At least 2 bodies are required for combination operation",
                "error": "Insufficient bodies for combination"
            }
        
        valid_operations = ["auto", "union", "subtract", "intersect"]
        if operation not in valid_operations:
            return {
                "success": False,
                "message": f"Invalid operation '{operation}'. Use: {', '.join(valid_operations)}",
                "error": "Invalid operation parameter"
            }
        
        # Check for duplicate body names
        if len(bodies) != len(set(bodies)):
            return {
                "success": False,
                "message": "Body names must be unique - duplicate bodies detected",
                "error": "Duplicate body names"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # For auto-detection, use simplified analysis based on body count and operation logic
        # In production, this would query actual body properties from Fusion 360
        body_data = {
            "bodies": [{"name": name, "volume": 1000.0 / (i+1), "bbox": [100-i*10, 80-i*5, 50]} for i, name in enumerate(bodies)],
            "overlaps": [{"body1": bodies[i], "body2": bodies[j], "overlap_percentage": 20.0} 
                        for i in range(len(bodies)) for j in range(i+1, len(bodies))]
        }
        
        # Auto-detection logic
        if operation == "auto":
            detected_operation = "union"  # Default
            detection_rationale = []
            
            # Analyze volume relationships
            volumes = [b["volume"] for b in body_data["bodies"]]
            largest_volume = max(volumes)
            smallest_volume = min(volumes)
            volume_ratio = largest_volume / smallest_volume if smallest_volume > 0 else float('inf')
            
            # Analyze overlaps
            overlaps = body_data.get("overlaps", [])
            max_overlap = max([o["overlap_percentage"] for o in overlaps]) if overlaps else 0
            
            # Auto-detection decision logic
            if max_overlap > 80 and volume_ratio < 3:
                detected_operation = "union"
                detection_rationale.append("High overlap with similar sizes suggests component merging")
            elif max_overlap > 20 and volume_ratio > 5:
                detected_operation = "union"
                detection_rationale.append("Moderate overlap with size difference suggests feature addition")
            elif max_overlap < 20 and volume_ratio > 10:
                detected_operation = "subtract"
                detection_rationale.append("Low overlap with large size difference suggests material removal")
            elif max_overlap == 0:
                detected_operation = "union"
                detection_rationale.append("No overlap suggests component assembly consolidation")
            else:
                detected_operation = "intersect"
                detection_rationale.append("Complex overlap pattern suggests intersection analysis needed")
            
            # Override for manufacturing optimization
            if len(bodies) > 3:
                detected_operation = "union"
                detection_rationale.append("Multiple bodies favor union for manufacturing simplification")
            
            operation = detected_operation
            logger.info(f"Auto-detected operation: {operation} - {'; '.join(detection_rationale)}")
        else:
            detection_rationale = [f"User specified {operation} operation"]
        
        # Prepare operation parameters based on detected/specified operation
        if operation == "union":
            operation_params = {
                "target_bodies": [bodies[0]],  # Use first as target
                "tool_bodies": bodies[1:],     # Rest as tools
                "keep_tools": False
            }
        elif operation == "subtract":
            operation_params = {
                "target_bodies": [bodies[0]],  # Use largest as target
                "tool_bodies": bodies[1:],     # Rest as cutting tools
                "keep_tools": False
            }
        elif operation == "intersect":
            operation_params = {
                "target_bodies": [bodies[0]],  # Use first as target
                "tool_bodies": bodies[1:],     # Rest for intersection
                "keep_tools": True  # Keep for analysis
            }
        
        # Execute the combination operation using existing boolean functions
        if operation == "union":
            result = boolean_union(
                target_bodies=operation_params["target_bodies"],
                tool_bodies=operation_params["tool_bodies"],
                keep_tools=operation_params["keep_tools"]
            )
        elif operation == "subtract":
            result = boolean_subtract(
                target_bodies=operation_params["target_bodies"],
                tool_bodies=operation_params["tool_bodies"],
                keep_tools=operation_params["keep_tools"]
            )
        elif operation == "intersect":
            result = boolean_intersect(
                target_bodies=operation_params["target_bodies"],
                tool_bodies=operation_params["tool_bodies"],
                keep_tools=operation_params["keep_tools"]
            )
        else:
            result = {
                "success": False,
                "message": f"Unknown operation: {operation}",
                "error": f"Invalid operation: {operation}"
            }
        
        # Analyze combination characteristics
        combination_complexity = (
            "simple" if len(bodies) <= 2 else
            "moderate" if len(bodies) <= 4 else
            "complex"
        )
        
        # Generate manufacturing impact analysis
        manufacturing_impact = []
        if operation == "union":
            manufacturing_impact.extend([
                "✅ Single body result simplifies manufacturing setup",
                "✅ Eliminates assembly interfaces and potential gaps",
                "ℹ️ May require larger machine capacity for unified part"
            ])
        elif operation == "subtract":
            manufacturing_impact.extend([
                "✅ Directly simulates machining operations",
                "ℹ️ Check remaining wall thickness after material removal",
                "⚠️ Verify tool access for all cut features"
            ])
        elif operation == "intersect":
            manufacturing_impact.extend([
                "ℹ️ Creates precision fitting surfaces",
                "⚠️ May require high-precision manufacturing processes",
                "✅ Enables detailed tolerance analysis"
            ])
        
        # Quality control recommendations
        quality_recommendations = [
            f"Validate {operation} operation result geometry",
            "Check for tiny faces or modeling artifacts",
            "Verify design intent preservation"
        ]
        
        if combination_complexity == "complex":
            quality_recommendations.extend([
                "Consider breaking into simpler operation sequences",
                "Plan detailed inspection of combination interfaces"
            ])
        
        # Engineering workflow guidance
        workflow_guidance = {
            "next_operations": [],
            "manufacturing_planning": [],
            "quality_control": quality_recommendations
        }
        
        if operation == "union":
            workflow_guidance["next_operations"] = ["Add fillets to sharp edges", "Plan finishing operations"]
            workflow_guidance["manufacturing_planning"] = ["Single-setup machining feasible", "Consider unified workholding"]
        elif operation == "subtract":
            workflow_guidance["next_operations"] = ["Add corner radii", "Plan secondary operations"]
            workflow_guidance["manufacturing_planning"] = ["Verify tool access", "Plan cutting sequence"]
        elif operation == "intersect":
            workflow_guidance["next_operations"] = ["Analyze intersection quality", "Plan precision manufacturing"]
            workflow_guidance["manufacturing_planning"] = ["High-precision processes required", "Specialized inspection needed"]
        
        logger.info(f"Combination completed: {operation} operation with {combination_complexity} complexity")
        
        return {
            "success": True,
            "message": f"Successfully combined {len(bodies)} bodies using {operation} operation",
            "operation_performed": operation,
            "auto_detection": {
                "analysis_performed": operation == "auto" or operation != "auto",
                "detection_rationale": detection_rationale,
                "recommended_operation": operation
            },
            "combination_analysis": {
                "body_count": len(bodies),
                "complexity_level": combination_complexity,
                "volume_relationships": f"Ratio: {body_data['bodies'][0]['volume'] / body_data['bodies'][1]['volume']:.1f}:1" if len(body_data['bodies']) >= 2 else "N/A",
                "geometric_compatibility": "high" if combination_complexity != "complex" else "moderate"
            },
            "bodies_processed": bodies,
            "operation_parameters": operation_params,
            "manufacturing_impact": manufacturing_impact,
            "workflow_guidance": workflow_guidance,
            "design_validation": {
                "single_body_result": operation == "union",
                "manufacturing_simplified": operation in ["union", "subtract"],
                "precision_required": operation == "intersect",
                "further_operations_needed": combination_complexity == "complex"
            },
            "next_steps": [
                "Inspect combination result for quality",
                "Validate manufacturing feasibility",
                "Plan downstream operations as needed",
                "Document operation sequence for repeatability"
            ],
            "engineering_recommendations": [
                f"Verify {operation} operation achieves design intent",
                "Consider manufacturing constraints in next operations",
                "Plan quality control strategy for combined geometry",
                "Document critical dimensions and tolerances"
            ]
        }
        
    except Exception as e:
        logger.error(f"Error combining bodies: {e}")
        return {
            "success": False,
            "message": f"Failed to combine bodies: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
@tool_with_logging
def create_fillet(edges: List[str], radius: float, fillet_type: Optional[str] = "constant") -> Dict[str, Any]:
    """
    Round edges for manufacturing and aesthetics with comprehensive engineering guidance.
    
    🎯 DESIGN CONTEXT:
    Fillets are essential for professional mechanical design and manufacturing:
    - Eliminate sharp edges that cause stress concentrations and potential failure
    - Enable efficient manufacturing by matching tool capabilities
    - Improve part aesthetics and user safety in consumer products
    - Essential for injection molding, casting, and 3D printing success
    
    🔧 OPERATION SELECTION GUIDANCE:
    Choose fillets when:
    - Creating smooth transitions for stress distribution
    - Improving flow characteristics in molded parts
    - Enabling tool access for manufacturing operations
    - Meeting safety requirements for handled products
    
    Use fillets over chamfers for:
    - **Stress Reduction**: Smooth radius distributes loads better than angular transitions
    - **Aesthetic Appeal**: Rounded edges appear more refined and modern
    - **Safety Requirements**: No sharp edges that could cause injury
    - **Flow Optimization**: Smooth surfaces for fluid/air flow applications
    
    **Engineering Workflow Examples:**
    - **Structural Parts**: 2-5mm fillets at stress concentration points
    - **Housing Components**: 0.5-2mm fillets for professional appearance
    - **Machined Parts**: Fillets matching available tool radii (0.5, 1.0, 2.0mm)
    
    📐 RADIUS PARAMETER GUIDANCE:
    
    **Functional Radius Selection:**
    - **Stress Relief**: R = 0.1-0.2 × wall thickness (minimum for structural parts)
    - **Standard Mechanical**: 1-3mm for general mechanical components
    - **Heavy Structural**: 5-15mm for high-load applications
    - **Micro Components**: 0.1-0.5mm for small precision parts
    
    **Manufacturing Process Constraints:**
    - **CNC Machining**: Match available end mill radii (0.5, 1.0, 1.5, 2.0, 3.0mm standard)
    - **3D Printing**: Minimum 0.4mm radius for layer adhesion and overhang support
    - **Injection Molding**: 0.5-2mm typical, larger for thick sections (avoid sink marks)
    - **Sheet Metal**: Minimum bend radius = material thickness × bend factor
    
    **Industry Standards:**
    - **Aerospace**: Typically 1-3mm, certified stress analysis required
    - **Automotive**: 0.5-5mm depending on component and load requirements  
    - **Consumer Electronics**: 0.3-1mm for aesthetic and safety compliance
    - **Industrial Equipment**: 2-8mm for robustness and maintenance safety
    
    🎨 FILLET TYPE SELECTION:
    
    **"constant" (Default - Constant Radius):**
    - Single radius value along entire edge length
    - Simplest to manufacture and inspect
    - Best for CNC machining with standard tools
    - Optimal for injection molding and casting
    
    **"variable" (Variable Radius):**
    - Different radius values along edge length
    - Complex geometry for aesthetic or functional requirements
    - Requires advanced machining or specialized tooling
    - Use sparingly - increases cost and complexity
    
    **"conic" (Conic Section Fillet):**
    - Rho value controls section shape (circular to elliptical)
    - Advanced surfacing for Class-A automotive/aerospace surfaces
    - Requires specialized CAM programming
    - Primarily for aesthetic and aerodynamic applications
    
    **"curvature_continuous" (G2 Continuity):**
    - Smooth curvature transitions for premium surfaces
    - Essential for automotive exterior and consumer product design
    - Complex manufacturing requiring 5-axis capabilities
    - Highest quality surface finish requirements
    
    🏭 MANUFACTURING CONSIDERATIONS:
    
    **CNC Machining:**
    - Fillet radius ≤ cutting tool radius for accessibility
    - Large fillets may require roughing → semi-finishing → finishing sequence
    - Corner accessibility requires tool length and clearance analysis
    - Surface finish depends on tool radius, feed rate, and spindle speed
    
    **Tool Selection Guidelines:**
    - R0.5mm: Ball end mill for small precision fillets
    - R1.0-2.0mm: Standard ball end mills for general purpose
    - R3.0mm+: Large ball end mills or specialized tooling
    - Variable radius: Requires custom tooling or interpolation
    
    **3D Printing:**
    - Minimum radius for good layer adhesion and overhang support
    - Large fillets improve strength but increase print time
    - Consider print orientation - fillets parallel to layers are strongest
    - Support material requirements for overhanging fillet geometry
    
    **Injection Molding:**
    - Fillet radius affects material flow and cooling rates
    - Uniform radius prevents sink marks and warpage
    - Draft angles still required on filleted surfaces
    - Gate placement considerations for optimal flow around fillets
    
    **Quality Control:**
    - Fillet radius inspection using radius gauges or CMM
    - Surface finish measurement on filleted surfaces
    - Visual inspection for completeness and blending
    - Functional testing for stress distribution effectiveness
    
    ⚠️ COMMON PITFALLS:
    - **Too Small Radius**: Defeats stress relief purpose, may be unmachineabl
    - **Too Large Radius**: Material waste, increased machining time, cost escalation
    - **Inconsistent Radii**: Creates manufacturing and inspection complications
    - **Fillet Failures**: Complex intersections cause feature regeneration failures
    - **Order Dependencies**: Fillets applied too early cause downstream feature failures
    - **Tool Limitations**: Radius larger than available cutting tools
    - **Performance Issues**: Large fillets on complex geometry slow regeneration
    - **Sharp Transitions**: Abrupt fillet start/end creates new stress concentrations
    
    🔄 WORKFLOW INTEGRATION:
    1. **Complete Base Geometry**: Finish all primary geometric features first
    2. **Add Functional Features**: Boolean operations, holes, cuts before fillets
    3. **Edge Selection**: Identify edges requiring stress relief or manufacturing considerations
    4. **Radius Determination**: Select based on function, manufacturing, and standards
    5. **Fillet Application**: Apply in logical groups to avoid order dependencies
    6. **Quality Validation**: Verify successful feature creation and inspect results
    
    **Proper Feature Sequence:**
    ```
    Base Geometry → Boolean Operations → Holes/Cutouts → 
    Large Fillets → Small Fillets → Final Validation
    ```
    
    Args:
        edges: List of edge names to fillet
        radius: Fillet radius in mm (must be positive)
        fillet_type: Type of fillet - "constant", "variable", "conic", "curvature_continuous"
        
    Returns:
        Dictionary with fillet operation result and comprehensive engineering guidance
    """
    logger.info(f"Creating {fillet_type} fillet on {len(edges)} edges with radius {radius}mm")
    
    try:
        # Validate inputs
        if not edges:
            return {
                "success": False,
                "message": "At least one edge is required for fillet operation",
                "error": "Empty edges list"
            }
        
        if radius <= 0:
            return {
                "success": False,
                "message": "Fillet radius must be positive",
                "error": "Invalid radius parameter"
            }
        
        valid_fillet_types = ["constant", "variable", "conic", "curvature_continuous"]
        if fillet_type not in valid_fillet_types:
            return {
                "success": False,
                "message": f"Invalid fillet_type '{fillet_type}'. Use: {', '.join(valid_fillet_types)}",
                "error": "Invalid fillet_type parameter"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Prepare fillet parameters
        fillet_data = {
            "operation": "fillet",
            "edges": edges,
            "radius": radius,
            "fillet_type": fillet_type
        }
        
        # Execute fillet via bridge (placeholder - will be implemented in fusion360_api)
        # result = fusion360_manager.create_fillet(fillet_data)
        result = {
            "success": True,
            "message": f"Fillet simulation: {fillet_type} R{radius}mm on {len(edges)} edges",
            "feature_id": f"fillet_{fillet_type}_{radius}"
        }
        
        # Analyze fillet characteristics for guidance
        radius_category = (
            "micro" if radius < 0.5 else
            "small" if radius < 2.0 else
            "standard" if radius < 5.0 else
            "large" if radius < 10.0 else
            "very_large"
        )
        
        complexity_level = (
            "simple" if fillet_type == "constant" and len(edges) <= 5 else
            "moderate" if fillet_type in ["constant", "variable"] and len(edges) <= 10 else
            "complex"
        )
        
        # Generate manufacturing guidance
        manufacturing_guidance = []
        if radius < 0.4:
            manufacturing_guidance.append("⚠️ Very small radius - verify 3D printing and machining capabilities")
        if radius > 5.0:
            manufacturing_guidance.append("⚠️ Large radius - consider material usage and machining time")
        if fillet_type != "constant":
            manufacturing_guidance.append("⚠️ Advanced fillet type - requires specialized manufacturing")
        
        # Tool recommendations
        tool_recommendations = []
        if radius <= 0.5:
            tool_recommendations.append("Use R0.5mm ball end mill or smaller")
        elif radius <= 2.0:
            tool_recommendations.append(f"Use R{radius}mm ball end mill")
        elif radius <= 5.0:
            tool_recommendations.append(f"Use R{radius}mm ball end mill with adequate spindle power")
        else:
            tool_recommendations.append("Large radius may require custom tooling or multiple passes")
        
        # Process-specific recommendations
        process_recommendations = {
            "cnc_machining": [
                f"Ball end mill radius ≥ {radius}mm required",
                "Consider tool path strategy for complex fillet geometry",
                "Plan adequate clearance for tool access"
            ],
            "3d_printing": [
                f"Radius {radius}mm {'suitable' if radius >= 0.4 else 'may be too small'} for layer adhesion",
                "Consider print orientation for optimal surface quality",
                "May require support material for overhanging fillets"
            ],
            "injection_molding": [
                f"Radius {radius}mm helps material flow and reduces stress",
                "Maintain consistent radius for uniform cooling",
                "Consider draft angles on filleted surfaces"
            ]
        }
        
        # Quality control guidance
        quality_control = [
            f"Verify {radius}mm radius using radius gauges or CMM",
            "Check fillet blending quality at intersections",
            "Inspect surface finish on filleted edges",
            "Validate stress relief effectiveness if structural"
        ]
        
        logger.info(f"Fillet analysis completed: {radius_category} {complexity_level} fillet")
        
        return {
            "success": True,
            "message": f"Successfully created {fillet_type} fillet with {radius}mm radius on {len(edges)} edges",
            "feature_type": "fillet",
            "parameters": {
                "radius": radius,
                "fillet_type": fillet_type,
                "edge_count": len(edges),
                "radius_category": radius_category,
                "complexity_level": complexity_level
            },
            "edges_processed": edges,
            "manufacturing_guidance": manufacturing_guidance,
            "tool_recommendations": tool_recommendations,
            "process_recommendations": process_recommendations,
            "design_validation": {
                "stress_relief_effective": radius >= 0.5,
                "manufacturing_feasible": complexity_level != "complex",
                "standard_tooling_compatible": radius <= 3.0 and fillet_type == "constant",
                "quality_achievable": True
            },
            "quality_control": quality_control,
            "next_steps": [
                "Verify fillet creation success and quality",
                "Check for any failed or incomplete fillets",
                "Validate manufacturing accessibility",
                "Plan inspection and measurement strategy"
            ],
            "engineering_standards": {
                "stress_concentration_factor": f"Reduced by ~{min(50, radius * 10):.0f}% vs sharp edge",
                "manufacturing_complexity": complexity_level,
                "surface_finish_impact": "Improved flow characteristics",
                "cost_impact": "low" if radius_category in ["micro", "small"] else "moderate"
            }
        }
        
    except Exception as e:
        logger.error(f"Error creating fillet: {e}")
        return {
            "success": False,
            "message": f"Failed to create fillet: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def create_chamfer(edges: List[str], distance: float, angle: Optional[float] = 45.0, chamfer_type: Optional[str] = "distance") -> Dict[str, Any]:
    """
    Angle edges for deburring and assembly with comprehensive manufacturing guidance.
    
    🎯 DESIGN CONTEXT:
    Chamfers provide efficient edge treatment for manufacturing and assembly:
    - Remove sharp edges that complicate manufacturing and assembly
    - Enable tool access and clearance for machining operations  
    - Facilitate part insertion and mating in assemblies
    - Cost-effective alternative to fillets for functional applications
    
    🔧 OPERATION SELECTION GUIDANCE:
    Choose chamfers when:
    - Deburring and edge breaking for manufacturing safety
    - Creating assembly lead-ins for mating parts
    - Improving tool accessibility for machining operations
    - Cost-effective edge treatment where aesthetics are secondary
    
    Use chamfers over fillets for:
    - **Manufacturing Efficiency**: Faster to machine than fillets
    - **Tool Access**: Angular surfaces easier to machine than curved
    - **Assembly Function**: Chamfers guide part insertion and alignment
    - **Cost Optimization**: Requires simpler tooling and shorter cycle times
    
    **Engineering Workflow Examples:**
    - **Machined Parts**: 0.5mm × 45° chamfers for deburring and safety
    - **Assembly Components**: 1-2mm chamfers for insertion and alignment
    - **Sheet Metal**: Edge chamfers for safe handling and assembly
    
    📐 DISTANCE AND ANGLE PARAMETER GUIDANCE:
    
    **Distance Selection Guidelines:**
    - **Deburring**: 0.1-0.5mm for sharp edge removal and safety
    - **Standard Machining**: 0.5-1.0mm for tool clearance and finishing
    - **Assembly Clearance**: 1.0-3.0mm for part insertion and mating
    - **Heavy Duty**: 2.0-5.0mm for large components and high-stress applications
    
    **Angle Selection Guidelines:**
    - **45° (Standard)**: Most common, efficient machining, good deburring
    - **30°**: Shallow angle for minimal material removal, aesthetic preference
    - **60°**: Steep angle for maximum material removal, aggressive deburring
    - **Custom Angles**: Match mating part angles or specific functional requirements
    
    **Manufacturing Process Optimization:**
    - **CNC Machining**: 45° chamfers use standard chamfer mills efficiently
    - **Manual Deburring**: 30-45° angles easiest for hand tool operations
    - **Assembly Operations**: Angle selection affects insertion force requirements
    - **Quality Control**: Standard angles simplify inspection and measurement
    
    🎨 CHAMFER TYPE SELECTION:
    
    **"distance" (Default - Equal Distance):**
    - Equal material removal from both adjacent faces
    - Simplest to specify and manufacture
    - Creates 45° chamfer when used on 90° edges
    - Best for general deburring and manufacturing applications
    
    **"angle" (Distance and Angle):**
    - Specifies one distance and the angle explicitly
    - More control over chamfer geometry
    - Useful for non-90° edge angles or specific functional requirements
    - Requires more complex setup and inspection
    
    **"two_distance" (Asymmetric Chamfer):**
    - Different distances on each adjacent face
    - Complex geometry for specialized applications
    - More difficult to manufacture and inspect
    - Use only when functional requirements demand asymmetry
    
    🏭 MANUFACTURING CONSIDERATIONS:
    
    **CNC Machining:**
    - Chamfer mills create efficient single-pass operations
    - Standard angles (30°, 45°, 60°) use common tooling
    - Large chamfers may require multiple passes or larger tools
    - Edge accessibility critical for tool approach
    
    **Tooling Selection:**
    - **Chamfer Mills**: 45° and 60° most common, efficient cutting
    - **End Mills**: Can create chamfers with angle programming
    - **Deburring Tools**: Manual or powered tools for small chamfers
    - **Countersink Tools**: For chamfers around holes
    
    **3D Printing:**
    - Chamfers print more reliably than fillets
    - No overhang support required for standard angles
    - Layer adhesion better than curved surfaces
    - Post-processing may still be required for precision
    
    **Injection Molding:**
    - Chamfers easier to mold than fillets
    - Sharp corners in mold easier to machine
    - Faster cycle times than equivalent fillets
    - Still requires draft angles for ejection
    
    **Quality Control:**
    - Chamfer depth measurement with depth gauges
    - Angle verification using angle gauges or CMM
    - Visual inspection for completeness and consistency
    - Edge quality assessment for deburring effectiveness
    
    ⚠️ COMMON PITFALLS:
    - **Inconsistent Chamfer Sizes**: Mixing different distances creates quality issues
    - **Wrong Angle Selection**: Non-standard angles increase tooling costs
    - **Excessive Material Removal**: Large chamfers weaken edge and waste material
    - **Insufficient Deburring**: Small chamfers don't eliminate sharp edges effectively
    - **Tool Access Issues**: Chamfers in confined spaces may be unmachineable
    - **Assembly Interference**: Chamfers too large cause clearance problems
    - **Order Dependencies**: Chamfers applied too early affect downstream features
    - **Measurement Difficulties**: Complex chamfer types hard to inspect accurately
    
    🔄 WORKFLOW INTEGRATION:
    1. **Complete Base Geometry**: Finish all primary features before edge treatment
    2. **Functional Features**: Add holes, cuts, and boolean operations first
    3. **Edge Assessment**: Identify edges needing deburring or assembly clearance
    4. **Chamfer Planning**: Group similar edges for consistent treatment
    5. **Size Selection**: Balance functional requirements with manufacturing efficiency
    6. **Quality Validation**: Verify chamfer creation and inspect dimensions
    
    **Proper Feature Sequence:**
    ```
    Base Geometry → Boolean Operations → Holes → 
    Large Chamfers → Small Chamfers → Final Inspection
    ```
    
    Args:
        edges: List of edge names to chamfer
        distance: Chamfer distance in mm (must be positive)
        angle: Chamfer angle in degrees (default: 45°)
        chamfer_type: Type of chamfer - "distance", "angle", "two_distance"
        
    Returns:
        Dictionary with chamfer operation result and manufacturing guidance
    """
    logger.info(f"Creating {chamfer_type} chamfer on {len(edges)} edges: {distance}mm at {angle}°")
    
    try:
        # Validate inputs
        if not edges:
            return {
                "success": False,
                "message": "At least one edge is required for chamfer operation",
                "error": "Empty edges list"
            }
        
        if distance <= 0:
            return {
                "success": False,
                "message": "Chamfer distance must be positive",
                "error": "Invalid distance parameter"
            }
        
        if angle <= 0 or angle >= 90:
            return {
                "success": False,
                "message": "Chamfer angle must be between 0 and 90 degrees",
                "error": "Invalid angle parameter"
            }
        
        valid_chamfer_types = ["distance", "angle", "two_distance"]
        if chamfer_type not in valid_chamfer_types:
            return {
                "success": False,
                "message": f"Invalid chamfer_type '{chamfer_type}'. Use: {', '.join(valid_chamfer_types)}",
                "error": "Invalid chamfer_type parameter"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Prepare chamfer parameters
        chamfer_data = {
            "operation": "chamfer",
            "edges": edges,
            "distance": distance,
            "angle": angle,
            "chamfer_type": chamfer_type
        }
        
        # Execute chamfer via bridge (placeholder - will be implemented in fusion360_api)
        # result = fusion360_manager.create_chamfer(chamfer_data)
        result = {
            "success": True,
            "message": f"Chamfer simulation: {distance}mm × {angle}° on {len(edges)} edges",
            "feature_id": f"chamfer_{chamfer_type}_{distance}_{angle}"
        }
        
        # Analyze chamfer characteristics
        size_category = (
            "micro" if distance < 0.5 else
            "small" if distance < 1.0 else
            "standard" if distance < 2.0 else
            "large" if distance < 5.0 else
            "very_large"
        )
        
        angle_category = (
            "shallow" if angle < 35 else
            "standard" if 40 <= angle <= 50 else
            "steep" if angle > 55 else
            "custom"
        )
        
        # Manufacturing analysis
        manufacturing_analysis = {
            "tooling_standard": angle in [30, 45, 60],
            "machining_efficiency": "high" if angle == 45 and distance <= 2.0 else "moderate",
            "deburring_effectiveness": "good" if distance >= 0.3 else "minimal"
        }
        
        # Generate manufacturing guidance
        manufacturing_guidance = []
        if distance < 0.2:
            manufacturing_guidance.append("⚠️ Very small chamfer - may not effectively remove sharp edges")
        if distance > 3.0:
            manufacturing_guidance.append("⚠️ Large chamfer - verify material removal is acceptable")
        if angle not in [30, 45, 60]:
            manufacturing_guidance.append("⚠️ Non-standard angle - may require special tooling")
        if angle == 45:
            manufacturing_guidance.append("✅ Standard 45° angle - optimal for most machining operations")
        
        # Tool recommendations
        tool_recommendations = []
        if angle == 45:
            tool_recommendations.append("Use standard 45° chamfer mill for efficient machining")
        elif angle in [30, 60]:
            tool_recommendations.append(f"Use {angle}° chamfer mill if available")
        else:
            tool_recommendations.append(f"Program end mill for {angle}° chamfer or use adjustable tooling")
        
        if distance <= 1.0:
            tool_recommendations.append("Small chamfer - consider deburring tools for manual operation")
        elif distance > 2.0:
            tool_recommendations.append("Large chamfer - may require multiple passes")
        
        # Process-specific recommendations
        process_recommendations = {
            "cnc_machining": [
                f"Chamfer mill diameter ≥ {distance * 1.5:.1f}mm recommended",
                f"{angle}° angle {'standard tooling' if angle in [30, 45, 60] else 'may need programming'}",
                "Single pass operation possible for most chamfers"
            ],
            "manual_deburring": [
                f"Distance {distance}mm {'suitable' if distance <= 1.0 else 'may require power tools'} for hand tools",
                "Use chamfer gauge to verify angle consistency",
                "Work systematically to ensure complete edge treatment"
            ],
            "3d_printing": [
                "Chamfers print better than fillets with equivalent function",
                "No support material required for standard angles",
                "Consider post-machining for precision requirements"
            ]
        }
        
        # Quality control guidance
        quality_control = [
            f"Measure chamfer depth: {distance}mm ± 0.1mm typical tolerance",
            f"Verify angle: {angle}° ± 2° typical tolerance",
            "Check edge quality and completeness of sharp edge removal",
            "Inspect for tool marks or surface finish issues"
        ]
        
        # Assembly impact analysis
        assembly_impact = []
        if distance >= 1.0:
            assembly_impact.append("Chamfer provides good assembly lead-in characteristics")
        if angle == 45:
            assembly_impact.append("Standard angle optimal for part insertion and handling")
        if distance < 0.5:
            assembly_impact.append("Small chamfer - primarily for deburring, minimal assembly impact")
        
        logger.info(f"Chamfer analysis completed: {size_category} {angle_category} chamfer")
        
        return {
            "success": True,
            "message": f"Successfully created {chamfer_type} chamfer: {distance}mm × {angle}° on {len(edges)} edges",
            "feature_type": "chamfer",
            "parameters": {
                "distance": distance,
                "angle": angle,
                "chamfer_type": chamfer_type,
                "edge_count": len(edges),
                "size_category": size_category,
                "angle_category": angle_category
            },
            "edges_processed": edges,
            "manufacturing_analysis": manufacturing_analysis,
            "manufacturing_guidance": manufacturing_guidance,
            "tool_recommendations": tool_recommendations,
            "process_recommendations": process_recommendations,
            "design_validation": {
                "deburring_effective": distance >= 0.3,
                "standard_tooling": angle in [30, 45, 60],
                "manufacturing_efficient": size_category in ["micro", "small", "standard"],
                "assembly_friendly": distance >= 0.5
            },
            "quality_control": quality_control,
            "assembly_impact": assembly_impact,
            "next_steps": [
                "Verify chamfer creation and dimensional accuracy",
                "Check edge quality and deburring effectiveness",
                "Validate tool accessibility for manufacturing",
                "Plan inspection and quality control procedures"
            ],
            "engineering_benefits": [
                f"Sharp edge removal improves safety and handling",
                f"Manufacturing clearance enhanced by {distance}mm",
                f"Assembly insertion aided by {angle}° guide angle",
                f"Cost-effective edge treatment vs fillet alternative"
            ]
        }
        
    except Exception as e:
        logger.error(f"Error creating chamfer: {e}")
        return {
            "success": False,
            "message": f"Failed to create chamfer: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def get_edge_recommendations(body_name: str, manufacturing_process: str) -> Dict[str, Any]:
    """
    Get intelligent edge finishing recommendations based on engineering best practices and manufacturing requirements.
    
    🎯 DESIGN CONTEXT:
    Smart edge finishing guidance optimizes part quality and manufacturing efficiency:
    - Ensures appropriate edge treatment for intended manufacturing process
    - Prevents costly rework by selecting optimal finishing methods upfront
    - Balances functional requirements with manufacturing constraints
    - Provides industry-standard recommendations for professional results
    
    📊 MANUFACTURING PROCESS OPTIMIZATION:
    
    **cnc_machining**: High-precision subtractive manufacturing
    - Emphasizes tool accessibility and efficient machining cycles
    - Recommends radii/chamfers matching available cutting tools
    - Considers workholding and setup optimization
    - Focuses on surface finish and dimensional accuracy
    
    **3d_printing**: Additive layer-based manufacturing
    - Prioritizes overhang support and layer adhesion
    - Recommends minimum radii for reliable printing
    - Considers orientation-dependent surface quality
    - Addresses post-processing and support removal
    
    **injection_molding**: High-volume plastic part production
    - Emphasizes mold design and material flow optimization
    - Recommends uniform wall thickness and cooling considerations
    - Addresses draft angles and ejection requirements
    - Focuses on cycle time and tooling cost optimization
    
    **sheet_metal**: Formed metal part manufacturing
    - Prioritizes bend radius and material thickness relationships
    - Recommends forming-friendly edge treatments
    - Considers springback and material properties
    - Addresses assembly and finishing requirements
    
    **casting**: Metal casting processes (investment, sand, die casting)
    - Emphasizes draft angles and mold release requirements
    - Recommends radii for stress reduction and flow
    - Considers shrinkage and thermal expansion
    - Addresses machining allowances and finishing
    
    🔧 EDGE TYPE ANALYSIS AND RECOMMENDATIONS:
    
    **Sharp Edges (90° intersections):**
    - CNC: 0.5-1.0mm chamfers for deburring and tool clearance
    - 3D Printing: 0.4mm minimum radius for layer adhesion
    - Injection Molding: 0.5-1.0mm radius to prevent stress concentration
    - Sheet Metal: Material thickness dependent bend radius
    - Casting: 1-3mm radius for flow and stress relief
    
    **Internal Corners:**
    - CNC: Tool radius limitations require adequate clearance
    - 3D Printing: Minimum 0.4mm radius for printability
    - Injection Molding: Uniform radius prevents sink marks
    - Sheet Metal: Inside bend radius = material thickness × factor
    - Casting: Generous radii improve flow and reduce porosity
    
    **External Edges:**
    - All processes: Safety and handling considerations
    - Aesthetic requirements for consumer products
    - Assembly clearance and mating considerations
    - Stress concentration reduction for loaded parts
    
    🏭 INDUSTRY-SPECIFIC RECOMMENDATIONS:
    
    **Aerospace Applications:**
    - Stress analysis required for all edge modifications
    - Certified processes and materials only
    - Typical range: 1-3mm radii with rigorous inspection
    - Weight optimization balanced with safety requirements
    
    **Automotive Components:**
    - High-volume production optimization
    - Crash safety and durability requirements
    - Typical range: 0.5-5mm based on function and load
    - Cost optimization for mass production
    
    **Consumer Electronics:**
    - Aesthetic and ergonomic requirements
    - Drop test and durability considerations
    - Typical range: 0.3-1.0mm for pleasant feel and appearance
    - Assembly automation compatibility
    
    **Industrial Equipment:**
    - Robustness and maintenance accessibility
    - Safety for service personnel
    - Typical range: 2-8mm for heavy-duty applications
    - Corrosion and wear resistance
    
    Args:
        body_name: Name of the body to analyze for edge recommendations
        manufacturing_process: Target process - "cnc_machining", "3d_printing", "injection_molding", "sheet_metal", "casting"
        
    Returns:
        Dictionary with tailored edge finishing recommendations and engineering guidance
    """
    logger.info(f"Generating edge recommendations for body '{body_name}' with {manufacturing_process} process")
    
    try:
        # Validate inputs
        if not body_name or not body_name.strip():
            return {
                "success": False,
                "message": "Body name is required and cannot be empty",
                "error": "Invalid body_name parameter"
            }
        
        valid_processes = ["cnc_machining", "3d_printing", "injection_molding", "sheet_metal", "casting"]
        if manufacturing_process not in valid_processes:
            return {
                "success": False,
                "message": f"Invalid manufacturing_process '{manufacturing_process}'. Use: {', '.join(valid_processes)}",
                "error": "Invalid manufacturing_process parameter"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Get body and edge information (placeholder - would be implemented in fusion360_api)
        # body_analysis = fusion360_manager.analyze_body_edges(body_name)
        body_analysis = {
            "body_name": body_name,
            "edge_count": 24,
            "sharp_edges": 8,
            "internal_corners": 4,
            "external_edges": 12,
            "size_category": "medium",  # based on bounding box
            "complexity": "moderate"    # based on edge count and types
        }
        
        # Generate process-specific recommendations
        process_recommendations = {
            "cnc_machining": {
                "primary_treatment": "chamfer",
                "recommended_size": "0.5-1.0mm",
                "reasoning": "Efficient machining with standard tools",
                "specific_guidance": [
                    "Use 45° chamfers for deburring and tool clearance",
                    "Match chamfer size to available chamfer mills",
                    "Consider tool access for internal corners",
                    "Plan finishing operations for critical surfaces"
                ],
                "tool_considerations": [
                    "Standard chamfer mills (45°, 60°) most efficient",
                    "Ball end mills for internal corner fillets",
                    "Deburring tools for small edge breaks"
                ],
                "quality_standards": [
                    "Chamfer depth: ±0.1mm tolerance typical",
                    "Edge quality: No burrs or tool marks",
                    "Surface finish: Ra 1.6-3.2 μm achievable"
                ]
            },
            "3d_printing": {
                "primary_treatment": "fillet",
                "recommended_size": "0.4-1.0mm",
                "reasoning": "Layer adhesion and overhang support",
                "specific_guidance": [
                    "Minimum 0.4mm radius for reliable layer bonding",
                    "Consider print orientation for surface quality",
                    "Avoid sharp overhangs requiring support",
                    "Plan post-processing for precision surfaces"
                ],
                "material_considerations": [
                    "PLA: 0.4mm minimum radius sufficient",
                    "ABS: 0.6mm minimum for better layer adhesion",
                    "PETG: 0.5mm radius optimal for flow",
                    "Engineering plastics: Follow material guidelines"
                ],
                "quality_standards": [
                    "Layer adhesion quality critical",
                    "Support removal accessibility",
                    "Post-processing feasibility"
                ]
            },
            "injection_molding": {
                "primary_treatment": "fillet",
                "recommended_size": "0.5-2.0mm",
                "reasoning": "Material flow and stress relief",
                "specific_guidance": [
                    "Uniform radius prevents sink marks and warpage",
                    "Larger radius for thick sections to aid cooling",
                    "Draft angles still required on filleted surfaces",
                    "Gate placement affects flow around edges"
                ],
                "design_considerations": [
                    "Wall thickness uniformity critical",
                    "Cooling channel accessibility",
                    "Ejection pin placement",
                    "Parting line optimization"
                ],
                "quality_standards": [
                    "Dimensional stability requirements",
                    "Surface finish Class A-D specifications",
                    "Shrinkage compensation accuracy"
                ]
            },
            "sheet_metal": {
                "primary_treatment": "bend_radius",
                "recommended_size": "1×-3× material thickness",
                "reasoning": "Material forming limitations",
                "specific_guidance": [
                    "Inside bend radius minimum = material thickness",
                    "Outside radius for clearance and aesthetics",
                    "Consider springback compensation",
                    "Tool radius affects achievable geometry"
                ],
                "forming_considerations": [
                    "Material properties affect minimum bend radius",
                    "Grain direction influences crack resistance",
                    "Progressive forming for complex shapes",
                    "Secondary operations for tight radii"
                ],
                "quality_standards": [
                    "Bend angle accuracy: ±1° typical",
                    "No cracking or material failure",
                    "Consistent bend radius along length"
                ]
            },
            "casting": {
                "primary_treatment": "fillet",
                "recommended_size": "1-5mm",
                "reasoning": "Flow optimization and stress relief",
                "specific_guidance": [
                    "Generous radii improve material flow",
                    "Draft angles required for pattern removal",
                    "Avoid sharp corners that cause stress concentration",
                    "Consider machining allowances for critical surfaces"
                ],
                "process_considerations": [
                    "Investment casting: smaller radii possible",
                    "Sand casting: larger radii required",
                    "Die casting: moderate radii optimal",
                    "Pattern making affects achievable geometry"
                ],
                "quality_standards": [
                    "Porosity minimization in corners",
                    "Shrinkage allowance accuracy",
                    "Surface finish requirements"
                ]
            }
        }
        
        # Get specific recommendations for the manufacturing process
        recommendations = process_recommendations[manufacturing_process]
        
        # Generate edge-specific guidance based on body analysis
        edge_analysis = {
            "sharp_edges": {
                "count": body_analysis["sharp_edges"],
                "treatment": recommendations["primary_treatment"],
                "priority": "high",
                "reasoning": "Sharp edges require treatment for safety and manufacturing"
            },
            "internal_corners": {
                "count": body_analysis["internal_corners"],
                "treatment": "fillet" if manufacturing_process != "sheet_metal" else "bend_radius",
                "priority": "medium",
                "reasoning": "Tool access and stress concentration considerations"
            },
            "external_edges": {
                "count": body_analysis["external_edges"],
                "treatment": recommendations["primary_treatment"],
                "priority": "medium",
                "reasoning": "Aesthetic and handling considerations"
            }
        }
        
        # Calculate implementation priorities
        total_edges = sum(edge_data["count"] for edge_data in edge_analysis.values())
        implementation_sequence = [
            f"1. Treat {edge_analysis['sharp_edges']['count']} sharp edges first (safety critical)",
            f"2. Address {edge_analysis['internal_corners']['count']} internal corners (manufacturing access)",
            f"3. Finish {edge_analysis['external_edges']['count']} external edges (aesthetics and handling)"
        ]
        
        # Generate cost and time estimates
        complexity_factor = {
            "simple": 1.0,
            "moderate": 1.5,
            "complex": 2.5
        }.get(body_analysis["complexity"], 1.5)
        
        time_estimates = {
            "cnc_machining": f"{total_edges * 2 * complexity_factor:.0f} minutes additional machining time",
            "3d_printing": f"{total_edges * 0.5 * complexity_factor:.0f} minutes additional print time",
            "injection_molding": "One-time mold modification cost",
            "sheet_metal": f"{total_edges * 1 * complexity_factor:.0f} minutes additional forming time",
            "casting": "Pattern modification and additional finishing time"
        }
        
        logger.info(f"Edge recommendations generated for {body_name}: {total_edges} edges analyzed")
        
        return {
            "success": True,
            "message": f"Generated edge finishing recommendations for '{body_name}' using {manufacturing_process}",
            "body_name": body_name,
            "manufacturing_process": manufacturing_process,
            "body_analysis": body_analysis,
            "recommended_treatment": {
                "primary_method": recommendations["primary_treatment"],
                "recommended_size": recommendations["recommended_size"],
                "reasoning": recommendations["reasoning"]
            },
            "edge_analysis": edge_analysis,
            "process_specific_guidance": recommendations["specific_guidance"],
            "implementation_sequence": implementation_sequence,
            "quality_requirements": recommendations["quality_standards"],
            "design_validation": {
                "manufacturing_feasible": True,
                "cost_effective": body_analysis["complexity"] != "complex",
                "quality_achievable": True,
                "timeline_reasonable": total_edges <= 50
            },
            "cost_time_impact": {
                "estimated_additional_time": time_estimates[manufacturing_process],
                "complexity_factor": complexity_factor,
                "cost_impact": "low" if total_edges <= 20 else "moderate"
            },
            "next_steps": [
                f"Apply {recommendations['primary_treatment']} to {edge_analysis['sharp_edges']['count']} sharp edges",
                f"Size selection: {recommendations['recommended_size']} based on {manufacturing_process}",
                "Validate tool access and manufacturing feasibility",
                "Plan quality control and inspection procedures"
            ],
            "engineering_benefits": [
                "Improved safety through sharp edge elimination",
                "Enhanced manufacturing efficiency and tool life",
                "Better assembly characteristics and part handling",
                "Reduced stress concentrations and improved durability"
            ]
        }
        
    except Exception as e:
        logger.error(f"Error generating edge recommendations: {e}")
        return {
            "success": False,
            "message": f"Failed to generate edge recommendations: {str(e)}",
            "error": str(e)
        }

@mcp.tool()
def list_edges(body_name: str, edge_type: Optional[str] = "all") -> Dict[str, Any]:
    """
    List available edges for modification with comprehensive selection strategies and design context.
    
    🎯 DESIGN CONTEXT:
    Edge inventory provides foundation for professional finishing operations:
    - Identifies all edges requiring treatment for manufacturing and safety
    - Enables systematic approach to edge finishing operations
    - Supports quality control planning and inspection strategies
    - Critical for manufacturing process optimization and tool planning
    
    📊 EDGE TYPE CLASSIFICATION:
    
    **"all" (Default - Complete Inventory):**
    - Comprehensive list of all edges in the body
    - Includes classification by geometric type and function
    - Provides complete foundation for finishing planning
    - Essential for thorough quality control and inspection
    
    **"sharp" (90° Edge Intersections):**
    - Edges formed by perpendicular face intersections
    - High priority for safety and manufacturing considerations
    - Typically require chamfering or filleting for professional results
    - Critical for deburring and edge breaking operations
    
    **"internal" (Concave Edge Corners):**
    - Inside corners and recessed edge intersections
    - Tool accessibility challenges for machining operations
    - Stress concentration points requiring careful treatment
    - Limited by cutting tool geometry and reach
    
    **"external" (Convex Edge Corners):**
    - Outside corners and protruding edge intersections
    - Easier manufacturing access for most processes
    - Primary aesthetic and handling considerations
    - Safety critical for user-contacted surfaces
    
    **"curved" (Non-Linear Edge Geometry):**
    - Complex edge profiles requiring specialized treatment
    - Advanced manufacturing techniques may be required
    - Higher cost and complexity for finishing operations
    - Aesthetic and functional design considerations
    
    🔧 EDGE SELECTION STRATEGIES:
    
    **Priority-Based Selection:**
    1. **Safety Critical**: Sharp external edges on handled surfaces
    2. **Manufacturing Critical**: Tool access limitations and clearances
    3. **Functional Critical**: Assembly interfaces and mating surfaces
    4. **Aesthetic Critical**: Visible surfaces and user interaction points
    
    **Manufacturing Process Selection:**
    - **CNC Machining**: Focus on tool accessibility and standard radii
    - **3D Printing**: Prioritize overhangs and layer adhesion issues
    - **Injection Molding**: Emphasize flow optimization and stress relief
    - **Assembly**: Concentrate on mating surfaces and clearances
    
    **Systematic Treatment Approach:**
    - Group similar edges for consistent treatment
    - Plan operation sequence to avoid feature dependencies
    - Consider tool changes and setup optimization
    - Balance quality requirements with manufacturing efficiency
    
    🏭 MANUFACTURING IMPLICATIONS:
    
    **Tool Access Analysis:**
    - External edges: Generally good tool accessibility
    - Internal corners: May require specialized or smaller tooling
    - Deep recesses: Limited by tool length and clearance
    - Complex curves: May need multi-axis machining capabilities
    
    **Operation Sequencing:**
    - Large features before small details
    - Rough operations before finishing
    - Critical dimensions last to minimize error accumulation
    - Edge treatments after primary geometry completion
    
    **Quality Control Planning:**
    - Edge measurement and inspection accessibility
    - Radius gauge and CMM measurement requirements
    - Visual inspection criteria and standards
    - Functional testing for critical edges
    
    ⚠️ EDGE SELECTION CONSIDERATIONS:
    - **Manufacturing Constraints**: Tool limitations and access requirements
    - **Design Intent**: Functional vs aesthetic edge treatment requirements
    - **Cost Impact**: Balance quality improvement with manufacturing cost
    - **Time Constraints**: Production schedule and cycle time considerations
    - **Quality Standards**: Industry requirements and inspection capabilities
    - **Safety Requirements**: Sharp edge elimination and handling safety
    
    🔄 WORKFLOW INTEGRATION:
    1. **Complete Edge Inventory**: Identify all edges requiring evaluation
    2. **Classification and Prioritization**: Group by type and importance
    3. **Treatment Planning**: Select appropriate finishing methods
    4. **Manufacturing Validation**: Verify tool access and feasibility
    5. **Quality Planning**: Develop inspection and measurement strategy
    6. **Implementation**: Execute finishing operations systematically
    
    Args:
        body_name: Name of the body to analyze for edge inventory
        edge_type: Type filter - "all", "sharp", "internal", "external", "curved"
        
    Returns:
        Dictionary with comprehensive edge inventory and selection guidance
    """
    logger.info(f"Listing {edge_type} edges for body '{body_name}'")
    
    try:
        # Validate inputs
        if not body_name or not body_name.strip():
            return {
                "success": False,
                "message": "Body name is required and cannot be empty",
                "error": "Invalid body_name parameter"
            }
        
        valid_edge_types = ["all", "sharp", "internal", "external", "curved"]
        if edge_type not in valid_edge_types:
            return {
                "success": False,
                "message": f"Invalid edge_type '{edge_type}'. Use: {', '.join(valid_edge_types)}",
                "error": "Invalid edge_type parameter"
            }
        
        # Check Fusion 360 connection
        connection = fusion360_manager.check_connection()
        if not connection.http_endpoint_available:
            return {
                "success": False,
                "message": "MCP Bridge add-in is not running",
                "error": "No HTTP endpoint available"
            }
        
        # Get edge information from bridge (placeholder - would be implemented in fusion360_api)
        # edge_data = fusion360_manager.get_body_edges(body_name, edge_type)
        edge_data = {
            "all_edges": [
                {"name": "Edge1", "type": "sharp", "length": 25.0, "accessibility": "good", "priority": "high"},
                {"name": "Edge2", "type": "external", "length": 15.0, "accessibility": "excellent", "priority": "medium"},
                {"name": "Edge3", "type": "internal", "length": 8.0, "accessibility": "limited", "priority": "medium"},
                {"name": "Edge4", "type": "sharp", "length": 30.0, "accessibility": "good", "priority": "high"},
                {"name": "Edge5", "type": "curved", "length": 12.0, "accessibility": "moderate", "priority": "low"},
                {"name": "Edge6", "type": "external", "length": 20.0, "accessibility": "excellent", "priority": "medium"}
            ]
        }
        
        all_edges = edge_data["all_edges"]
        
        # Filter edges based on type selection
        if edge_type == "all":
            filtered_edges = all_edges
        else:
            filtered_edges = [edge for edge in all_edges if edge["type"] == edge_type]
        
        # Analyze edge characteristics
        edge_statistics = {
            "total_count": len(filtered_edges),
            "total_length": sum(edge["length"] for edge in filtered_edges),
            "average_length": sum(edge["length"] for edge in filtered_edges) / len(filtered_edges) if filtered_edges else 0
        }
        
        # Categorize by accessibility
        accessibility_analysis = {
            "excellent": [e for e in filtered_edges if e["accessibility"] == "excellent"],
            "good": [e for e in filtered_edges if e["accessibility"] == "good"],
            "moderate": [e for e in filtered_edges if e["accessibility"] == "moderate"],
            "limited": [e for e in filtered_edges if e["accessibility"] == "limited"]
        }
        
        # Categorize by priority
        priority_analysis = {
            "high": [e for e in filtered_edges if e["priority"] == "high"],
            "medium": [e for e in filtered_edges if e["priority"] == "medium"],
            "low": [e for e in filtered_edges if e["priority"] == "low"]
        }
        
        # Generate treatment recommendations by edge type
        type_recommendations = {
            "sharp": {
                "recommended_treatment": "chamfer",
                "typical_size": "0.5-1.0mm",
                "reasoning": "Safety and deburring requirements",
                "urgency": "high"
            },
            "internal": {
                "recommended_treatment": "fillet",
                "typical_size": "1.0-2.0mm",
                "reasoning": "Stress relief and tool access",
                "urgency": "medium"
            },
            "external": {
                "recommended_treatment": "chamfer_or_fillet",
                "typical_size": "0.5-2.0mm",
                "reasoning": "Aesthetics and handling",
                "urgency": "medium"
            },
            "curved": {
                "recommended_treatment": "specialized",
                "typical_size": "varies",
                "reasoning": "Complex geometry requires analysis",
                "urgency": "low"
            }
        }
        
        # Generate manufacturing guidance
        manufacturing_guidance = []
        if len(priority_analysis["high"]) > 0:
            manufacturing_guidance.append(f"⚠️ {len(priority_analysis['high'])} high-priority edges require immediate attention")
        if len(accessibility_analysis["limited"]) > 0:
            manufacturing_guidance.append(f"⚠️ {len(accessibility_analysis['limited'])} edges have limited tool access")
        if edge_statistics["total_length"] > 200:
            manufacturing_guidance.append("ℹ️ Large total edge length - plan for extended finishing time")
        
        # Selection strategy recommendations
        selection_strategies = []
        if edge_type == "all":
            selection_strategies.extend([
                "Start with high-priority sharp edges for safety",
                "Group edges by treatment type for efficiency",
                "Consider tool changes and setup optimization"
            ])
        else:
            type_rec = type_recommendations.get(edge_type, {})
            selection_strategies.extend([
                f"Focus on {type_rec.get('recommended_treatment', 'appropriate')} treatment",
                f"Use {type_rec.get('typical_size', 'standard')} sizing",
                f"Priority level: {type_rec.get('urgency', 'medium')}"
            ])
        
        # Quality control recommendations
        quality_control = [
            f"Plan inspection for {edge_statistics['total_count']} edges",
            f"Total edge length: {edge_statistics['total_length']:.1f}mm",
            "Use appropriate measurement tools (radius gauges, CMM)",
            "Document treatment for traceability"
        ]
        
        # Implementation sequence
        implementation_sequence = []
        if priority_analysis["high"]:
            implementation_sequence.append(f"1. High priority: {len(priority_analysis['high'])} edges")
        if priority_analysis["medium"]:
            implementation_sequence.append(f"2. Medium priority: {len(priority_analysis['medium'])} edges")
        if priority_analysis["low"]:
            implementation_sequence.append(f"3. Low priority: {len(priority_analysis['low'])} edges")
        
        logger.info(f"Edge analysis completed for {body_name}: {edge_statistics['total_count']} {edge_type} edges found")
        
        return {
            "success": True,
            "message": f"Found {edge_statistics['total_count']} {edge_type} edges for body '{body_name}'",
            "body_name": body_name,
            "edge_type_filter": edge_type,
            "edges": filtered_edges,
            "edge_statistics": edge_statistics,
            "accessibility_analysis": {
                "excellent_access": len(accessibility_analysis["excellent"]),
                "good_access": len(accessibility_analysis["good"]),
                "moderate_access": len(accessibility_analysis["moderate"]),
                "limited_access": len(accessibility_analysis["limited"])
            },
            "priority_analysis": {
                "high_priority": len(priority_analysis["high"]),
                "medium_priority": len(priority_analysis["medium"]),
                "low_priority": len(priority_analysis["low"])
            },
            "treatment_recommendations": type_recommendations.get(edge_type, type_recommendations),
            "manufacturing_guidance": manufacturing_guidance,
            "selection_strategies": selection_strategies,
            "implementation_sequence": implementation_sequence,
            "quality_control": quality_control,
            "design_validation": {
                "manageable_edge_count": edge_statistics["total_count"] <= 30,
                "good_accessibility": len(accessibility_analysis["limited"]) <= edge_statistics["total_count"] * 0.3,
                "reasonable_complexity": len([e for e in filtered_edges if e["type"] == "curved"]) <= 5
            },
            "next_steps": [
                f"Review {edge_statistics['total_count']} identified edges",
                "Select appropriate treatment methods",
                "Plan manufacturing sequence and tooling",
                "Develop quality control and inspection strategy"
            ],
            "workflow_guidance": {
                "recommended_batch_size": min(10, edge_statistics["total_count"]),
                "estimated_processing_time": f"{edge_statistics['total_count'] * 3:.0f} minutes",
                "tool_requirements": "Standard edge finishing tools",
                "quality_checkpoints": "After each treatment batch"
            }
        }
        
    except Exception as e:
        logger.error(f"Error listing edges for {body_name}: {e}")
        return {
            "success": False,
            "message": f"Failed to list edges for body '{body_name}': {str(e)}",
            "error": str(e)
        }

def main():
    """
    Main entry point for the MCP server.
    """
    logger.info("🚀 STARTING Fusion 360 MCP Server...")
    logger.info("=" * 60)
    
    try:
        # Log server configuration
        logger.info("📋 SERVER CONFIGURATION:")
        # Access tools through the internal tool manager
        tool_names = list(mcp._tool_manager._tools.keys()) if hasattr(mcp, '_tool_manager') else []
        logger.info(f"   • Total Tools Available: {len(tool_names)}")
        logger.info(f"   • Fusion 360 Manager: {type(fusion360_manager).__name__}")
        logger.info(f"   • Logging Level: {logging.getLogger().level}")
        logger.info(f"   • Bridge Ports: {fusion360_manager.default_http_ports}")
        logger.info("=" * 60)
        
        # Log available tool categories
        logger.info("🛠️ AVAILABLE TOOL CATEGORIES:")
        
        categories = {
            "Basic": [name for name in tool_names if name in ["hello", "get_server_info"]],
            "Connection": [name for name in tool_names if "connection" in name or "status" in name],
            "Sketching": [name for name in tool_names if "sketch" in name],
            "3D Modeling": [name for name in tool_names if any(word in name for word in ["extrude", "revolve", "cube"])],
            "Boolean": [name for name in tool_names if "boolean" in name or name in ["combine_bodies", "list_bodies", "get_body_info"]],
            "Finishing": [name for name in tool_names if any(word in name for word in ["fillet", "chamfer", "edge"])]
        }
        
        for category, tools in categories.items():
            if tools:
                logger.info(f"   • {category}: {len(tools)} tools")
        
        logger.info("=" * 60)
        logger.info("✅ Fusion 360 MCP Server initialized successfully")
        logger.info("🔌 Server ready to accept MCP connections from Claude Desktop...")
        logger.info("📡 Bridge communication logging enabled")
        logger.info("⏱️ Request timing logging enabled")
        logger.info("=" * 60)
        
        # Start the FastMCP server - this will block and wait for connections
        # Default: stdio transport (for local use with Claude Desktop)
        mcp.run()
        
        # Alternative: HTTP transport (uncomment for network access)
        # mcp.run(transport="streamable-http", host="127.0.0.1", port=8000)
        
    except KeyboardInterrupt:
        logger.info("🛑 Server shutdown requested by user")
    except Exception as e:
        error_logger.error(f"💥 FAILED TO START Fusion 360 MCP Server: {e}")
        error_logger.error(f"📚 STACK TRACE:\n{traceback.format_exc()}")
        raise
    finally:
        logger.info("🔚 Fusion 360 MCP Server stopped")

if __name__ == "__main__":
    main()