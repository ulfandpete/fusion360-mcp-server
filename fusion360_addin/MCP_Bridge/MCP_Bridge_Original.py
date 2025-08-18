"""
Fusion 360 MCP Bridge Add-in

This add-in creates a local HTTP server inside Fusion 360 that allows external
MCP servers to communicate with Fusion 360's API. This bridges the gap between
external AI assistants and Fusion 360's internal-only API.
"""

import adsk.core
import adsk.fusion
import adsk.cam
import traceback
import threading
import json
import socket
import ipaddress
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import time


# Global variables
app = None
ui = None
server = None
server_thread = None
server_running = False

# Configuration
SERVER_PORT = 18080
SERVER_HOST = '0.0.0.0'  # Listen on all interfaces for WSL compatibility

# Security: Define allowed network ranges (local networks only)
ALLOWED_NETWORKS = [
    ipaddress.IPv4Network('127.0.0.0/8'),      # Loopback
    ipaddress.IPv4Network('10.0.0.0/8'),       # Private Class A
    ipaddress.IPv4Network('172.16.0.0/12'),    # Private Class B
    ipaddress.IPv4Network('192.168.0.0/16'),   # Private Class C
    ipaddress.IPv4Network('169.254.0.0/16'),   # Link-local
]


class FusionAPIHandler(BaseHTTPRequestHandler):
    """HTTP request handler that provides Fusion 360 API access via REST endpoints."""
    
    def _is_allowed_client(self):
        """Check if the client IP is from an allowed network range."""
        try:
            client_ip = ipaddress.IPv4Address(self.client_address[0])
            
            for network in ALLOWED_NETWORKS:
                if client_ip in network:
                    return True
            
            # Log blocked request
            if ui:
                ui.messageBox(f'Blocked request from unauthorized IP: {client_ip}')
            
            return False
            
        except (ipaddress.AddressValueError, ValueError):
            # If we can't parse the IP, be safe and block it
            return False
    
    def _send_response(self, status_code, data):
        """Send JSON response with proper headers."""
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        
        response_json = json.dumps(data, indent=2)
        self.wfile.write(response_json.encode('utf-8'))
    
    def _send_error_response(self, status_code, error_message):
        """Send error response."""
        self._send_response(status_code, {
            "error": error_message,
            "status": "error",
            "timestamp": time.time()
        })
    
    def do_OPTIONS(self):
        """Handle CORS preflight requests."""
        # Security check: Only allow requests from local networks
        if not self._is_allowed_client():
            self._send_error_response(403, f"Access forbidden from {self.client_address[0]}")
            return
            
        self._send_response(200, {"status": "ok"})
    
    def do_GET(self):
        """Handle GET requests."""
        # Security check: Only allow requests from local networks
        if not self._is_allowed_client():
            self._send_error_response(403, f"Access forbidden from {self.client_address[0]}")
            return
            
        try:
            parsed_path = urlparse(self.path)
            path = parsed_path.path
            
            if path == '/':
                self._handle_root()
            elif path == '/status':
                self._handle_status()
            elif path == '/design/info':
                self._handle_design_info()
            elif path == '/sketches':
                self._handle_list_sketches()
            elif path == '/features':
                self._handle_list_features()
            elif path == '/components':
                self._handle_list_components()
            elif path == '/bodies':
                self._handle_list_bodies()
            elif path == '/debug/test':
                self._handle_debug_test()
            else:
                self._send_error_response(404, f"Endpoint not found: {path}")
                
        except Exception as e:
            self._send_error_response(500, f"Internal server error: {str(e)}")
    
    def do_POST(self):
        """Handle POST requests."""
        # Security check: Only allow requests from local networks
        if not self._is_allowed_client():
            self._send_error_response(403, f"Access forbidden from {self.client_address[0]}")
            return
            
        try:
            parsed_path = urlparse(self.path)
            path = parsed_path.path
            
            # Read request body
            content_length = int(self.headers.get('Content-Length', 0))
            request_body = self.rfile.read(content_length).decode('utf-8')
            
            try:
                request_data = json.loads(request_body) if request_body else {}
            except json.JSONDecodeError:
                self._send_error_response(400, "Invalid JSON in request body")
                return
            
            if path == '/create/cube':
                self._handle_create_cube(request_data)
            elif path == '/create/sketch':
                self._handle_create_sketch(request_data)
            elif path == '/create/extrude':
                self._handle_create_extrude(request_data)
            elif path == '/extrude/sketch':
                self._handle_extrude_sketch(request_data)
            elif path == '/sketch/rectangle':
                self._handle_sketch_rectangle(request_data)
            elif path == '/sketch/circle':
                self._handle_sketch_circle(request_data)
            elif path == '/sketch/finish':
                self._handle_finish_sketch(request_data)
            elif path == '/boolean/union':
                self._handle_boolean_union(request_data)
            elif path == '/boolean/subtract':
                self._handle_boolean_subtract(request_data)
            elif path == '/boolean/intersect':
                self._handle_boolean_intersect(request_data)
            elif path == '/bodies':
                self._handle_list_bodies()
            elif path == '/body/info':
                self._handle_get_body_info(request_data)
            elif path == '/debug/test':
                self._handle_debug_test()
            else:
                self._send_error_response(404, f"Endpoint not found: {path}")
                
        except Exception as e:
            self._send_error_response(500, f"Internal server error: {str(e)}")
    
    def _handle_root(self):
        """Handle root endpoint - API information."""
        info = {
            "name": "Fusion 360 MCP Bridge API",
            "version": "1.0.0",
            "description": "HTTP API bridge for Fusion 360 MCP integration",
            "endpoints": {
                "GET": [
                    "/status - Server and Fusion 360 status",
                    "/design/info - Active design information",
                    "/sketches - List all sketches",
                    "/features - List all features",
                    "/components - List all components"
                ],
                "POST": [
                    "/create/cube - Create a parametric cube",
                    "/create/sketch - Create a new sketch",
                    "/create/extrude - Create an extrusion feature (not implemented)",
                    "/extrude/sketch - Extrude an existing sketch into 3D",
                    "/sketch/rectangle - Add rectangle to existing sketch",
                    "/sketch/circle - Add circle to existing sketch",
                    "/sketch/finish - Complete and close sketch",
                    "/boolean/union - Boolean union of bodies",
                    "/boolean/subtract - Boolean subtract (cut) of bodies",
                    "/boolean/intersect - Boolean intersect of bodies",
                    "/bodies - List all bodies in the design",
                    "/body/info - Get detailed information about a specific body"
                ]
            },
            "status": "active",
            "timestamp": time.time()
        }
        self._send_response(200, info)
    
    def _handle_status(self):
        """Handle status endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            # Get design name safely with comprehensive error handling
            design_name = "No Design"
            document_name = "No Document"
            design_type = "None"
            version = "Unknown"
            
            try:
                # Try to get design information
                if design:
                    design_type = type(design).__name__
                    
                    # Try multiple ways to get the design name
                    try:
                        if hasattr(design, 'name') and design.name:
                            design_name = design.name
                        elif hasattr(design, 'rootComponent') and design.rootComponent and hasattr(design.rootComponent, 'name'):
                            design_name = design.rootComponent.name
                        else:
                            design_name = f"{design_type}_Active"
                    except Exception:
                        design_name = f"{design_type}_NoName"
                        
                # Try to get document name
                try:
                    if app.activeDocument and hasattr(app.activeDocument, 'name'):
                        document_name = app.activeDocument.name
                except Exception:
                    document_name = "Document_Error"
                    
                # Try to get version
                try:
                    if hasattr(app, 'version'):
                        version = app.version
                except Exception:
                    version = "Version_Error"
                    
            except Exception as design_error:
                design_name = f"Design_Error: {str(design_error)}"
            
            status = {
                "server_status": "running",
                "fusion360_status": "active",
                "bridge_version": "2.0.0",
                "active_design": design_name,
                "design_type": design_type,
                "document_name": document_name,
                "has_active_design": design is not None,
                "fusion360_version": version,
                "timestamp": time.time(),
                "debug_info": {
                    "design_object_type": type(design).__name__ if design else "None",
                    "design_has_name_attr": hasattr(design, 'name') if design else False,
                    "design_has_rootComponent": hasattr(design, 'rootComponent') if design else False,
                    "app_has_activeDocument": hasattr(app, 'activeDocument'),
                    "app_has_version": hasattr(app, 'version')
                }
            }
            
            self._send_response(200, status)
            
        except Exception as e:
            # Even if everything fails, return a basic status
            fallback_status = {
                "server_status": "running",
                "fusion360_status": "error",
                "bridge_version": "2.0.0",
                "error": str(e),
                "error_type": type(e).__name__,
                "timestamp": time.time(),
                "message": "Bridge is running but cannot access Fusion 360 state"
            }
            self._send_response(200, fallback_status)
    
    def _handle_design_info(self):
        """Handle design info endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Get design name safely
            design_name = "Unknown Design"
            try:
                if hasattr(design, 'name') and design.name:
                    design_name = design.name
                elif hasattr(design, 'rootComponent') and design.rootComponent:
                    design_name = design.rootComponent.name
                elif app.activeDocument:
                    design_name = app.activeDocument.name
            except:
                design_name = "Name Error"
            
            # Get design information safely
            info = {
                "name": design_name,
                "type": type(design).__name__,
                "timestamp": time.time()
            }
            
            # Add optional properties safely
            try:
                info["document_name"] = app.activeDocument.name if app.activeDocument else None
            except:
                info["document_name"] = "Error"
            
            try:
                info["units"] = design.unitsManager.defaultLengthUnits
            except:
                info["units"] = "mm"
            
            try:
                info["component_count"] = design.rootComponent.allComponents.count
            except:
                info["component_count"] = 0
            
            try:
                info["sketch_count"] = design.rootComponent.sketches.count
            except:
                info["sketch_count"] = 0
            
            try:
                info["feature_count"] = design.rootComponent.features.count
            except:
                info["feature_count"] = 0
            
            try:
                info["timeline_count"] = design.timeline.count
            except:
                info["timeline_count"] = 0
            
            self._send_response(200, info)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to get design info: {str(e)}")
    
    def _handle_list_sketches(self):
        """Handle list sketches endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            sketches = []
            for sketch in design.rootComponent.sketches:
                sketch_info = {
                    "name": sketch.name,
                    "is_visible": sketch.isVisible,
                    "profile_count": sketch.profiles.count,
                    "curve_count": sketch.sketchCurves.count
                }
                sketches.append(sketch_info)
            
            response = {
                "sketches": sketches,
                "count": len(sketches),
                "timestamp": time.time()
            }
            
            self._send_response(200, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to list sketches: {str(e)}")
    
    def _handle_list_features(self):
        """Handle list features endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            features = []
            for feature in design.rootComponent.features:
                feature_info = {
                    "name": feature.name if hasattr(feature, 'name') else 'Unknown',
                    "type": type(feature).__name__,
                    "is_suppressed": feature.isSuppressed if hasattr(feature, 'isSuppressed') else False
                }
                features.append(feature_info)
            
            response = {
                "features": features,
                "count": len(features),
                "timestamp": time.time()
            }
            
            self._send_response(200, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to list features: {str(e)}")
    
    def _handle_list_components(self):
        """Handle list components endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            components = []
            for component in design.rootComponent.allComponents:
                component_info = {
                    "name": component.name,
                    "is_active": component == design.rootComponent,
                    "feature_count": component.features.count,
                    "sketch_count": component.sketches.count
                }
                components.append(component_info)
            
            response = {
                "components": components,
                "count": len(components),
                "timestamp": time.time()
            }
            
            self._send_response(200, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to list components: {str(e)}")
    
    def _handle_create_cube(self, request_data):
        """Handle create cube endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            # Get parameters
            size = request_data.get('size', 5.0)  # Default 5cm cube
            name = request_data.get('name', 'MCP_Cube')
            
            # Create cube
            root_comp = design.rootComponent
            
            # Create sketch
            sketches = root_comp.sketches
            xy_plane = root_comp.xYConstructionPlane
            sketch = sketches.add(xy_plane)
            sketch.name = f"{name}_Sketch"
            
            # Draw rectangle
            rect_corner1 = adsk.core.Point3D.create(-size/2, -size/2, 0)
            rect_corner2 = adsk.core.Point3D.create(size/2, size/2, 0)
            rect_lines = sketch.sketchCurves.sketchLines.addTwoPointRectangle(rect_corner1, rect_corner2)
            
            # Get profile
            profile = sketch.profiles.item(0)
            
            # Create extrusion
            extrudes = root_comp.features.extrudeFeatures
            ext_input = extrudes.createInput(profile, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
            
            # Set extrude distance
            distance = adsk.core.ValueInput.createByReal(size)
            ext_input.setDistanceExtent(False, distance)
            
            # Create the extrusion
            extrude = extrudes.add(ext_input)
            extrude.name = name
            
            response = {
                "status": "success",
                "message": f"Created cube '{name}' with size {size}",
                "cube": {
                    "name": name,
                    "size": size,
                    "sketch_name": sketch.name,
                    "extrude_name": extrude.name
                },
                "timestamp": time.time()
            }
            
            self._send_response(201, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to create cube: {str(e)}")
    
    def _handle_create_sketch(self, request_data):
        """Handle create sketch endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Get parameters
            name = request_data.get('name', 'MCP_Sketch')
            plane = request_data.get('plane', 'xy')  # xy, xz, yz
            
            # Get construction plane
            root_comp = design.rootComponent
            
            if plane.lower() == 'xy':
                construction_plane = root_comp.xYConstructionPlane
            elif plane.lower() == 'xz':
                construction_plane = root_comp.xZConstructionPlane
            elif plane.lower() == 'yz':
                construction_plane = root_comp.yZConstructionPlane
            else:
                construction_plane = root_comp.xYConstructionPlane
            
            # Create sketch
            sketch = root_comp.sketches.add(construction_plane)
            sketch.name = name
            
            response = {
                "status": "success",
                "message": f"Created sketch '{name}' on {plane} plane",
                "sketch": {
                    "name": name,
                    "plane": plane,
                    "profile_count": sketch.profiles.count
                },
                "timestamp": time.time()
            }
            
            self._send_response(201, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to create sketch: {str(e)}")
    
    def _handle_create_extrude(self, request_data):
        """Handle create extrude endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            # This is a simplified version - in practice you'd need to specify
            # which profile to extrude, distance, etc.
            response = {
                "status": "error",
                "message": "Extrude creation requires more specific implementation",
                "note": "This endpoint needs profile selection logic",
                "timestamp": time.time()
            }
            
            self._send_response(501, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to create extrude: {str(e)}")
    
    def _handle_sketch_rectangle(self, request_data):
        """Handle sketch rectangle endpoint."""
        # REMOVED UI messageBox - causes deadlocks in HTTP handlers
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Get parameters
            sketch_name = request_data.get('sketch_name')
            corner1 = request_data.get('corner1', [0, 0])
            corner2 = request_data.get('corner2', [10, 10])
            
            if not sketch_name:
                self._send_error_response(400, "sketch_name is required")
                return
            
            # Find the sketch by name - using safer method
            sketch = None
            try:
                # Try direct access first (faster)
                sketch = design.rootComponent.sketches.itemByName(sketch_name)
            except:
                # Fallback to iteration if itemByName fails
                for i in range(design.rootComponent.sketches.count):
                    sk = design.rootComponent.sketches.item(i)
                    if sk.name == sketch_name:
                        sketch = sk
                        break
            
            if not sketch:
                # Get available sketches for error message
                available_sketches = []
                for i in range(design.rootComponent.sketches.count):
                    available_sketches.append(design.rootComponent.sketches.item(i).name)
                self._send_error_response(404, f"Sketch '{sketch_name}' not found. Available: {available_sketches}")
                return
            
            # Create rectangle points
            point1 = adsk.core.Point3D.create(corner1[0], corner1[1], 0)
            point2 = adsk.core.Point3D.create(corner2[0], corner2[1], 0)
            
            # Add rectangle to sketch
            rect_lines = sketch.sketchCurves.sketchLines.addTwoPointRectangle(point1, point2)
            
            # Ensure sketch is visible
            sketch.isVisible = True
            
            # Get rectangle info
            rect_info = {
                "corner1": corner1,
                "corner2": corner2,
                "width": abs(corner2[0] - corner1[0]),
                "height": abs(corner2[1] - corner1[1]),
                "line_count": rect_lines.count if hasattr(rect_lines, 'count') else 4
            }
            
            response = {
                "success": True,
                "message": f"Successfully added rectangle to sketch '{sketch_name}'",
                "geometry_info": rect_info,
                "sketch_info": {
                    "name": sketch_name,
                    "total_curves": sketch.sketchCurves.count,
                    "total_profiles": sketch.profiles.count
                },
                "timestamp": time.time()
            }
            
            self._send_response(201, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to add rectangle to sketch: {str(e)}")
    
    def _handle_sketch_circle(self, request_data):
        """Handle sketch circle endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Get parameters
            sketch_name = request_data.get('sketch_name')
            center = request_data.get('center', [0, 0])
            radius = request_data.get('radius', 5.0)
            
            if not sketch_name:
                self._send_error_response(400, "sketch_name is required")
                return
            
            # Find the sketch by name
            sketch = None
            for i in range(design.rootComponent.sketches.count):
                sk = design.rootComponent.sketches.item(i)
                if sk.name == sketch_name:
                    sketch = sk
                    break
            
            if not sketch:
                self._send_error_response(404, f"Sketch '{sketch_name}' not found")
                return
            
            # Create circle center point
            center_point = adsk.core.Point3D.create(center[0], center[1], 0)
            
            # Add circle to sketch
            circle = sketch.sketchCurves.sketchCircles.addByCenterRadius(center_point, radius)
            
            # Ensure sketch is visible
            sketch.isVisible = True
            
            # Get circle info
            circle_info = {
                "center": center,
                "radius": radius,
                "diameter": radius * 2,
                "circumference": 2 * 3.14159 * radius,
                "area": 3.14159 * radius * radius
            }
            
            response = {
                "success": True,
                "message": f"Successfully added circle to sketch '{sketch_name}'",
                "geometry_info": circle_info,
                "sketch_info": {
                    "name": sketch_name,
                    "total_curves": sketch.sketchCurves.count,
                    "total_profiles": sketch.profiles.count
                },
                "timestamp": time.time()
            }
            
            self._send_response(201, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to add circle to sketch: {str(e)}")
    
    def _handle_finish_sketch(self, request_data):
        """Handle finish sketch endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            # Get parameters
            sketch_name = request_data.get('sketch_name')
            
            if not sketch_name:
                self._send_error_response(400, "sketch_name is required")
                return
            
            # Find the sketch by name
            sketch = None
            for sk in design.rootComponent.sketches:
                if sk.name == sketch_name:
                    sketch = sk
                    break
            
            if not sketch:
                self._send_error_response(404, f"Sketch '{sketch_name}' not found")
                return
            
            # In Fusion 360, sketches don't need explicit "finishing" like some CAD systems
            # Instead, we'll return the current state and mark it as ready for 3D operations
            
            # Get constraint status safely
            constraint_status = "Unknown"
            try:
                # Check if profiles are fully constrained (this may not be available in all API versions)
                if hasattr(sketch, 'areProfilesFullyConstrained'):
                    constraint_status = "Fully Constrained" if sketch.areProfilesFullyConstrained else "Under Constrained"
                elif hasattr(sketch, 'isFullyConstrained'):
                    constraint_status = "Fully Constrained" if sketch.isFullyConstrained else "Under Constrained"
                else:
                    # Fallback: estimate based on sketch state
                    constraint_status = "Ready" if sketch.profiles.count > 0 else "Needs Geometry"
            except:
                constraint_status = "Status Unknown"
            
            # Get plane name safely
            plane_name = "Unknown"
            try:
                if sketch.referencePlane and hasattr(sketch.referencePlane, 'name'):
                    plane_name = sketch.referencePlane.name
                elif hasattr(sketch, 'parentConstructionPlane'):
                    plane_name = "Construction Plane"
                else:
                    plane_name = "XY Plane"
            except:
                plane_name = "Unknown Plane"
            
            sketch_info = {
                "name": sketch_name,
                "curve_count": sketch.sketchCurves.count,
                "profile_count": sketch.profiles.count,
                "constraint_status": constraint_status,
                "plane": plane_name,
                "is_visible": sketch.isVisible
            }
            
            # Check if sketch has profiles (closed regions for extrusion)
            profiles_ready = sketch.profiles.count > 0
            
            response = {
                "success": True,
                "message": f"Sketch '{sketch_name}' is ready for 3D operations" if profiles_ready else f"Sketch '{sketch_name}' completed but has no closed profiles",
                "sketch_info": sketch_info,
                "ready_for_extrusion": profiles_ready,
                "recommendations": [
                    "Use extrude_sketch() to create 3D geometry" if profiles_ready else "Add closed geometry (rectangles, circles) to create extrudable profiles",
                    "Consider adding constraints for precise dimensions",
                    "Check sketch visibility if geometry appears missing"
                ],
                "timestamp": time.time()
            }
            
            self._send_response(200, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to finish sketch: {str(e)}")
    
    def _handle_extrude_sketch(self, request_data):
        """Handle extrude sketch endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            # Get parameters
            sketch_name = request_data.get('sketch_name')
            distance = request_data.get('distance', 10.0)
            direction = request_data.get('direction', 'positive')
            operation = request_data.get('operation', 'new')
            
            if not sketch_name:
                self._send_error_response(400, "sketch_name is required")
                return
            
            if distance <= 0:
                self._send_error_response(400, "distance must be positive")
                return
            
            # Find the sketch by name
            sketch = None
            for sk in design.rootComponent.sketches:
                if sk.name == sketch_name:
                    sketch = sk
                    break
            
            if not sketch:
                self._send_error_response(404, f"Sketch '{sketch_name}' not found")
                return
            
            # Check if sketch has profiles
            if sketch.profiles.count == 0:
                self._send_error_response(400, f"Sketch '{sketch_name}' has no closed profiles to extrude")
                return
            
            # Get the first profile (for now - could be enhanced to select specific profile)
            profile = sketch.profiles.item(0)
            
            # Create extrusion input
            root_comp = design.rootComponent
            extrudes = root_comp.features.extrudeFeatures
            
            # Set operation type
            if operation == "new":
                operation_type = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
            elif operation == "join":
                operation_type = adsk.fusion.FeatureOperations.JoinFeatureOperation
            elif operation == "cut":
                operation_type = adsk.fusion.FeatureOperations.CutFeatureOperation
            elif operation == "intersect":
                operation_type = adsk.fusion.FeatureOperations.IntersectFeatureOperation
            else:
                operation_type = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
            
            ext_input = extrudes.createInput(profile, operation_type)
            
            # Set extrusion distance and direction
            distance_value = adsk.core.ValueInput.createByReal(distance)
            
            if direction == "positive":
                ext_input.setDistanceExtent(False, distance_value)
            elif direction == "negative":
                ext_input.setDistanceExtent(True, distance_value)
            elif direction == "both":
                # Symmetric extrusion
                ext_input.setSymmetricExtent(distance_value, True)
            else:
                # Default to positive
                ext_input.setDistanceExtent(False, distance_value)
            
            # Create the extrusion
            extrude = extrudes.add(ext_input)
            
            # Set feature name
            feature_name = f"Extrude_{sketch_name}"
            extrude.name = feature_name
            
            # Get information about the created feature
            feature_info = {
                "name": feature_name,
                "sketch_name": sketch_name,
                "distance": distance,
                "direction": direction,
                "operation": operation,
                "profile_count": sketch.profiles.count,
                "created_bodies": extrude.bodies.count if hasattr(extrude, 'bodies') else 0
            }
            
            response = {
                "success": True,
                "message": f"Successfully extruded sketch '{sketch_name}' by {distance}mm",
                "feature_info": feature_info,
                "timestamp": time.time()
            }
            
            self._send_response(201, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to extrude sketch: {str(e)}")
    
    def _handle_boolean_union(self, request_data):
        """Handle boolean union endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            # Get parameters
            target_bodies = request_data.get('target_bodies', [])
            tool_bodies = request_data.get('tool_bodies', [])
            keep_tools = request_data.get('keep_tools', False)
            
            if not target_bodies:
                self._send_error_response(400, "target_bodies is required")
                return
            
            if not tool_bodies:
                self._send_error_response(400, "tool_bodies is required")
                return
            
            # Get all bodies in the design
            root_comp = design.rootComponent
            all_bodies = root_comp.bRepBodies
            
            # Find target and tool bodies by name
            target_body_objects = []
            tool_body_objects = []
            
            for body_name in target_bodies:
                body_found = False
                for i in range(all_bodies.count):
                    body = all_bodies.item(i)
                    if body.name == body_name:
                        target_body_objects.append(body)
                        body_found = True
                        break
                if not body_found:
                    self._send_error_response(404, f"Target body '{body_name}' not found")
                    return
            
            for body_name in tool_bodies:
                body_found = False
                for i in range(all_bodies.count):
                    body = all_bodies.item(i)
                    if body.name == body_name:
                        tool_body_objects.append(body)
                        body_found = True
                        break
                if not body_found:
                    self._send_error_response(404, f"Tool body '{body_name}' not found")
                    return
            
            # Create boolean union
            # Use the first target body as the base
            base_body = target_body_objects[0]
            
            # Create collection of tool bodies (including other targets)
            tool_collection = adsk.core.ObjectCollection.create()
            
            # Add other target bodies to tools (they'll be unioned)
            for target_body in target_body_objects[1:]:
                tool_collection.add(target_body)
            
            # Add tool bodies
            for tool_body in tool_body_objects:
                tool_collection.add(tool_body)
            
            # Perform the boolean union
            combine_features = root_comp.features.combineFeatures
            combine_input = combine_features.createInput(base_body, tool_collection)
            combine_input.operation = adsk.fusion.FeatureOperations.JoinFeatureOperation
            combine_input.isKeepToolBodies = keep_tools
            
            combine_feature = combine_features.add(combine_input)
            
            # Get result information
            result_info = {
                "operation": "union",
                "base_body": base_body.name,
                "target_bodies": target_bodies,
                "tool_bodies": tool_bodies,
                "keep_tools": keep_tools,
                "feature_name": combine_feature.name,
                "result_body_count": root_comp.bRepBodies.count
            }
            
            response = {
                "success": True,
                "message": f"Successfully performed boolean union",
                "operation_info": result_info,
                "timestamp": time.time()
            }
            
            self._send_response(201, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to perform boolean union: {str(e)}")
    
    def _handle_boolean_subtract(self, request_data):
        """Handle boolean subtract endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            # Get parameters
            target_bodies = request_data.get('target_bodies', [])
            tool_bodies = request_data.get('tool_bodies', [])
            keep_tools = request_data.get('keep_tools', False)
            
            if not target_bodies:
                self._send_error_response(400, "target_bodies is required")
                return
            
            if not tool_bodies:
                self._send_error_response(400, "tool_bodies is required")
                return
            
            # Similar implementation to union but with CutFeatureOperation
            root_comp = design.rootComponent
            all_bodies = root_comp.bRepBodies
            
            # Find bodies by name (same logic as union)
            target_body_objects = []
            tool_body_objects = []
            
            for body_name in target_bodies:
                body_found = False
                for i in range(all_bodies.count):
                    body = all_bodies.item(i)
                    if body.name == body_name:
                        target_body_objects.append(body)
                        body_found = True
                        break
                if not body_found:
                    self._send_error_response(404, f"Target body '{body_name}' not found")
                    return
            
            for body_name in tool_bodies:
                body_found = False
                for i in range(all_bodies.count):
                    body = all_bodies.item(i)
                    if body.name == body_name:
                        tool_body_objects.append(body)
                        body_found = True
                        break
                if not body_found:
                    self._send_error_response(404, f"Tool body '{body_name}' not found")
                    return
            
            # Perform boolean subtract for each target body
            results = []
            
            for target_body in target_body_objects:
                tool_collection = adsk.core.ObjectCollection.create()
                for tool_body in tool_body_objects:
                    tool_collection.add(tool_body)
                
                combine_features = root_comp.features.combineFeatures
                combine_input = combine_features.createInput(target_body, tool_collection)
                combine_input.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
                combine_input.isKeepToolBodies = keep_tools
                
                combine_feature = combine_features.add(combine_input)
                results.append(combine_feature.name)
            
            response = {
                "success": True,
                "message": f"Successfully performed boolean subtract",
                "operation_info": {
                    "operation": "subtract",
                    "target_bodies": target_bodies,
                    "tool_bodies": tool_bodies,
                    "keep_tools": keep_tools,
                    "features_created": results
                },
                "timestamp": time.time()
            }
            
            self._send_response(201, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to perform boolean subtract: {str(e)}")
    
    def _handle_boolean_intersect(self, request_data):
        """Handle boolean intersect endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            # Similar to subtract but with IntersectFeatureOperation
            target_bodies = request_data.get('target_bodies', [])
            tool_bodies = request_data.get('tool_bodies', [])
            keep_tools = request_data.get('keep_tools', False)
            
            if not target_bodies or not tool_bodies:
                self._send_error_response(400, "Both target_bodies and tool_bodies are required")
                return
            
            # Implementation similar to subtract but with intersect operation
            root_comp = design.rootComponent
            all_bodies = root_comp.bRepBodies
            
            # Find target body
            target_body = None
            for i in range(all_bodies.count):
                body = all_bodies.item(i)
                if body.name == target_bodies[0]:  # Use first target for intersect
                    target_body = body
                    break
            
            if not target_body:
                self._send_error_response(404, f"Target body '{target_bodies[0]}' not found")
                return
            
            # Find tool bodies
            tool_collection = adsk.core.ObjectCollection.create()
            for tool_name in tool_bodies:
                tool_found = False
                for i in range(all_bodies.count):
                    body = all_bodies.item(i)
                    if body.name == tool_name:
                        tool_collection.add(body)
                        tool_found = True
                        break
                if not tool_found:
                    self._send_error_response(404, f"Tool body '{tool_name}' not found")
                    return
            
            # Perform boolean intersect
            combine_features = root_comp.features.combineFeatures
            combine_input = combine_features.createInput(target_body, tool_collection)
            combine_input.operation = adsk.fusion.FeatureOperations.IntersectFeatureOperation
            combine_input.isKeepToolBodies = keep_tools
            
            combine_feature = combine_features.add(combine_input)
            
            response = {
                "success": True,
                "message": f"Successfully performed boolean intersect",
                "operation_info": {
                    "operation": "intersect",
                    "target_body": target_bodies[0],
                    "tool_bodies": tool_bodies,
                    "keep_tools": keep_tools,
                    "feature_name": combine_feature.name
                },
                "timestamp": time.time()
            }
            
            self._send_response(201, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to perform boolean intersect: {str(e)}")
    
    def _handle_list_bodies(self):
        """Handle list bodies endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            root_comp = design.rootComponent
            all_bodies = root_comp.bRepBodies
            
            bodies_list = []
            for i in range(all_bodies.count):
                body = all_bodies.item(i)
                try:
                    # Get body properties safely
                    body_info = {
                        "name": body.name,
                        "volume": 0.0,
                        "area": 0.0,
                        "visible": body.isVisible,
                        "material": "Unknown"
                    }
                    
                    # Get volume safely
                    try:
                        if hasattr(body, 'volume'):
                            body_info["volume"] = body.volume
                    except:
                        pass
                    
                    # Get surface area safely
                    try:
                        if hasattr(body, 'area'):
                            body_info["area"] = body.area
                    except:
                        pass
                    
                    # Get material safely
                    try:
                        if hasattr(body, 'material') and body.material:
                            body_info["material"] = body.material.name
                    except:
                        pass
                    
                    bodies_list.append(body_info)
                except Exception as body_error:
                    # Skip problematic bodies but continue
                    bodies_list.append({
                        "name": f"Body_{i}",
                        "volume": 0.0,
                        "area": 0.0,
                        "visible": True,
                        "material": "Error reading properties",
                        "error": str(body_error)
                    })
            
            response = {
                "success": True,
                "message": f"Found {len(bodies_list)} bodies",
                "bodies": bodies_list,
                "count": len(bodies_list),
                "timestamp": time.time()
            }
            
            self._send_response(200, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to list bodies: {str(e)}")
    
    def _handle_get_body_info(self, request_data):
        """Handle get body info endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            body_name = request_data.get('body_name')
            if not body_name:
                self._send_error_response(400, "body_name is required")
                return
            
            root_comp = design.rootComponent
            all_bodies = root_comp.bRepBodies
            
            # Find the specified body
            target_body = None
            for i in range(all_bodies.count):
                body = all_bodies.item(i)
                if body.name == body_name:
                    target_body = body
                    break
            
            if not target_body:
                self._send_error_response(404, f"Body '{body_name}' not found")
                return
            
            # Get detailed body information
            body_info = {
                "name": target_body.name,
                "volume": 0.0,
                "area": 0.0,
                "visible": target_body.isVisible,
                "material": "Unknown",
                "bounding_box": {},
                "face_count": 0,
                "edge_count": 0,
                "vertex_count": 0
            }
            
            # Get volume safely
            try:
                if hasattr(target_body, 'volume'):
                    body_info["volume"] = target_body.volume
            except:
                pass
            
            # Get surface area safely
            try:
                if hasattr(target_body, 'area'):
                    body_info["area"] = target_body.area
            except:
                pass
            
            # Get material safely
            try:
                if hasattr(target_body, 'material') and target_body.material:
                    body_info["material"] = target_body.material.name
            except:
                pass
            
            # Get bounding box safely
            try:
                if hasattr(target_body, 'boundingBox'):
                    bbox = target_body.boundingBox
                    body_info["bounding_box"] = {
                        "min_point": [bbox.minPoint.x, bbox.minPoint.y, bbox.minPoint.z],
                        "max_point": [bbox.maxPoint.x, bbox.maxPoint.y, bbox.maxPoint.z],
                        "length": bbox.maxPoint.x - bbox.minPoint.x,
                        "width": bbox.maxPoint.y - bbox.minPoint.y,
                        "height": bbox.maxPoint.z - bbox.minPoint.z
                    }
            except:
                pass
            
            # Get topology counts safely
            try:
                if hasattr(target_body, 'faces'):
                    body_info["face_count"] = target_body.faces.count
            except:
                pass
            
            try:
                if hasattr(target_body, 'edges'):
                    body_info["edge_count"] = target_body.edges.count
            except:
                pass
            
            try:
                if hasattr(target_body, 'vertices'):
                    body_info["vertex_count"] = target_body.vertices.count
            except:
                pass
            
            response = {
                "success": True,
                "message": f"Body information for '{body_name}'",
                "body": body_info,
                "timestamp": time.time()
            }
            
            self._send_response(200, response)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to get body info: {str(e)}")
    
    def _handle_debug_test(self):
        """Handle debug test endpoint - simple Fusion 360 API connectivity test."""
        try:
            # Test basic Fusion 360 connectivity
            app = adsk.core.Application.get()
            design = app.activeProduct
            doc = app.activeDocument
            
            # Simple response
            response = {
                "success": True,
                "message": "Bridge is connected to Fusion 360 API",
                "fusion_version": app.version if hasattr(app, 'version') else "Unknown",
                "has_active_product": design is not None,
                "has_active_document": doc is not None,
                "document_name": doc.name if doc and hasattr(doc, 'name') else None,
                "product_type": type(design).__name__ if design else None,
                "timestamp": time.time()
            }
            
            self._send_response(200, response)
            
        except Exception as e:
            self._send_error_response(500, f"Debug test failed: {str(e)}")
    
    def log_message(self, format, *args):
        """Override log_message to provide custom logging."""
        # Log important requests but reduce spam
        message = format % args
        if any(endpoint in message for endpoint in ['/status', '/create/', 'POST', 'GET /', 'OPTIONS']):
            # These are useful to log
            timestamp = time.strftime('%H:%M:%S')
            client_ip = self.client_address[0]
            # Note: In production Fusion 360, console output may not be visible
            # This logging is mainly for development/debugging
            pass


def start_server():
    """Start the HTTP server in a separate thread."""
    global server, server_running
    
    try:
        # Log binding details
        bind_address = SERVER_HOST if SERVER_HOST != '0.0.0.0' else 'all interfaces'
        if ui:
            ui.messageBox(f'Starting MCP Bridge server on {bind_address}:{SERVER_PORT}...')
        
        # Create and configure server
        server = HTTPServer((SERVER_HOST, SERVER_PORT), FusionAPIHandler)
        server_running = True
        
        # Get actual binding info
        actual_host, actual_port = server.server_address
        
        # Log successful binding
        success_msg = f'MCP Bridge server started successfully!\n'
        success_msg += f'Listening on: {actual_host}:{actual_port}\n'
        success_msg += f'Local access: http://localhost:{actual_port}\n'
        success_msg += f'WSL access: http://<windows_ip>:{actual_port}\n'
        success_msg += f'Security: Only local network connections allowed'
        
        if ui:
            ui.messageBox(success_msg)
        
        # Start serving with proper shutdown handling
        try:
            server.serve_forever()
        except Exception as serve_error:
            # Server was shut down gracefully or encountered an error
            pass
        finally:
            # Ensure cleanup
            server_running = False
            if server:
                try:
                    server.server_close()
                except:
                    pass
        
    except OSError as e:
        server_running = False
        error_msg = f'Failed to bind to {SERVER_HOST}:{SERVER_PORT}\n'
        
        if e.errno == 10048 or 'already in use' in str(e).lower():
            error_msg += f'Port {SERVER_PORT} is already in use.\n'
            error_msg += 'Please close other applications using this port or change SERVER_PORT.'
        elif e.errno == 10013 or 'permission denied' in str(e).lower():
            error_msg += 'Permission denied. Try running Fusion 360 as administrator.'
        else:
            error_msg += f'Network error: {str(e)}'
            
        if ui:
            ui.messageBox(error_msg)
            
    except Exception as e:
        server_running = False
        error_msg = f'Unexpected error starting server: {str(e)}\n'
        error_msg += f'Please check the Fusion 360 console for details.'
        
        if ui:
            ui.messageBox(error_msg)


def stop_server():
    """Stop the HTTP server gracefully."""
    global server, server_running, server_thread
    
    try:
        # Set the flag first to signal shutdown
        server_running = False
        
        if server:
            try:
                # Shutdown the server gracefully
                server.shutdown()
            except Exception:
                # Shutdown may fail if server is already stopped
                pass
            
            try:
                # Close the server socket
                server.server_close()
            except Exception:
                # Socket may already be closed
                pass
            
            # Clear the server reference
            server = None
        
        # Wait for server thread to finish
        if server_thread and server_thread.is_alive():
            try:
                server_thread.join(timeout=3)  # Reasonable timeout
                if server_thread.is_alive():
                    # Thread is still alive, but we'll continue anyway
                    # Don't force-kill threads as it can cause issues
                    pass
            except Exception:
                # Join may fail, but we'll continue
                pass
        
        # Clear thread reference
        server_thread = None
        
        # Add small delay to ensure cleanup
        import time
        time.sleep(0.1)
        
        # Don't show UI message during Fusion 360 shutdown to avoid hangs
        # Only show if UI is still responsive
        try:
            if ui and hasattr(ui, 'messageBox'):
                ui.messageBox('MCP Bridge server stopped')
        except:
            # UI may not be available during shutdown
            pass
            
    except Exception as e:
        # Log error but don't re-raise to avoid hanging Fusion 360
        try:
            if ui and hasattr(ui, 'messageBox'):
                ui.messageBox(f'Error during server shutdown: {str(e)}')
        except:
            # Even error reporting may fail during shutdown
            pass


def run(context):
    """Entry point for the add-in."""
    global app, ui, server_thread, server, server_running
    
    try:
        # Reset global state for clean initialization
        app = None
        ui = None
        server = None
        server_thread = None
        server_running = False
        
        # Initialize Fusion 360 objects
        app = adsk.core.Application.get()
        ui = app.userInterface
        
        # Check if we're already running (shouldn't happen, but safety check)
        if server_running or server or (server_thread and server_thread.is_alive()):
            ui.messageBox('MCP Bridge appears to already be running. Please stop it first.')
            return
        
        # Check if port is available on all interfaces
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            # Test binding to the actual interface we'll use
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((SERVER_HOST, SERVER_PORT))
            sock.close()
            
            # Small delay to ensure socket is fully released
            import time
            time.sleep(0.1)
            
            # Log pre-start info
            startup_msg = f'MCP Bridge initialization:\n'
            startup_msg += f'Configured to bind: {SERVER_HOST}:{SERVER_PORT}\n'
            startup_msg += f'Security: Local networks only\n'
            startup_msg += f'WSL compatibility: Enabled'
            
            ui.messageBox(startup_msg)
            
        except OSError as e:
            error_msg = f'Cannot start MCP Bridge server:\n'
            
            if e.errno == 10048 or 'already in use' in str(e).lower():
                error_msg += f'Port {SERVER_PORT} is already in use.\n'
                error_msg += 'Please close other applications using this port.\n'
                error_msg += 'Or change SERVER_PORT in MCP_Bridge.py'
            elif e.errno == 10013 or 'permission denied' in str(e).lower():
                error_msg += 'Permission denied binding to port.\n'
                error_msg += 'Try running Fusion 360 as administrator.'
            else:
                error_msg += f'Network error: {str(e)}'
                
            ui.messageBox(error_msg)
            return
        
        # Start server in background thread
        # Set daemon=True so thread doesn't prevent Fusion 360 from closing
        server_thread = threading.Thread(target=start_server, daemon=True)
        server_thread.start()
        
    except Exception as e:
        if ui:
            ui.messageBox(f'Failed to initialize MCP Bridge: {str(e)}')


def stop(context):
    """Called when the add-in is stopped."""
    global server, server_running, server_thread, app, ui
    
    try:
        # Force immediate shutdown flag
        server_running = False
        
        # Stop the server without UI messages to avoid hangs
        if server:
            try:
                server.shutdown()
                server.server_close()
            except:
                pass
            server = None
        
        # Don't wait too long for thread during shutdown
        if server_thread and server_thread.is_alive():
            try:
                server_thread.join(timeout=1)  # Quick timeout during shutdown
            except:
                pass
        
        # Reset all global variables for clean re-initialization
        server = None
        server_thread = None
        server_running = False
        app = None
        ui = None
        
        # Don't show UI messages during Fusion 360 shutdown to prevent hangs
        # The add-in will be stopped silently
        
    except Exception as e:
        # Suppress all errors during shutdown to prevent Fusion 360 hangs
        pass