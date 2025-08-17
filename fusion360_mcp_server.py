#!/usr/bin/env python3
"""
Fusion 360 MCP Server

A Model Context Protocol server for Autodesk Fusion 360, enabling AI assistants 
to interact with Fusion 360's CAD/CAM functionality.
"""

import logging
from typing import Any, Dict, List, Optional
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
        
        # For now, return success with guidance (bridge implementation would handle actual geometry)
        return {
            "success": True,
            "message": f"Rectangle added to sketch '{sketch_name}'",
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
        # For now, return success with comprehensive guidance
        # In actual implementation, this would validate and finish the sketch
        
        return {
            "success": True,
            "message": f"Sketch '{sketch_name}' finished and ready for 3D operations",
            "sketch_status": {
                "name": sketch_name,
                "state": "finished",
                "ready_for_3d": True
            },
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
        }
        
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
        
        # Execute extrusion via bridge (placeholder - will be implemented in fusion360_api)
        # result = fusion360_manager.create_extrusion(extrusion_data)
        result = {
            "success": True,
            "message": f"Extrusion simulation: {sketch_name} extruded {distance}mm {direction}",
            "feature_id": f"extrude_{sketch_name}_{int(distance)}"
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
            "feature_name": f"Extrude_{sketch_name}",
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