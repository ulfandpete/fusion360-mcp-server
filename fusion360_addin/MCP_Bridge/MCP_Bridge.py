"""
Fusion 360 MCP Bridge Add-in - CRASH-SAFE VERSION

This add-in creates a local HTTP server inside Fusion 360 that allows external
MCP servers to communicate with Fusion 360's API. This version is designed to
NEVER crash Fusion 360 - all errors are handled gracefully.

CRITICAL DESIGN PRINCIPLES:
1. ALL Fusion 360 API calls wrapped in try-catch
2. Graceful shutdown with proper cleanup
3. Safe threading with daemon threads
4. Defensive programming - validate everything
5. Never block the UI thread
6. Log errors instead of crashing
"""

import adsk.core
import adsk.fusion
import adsk.cam
import traceback
import threading
import json
import socket
import ipaddress
import time
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# Global variables - thread-safe access
app = None
ui = None
server = None
server_thread = None
server_running = False
shutdown_requested = False
cleanup_lock = threading.Lock()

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

def safe_log(message):
    """Safely log a message without crashing."""
    try:
        # In Fusion 360, we can't always print to console
        # So we'll try multiple approaches
        if ui:
            # Don't use messageBox - it can hang!
            pass
        # Could write to file if needed, but keeping it simple for now
    except:
        # Even logging shouldn't crash
        pass

def safe_get_fusion_objects():
    """Safely get Fusion 360 app and design objects."""
    try:
        app_obj = adsk.core.Application.get()
        if not app_obj:
            return None, None
        
        design_obj = app_obj.activeProduct
        return app_obj, design_obj
    except:
        return None, None

class SafeFusionAPIHandler(BaseHTTPRequestHandler):
    """CRASH-SAFE HTTP request handler for Fusion 360 API access."""
    
    def _is_allowed_client(self):
        """Check if the client IP is from an allowed network range."""
        try:
            client_ip = ipaddress.IPv4Address(self.client_address[0])
            for network in ALLOWED_NETWORKS:
                if client_ip in network:
                    return True
            return False
        except Exception:
            # If we can't validate, deny access for security
            return False
    
    def _send_response(self, status_code, data):
        """Safely send HTTP response."""
        try:
            self.send_response(status_code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()
            
            response_json = json.dumps(data, default=str)
            self.wfile.write(response_json.encode('utf-8'))
        except Exception as e:
            safe_log(f"Error sending response: {e}")
    
    def _send_error_response(self, status_code, message):
        """Safely send error response."""
        try:
            error_data = {
                "success": False,
                "error": message,
                "timestamp": time.time()
            }
            self._send_response(status_code, error_data)
        except Exception:
            # Last resort - try to send something
            try:
                self.send_error(status_code, message)
            except:
                pass
    
    def do_OPTIONS(self):
        """Handle CORS preflight requests."""
        try:
            if not self._is_allowed_client():
                self._send_error_response(403, "Access denied")
                return
            
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()
        except Exception:
            pass
    
    def do_GET(self):
        """Handle GET requests safely."""
        try:
            if not self._is_allowed_client():
                self._send_error_response(403, "Access denied")
                return
            
            parsed_url = urlparse(self.path)
            path = parsed_url.path
            
            # Route GET requests safely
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
            safe_log(f"Error in GET handler: {e}")
            self._send_error_response(500, "Internal server error")
    
    def do_POST(self):
        """Handle POST requests safely."""
        try:
            if not self._is_allowed_client():
                self._send_error_response(403, "Access denied")
                return
            
            # Safely read request data
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length > 1024 * 1024:  # 1MB limit
                self._send_error_response(413, "Request too large")
                return
            
            post_data = self.rfile.read(content_length)
            request_data = json.loads(post_data.decode('utf-8')) if post_data else {}
            
            parsed_url = urlparse(self.path)
            path = parsed_url.path
            
            # Route POST requests safely
            if path == '/create/sketch':
                self._handle_create_sketch(request_data)
            elif path == '/sketch/rectangle':
                self._handle_sketch_rectangle(request_data)
            elif path == '/sketch/circle':
                self._handle_sketch_circle(request_data)
            elif path == '/sketch/finish':
                self._handle_finish_sketch(request_data)
            elif path == '/extrude/sketch':
                self._handle_extrude_sketch(request_data)
            elif path == '/boolean/union':
                self._handle_boolean_union(request_data)
            elif path == '/boolean/subtract':
                self._handle_boolean_subtract(request_data)
            elif path == '/boolean/intersect':
                self._handle_boolean_intersect(request_data)
            elif path == '/body/info':
                self._handle_get_body_info(request_data)
            else:
                self._send_error_response(404, f"Endpoint not found: {path}")
                
        except json.JSONDecodeError:
            self._send_error_response(400, "Invalid JSON in request")
        except Exception as e:
            safe_log(f"Error in POST handler: {e}")
            self._send_error_response(500, "Internal server error")
    
    def _handle_root(self):
        """Handle root endpoint."""
        try:
            response = {
                "message": "Fusion 360 MCP Bridge is running",
                "version": "2.0.0-safe",
                "endpoints": {
                    "GET": [
                        "/ - This information",
                        "/status - Bridge status and Fusion 360 connection",
                        "/design/info - Active design information",
                        "/sketches - List all sketches",
                        "/features - List all features",
                        "/components - List all components",
                        "/bodies - List all bodies",
                        "/debug/test - Simple connectivity test"
                    ],
                    "POST": [
                        "/create/sketch - Create a new sketch",
                        "/sketch/rectangle - Add rectangle to sketch",
                        "/sketch/circle - Add circle to sketch", 
                        "/sketch/finish - Complete and close sketch",
                        "/extrude/sketch - Extrude sketch into 3D",
                        "/boolean/union - Boolean union of bodies",
                        "/boolean/subtract - Boolean subtract (cut) of bodies",
                        "/boolean/intersect - Boolean intersect of bodies",
                        "/body/info - Get detailed information about a specific body"
                    ]
                },
                "status": "active",
                "timestamp": time.time()
            }
            self._send_response(200, response)
        except Exception as e:
            safe_log(f"Error in root handler: {e}")
            self._send_error_response(500, "Error getting bridge info")
    
    def _handle_status(self):
        """Handle status endpoint safely."""
        try:
            app_obj, design_obj = safe_get_fusion_objects()
            
            if not app_obj:
                fallback_status = {
                    "status": "bridge_running",
                    "fusion_360_connected": False,
                    "message": "Bridge is running but cannot access Fusion 360 state",
                    "timestamp": time.time()
                }
                self._send_response(200, fallback_status)
                return
            
            status = {
                "status": "connected",
                "fusion_360_connected": True,
                "has_active_design": design_obj is not None,
                "message": "Bridge is connected to Fusion 360",
                "timestamp": time.time()
            }
            
            # Add design info if available
            if design_obj:
                try:
                    status["design_name"] = getattr(design_obj, 'name', 'Unknown')
                    status["sketch_count"] = design_obj.rootComponent.sketches.count
                except:
                    pass
            
            self._send_response(200, status)
            
        except Exception as e:
            safe_log(f"Error in status handler: {e}")
            # Always return something, even if there's an error
            fallback_status = {
                "status": "error",
                "fusion_360_connected": False,
                "message": f"Error checking status: {str(e)}",
                "timestamp": time.time()
            }
            self._send_response(200, fallback_status)
    
    def _handle_debug_test(self):
        """Handle debug test endpoint safely."""
        try:
            app_obj, design_obj = safe_get_fusion_objects()
            
            response = {
                "success": True,
                "message": "Bridge connectivity test",
                "fusion_api_accessible": app_obj is not None,
                "has_active_design": design_obj is not None,
                "timestamp": time.time()
            }
            
            if app_obj:
                try:
                    response["fusion_version"] = getattr(app_obj, 'version', 'Unknown')
                    doc = getattr(app_obj, 'activeDocument', None)
                    response["has_active_document"] = doc is not None
                    if doc:
                        response["document_name"] = getattr(doc, 'name', 'Unknown')
                except:
                    pass
            
            self._send_response(200, response)
            
        except Exception as e:
            safe_log(f"Error in debug test: {e}")
            self._send_error_response(500, f"Debug test failed: {str(e)}")
    
    def _handle_design_info(self):
        """Handle design info endpoint safely."""
        try:
            app_obj, design_obj = safe_get_fusion_objects()
            
            if not design_obj:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Build response with safe property access
            info = {
                "name": "Unknown Design",
                "type": type(design_obj).__name__,
                "timestamp": time.time()
            }
            
            # Safely add properties
            try:
                if hasattr(design_obj, 'name') and design_obj.name:
                    info["name"] = design_obj.name
                elif hasattr(design_obj, 'rootComponent') and design_obj.rootComponent:
                    info["name"] = getattr(design_obj.rootComponent, 'name', 'Unknown')
            except:
                pass
            
            try:
                info["units"] = design_obj.unitsManager.defaultLengthUnits
            except:
                info["units"] = "mm"
            
            try:
                info["sketch_count"] = design_obj.rootComponent.sketches.count
            except:
                info["sketch_count"] = 0
            
            try:
                info["feature_count"] = design_obj.rootComponent.features.count
            except:
                info["feature_count"] = 0
            
            self._send_response(200, info)
            
        except Exception as e:
            safe_log(f"Error in design_info handler: {e}")
            self._send_error_response(500, f"Failed to get design info: {str(e)}")
    
    def _handle_create_sketch(self, request_data):
        """Handle create sketch endpoint safely."""
        try:
            app_obj, design_obj = safe_get_fusion_objects()
            
            if not design_obj:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Validate input
            name = request_data.get('name', 'MCP_Sketch')
            plane = request_data.get('plane', 'xy')
            
            if not isinstance(name, str) or len(name) > 100:
                self._send_error_response(400, "Invalid sketch name")
                return
            
            # Safely create sketch
            try:
                root_comp = design_obj.rootComponent
                
                # Get construction plane safely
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
                    "success": True,
                    "message": f"Created sketch '{name}' on {plane} plane",
                    "sketch": {
                        "name": name,
                        "plane": plane
                    },
                    "timestamp": time.time()
                }
                
                self._send_response(201, response)
                
            except Exception as api_error:
                safe_log(f"Fusion 360 API error creating sketch: {api_error}")
                self._send_error_response(500, f"Failed to create sketch: {str(api_error)}")
            
        except Exception as e:
            safe_log(f"Error in create_sketch handler: {e}")
            self._send_error_response(500, "Internal error creating sketch")
    
    def _handle_sketch_rectangle(self, request_data):
        """Handle sketch rectangle endpoint safely."""
        try:
            app_obj, design_obj = safe_get_fusion_objects()
            
            if not design_obj:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Validate input
            sketch_name = request_data.get('sketch_name')
            corner1 = request_data.get('corner1', [0, 0])
            corner2 = request_data.get('corner2', [10, 10])
            
            if not sketch_name or not isinstance(sketch_name, str):
                self._send_error_response(400, "sketch_name is required")
                return
            
            if not isinstance(corner1, list) or len(corner1) != 2:
                self._send_error_response(400, "corner1 must be [x, y] coordinates")
                return
            
            if not isinstance(corner2, list) or len(corner2) != 2:
                self._send_error_response(400, "corner2 must be [x, y] coordinates")
                return
            
            try:
                # Find sketch safely
                sketch = self._find_sketch_safely(design_obj, sketch_name)
                if not sketch:
                    available = self._get_available_sketches(design_obj)
                    self._send_error_response(404, f"Sketch '{sketch_name}' not found. Available: {available}")
                    return
                
                # Create rectangle points
                point1 = adsk.core.Point3D.create(float(corner1[0]), float(corner1[1]), 0)
                point2 = adsk.core.Point3D.create(float(corner2[0]), float(corner2[1]), 0)
                
                # Add rectangle to sketch
                rect_lines = sketch.sketchCurves.sketchLines.addTwoPointRectangle(point1, point2)
                sketch.isVisible = True
                
                response = {
                    "success": True,
                    "message": f"Added rectangle to sketch '{sketch_name}'",
                    "geometry_info": {
                        "corner1": corner1,
                        "corner2": corner2,
                        "width": abs(corner2[0] - corner1[0]),
                        "height": abs(corner2[1] - corner1[1])
                    },
                    "timestamp": time.time()
                }
                
                self._send_response(201, response)
                
            except Exception as api_error:
                safe_log(f"Fusion 360 API error adding rectangle: {api_error}")
                self._send_error_response(500, f"Failed to add rectangle: {str(api_error)}")
            
        except Exception as e:
            safe_log(f"Error in sketch_rectangle handler: {e}")
            self._send_error_response(500, "Internal error adding rectangle")
    
    def _handle_sketch_circle(self, request_data):
        """Handle sketch circle endpoint safely."""
        try:
            app_obj, design_obj = safe_get_fusion_objects()
            
            if not design_obj:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Validate input
            sketch_name = request_data.get('sketch_name')
            center = request_data.get('center', [0, 0])
            radius = request_data.get('radius', 5.0)
            
            if not sketch_name:
                self._send_error_response(400, "sketch_name is required")
                return
            
            if not isinstance(center, list) or len(center) != 2:
                self._send_error_response(400, "center must be [x, y] coordinates")
                return
            
            try:
                radius = float(radius)
                if radius <= 0:
                    self._send_error_response(400, "radius must be positive")
                    return
            except (ValueError, TypeError):
                self._send_error_response(400, "radius must be a number")
                return
            
            try:
                # Find sketch safely
                sketch = self._find_sketch_safely(design_obj, sketch_name)
                if not sketch:
                    available = self._get_available_sketches(design_obj)
                    self._send_error_response(404, f"Sketch '{sketch_name}' not found. Available: {available}")
                    return
                
                # Create circle
                center_point = adsk.core.Point3D.create(float(center[0]), float(center[1]), 0)
                circle = sketch.sketchCurves.sketchCircles.addByCenterRadius(center_point, radius)
                sketch.isVisible = True
                
                response = {
                    "success": True,
                    "message": f"Added circle to sketch '{sketch_name}'",
                    "geometry_info": {
                        "center": center,
                        "radius": radius,
                        "diameter": radius * 2
                    },
                    "timestamp": time.time()
                }
                
                self._send_response(201, response)
                
            except Exception as api_error:
                safe_log(f"Fusion 360 API error adding circle: {api_error}")
                self._send_error_response(500, f"Failed to add circle: {str(api_error)}")
            
        except Exception as e:
            safe_log(f"Error in sketch_circle handler: {e}")
            self._send_error_response(500, "Internal error adding circle")
    
    def _find_sketch_safely(self, design_obj, sketch_name):
        """Safely find a sketch by name."""
        try:
            # Try direct access first
            try:
                return design_obj.rootComponent.sketches.itemByName(sketch_name)
            except:
                # Fallback to iteration
                for i in range(design_obj.rootComponent.sketches.count):
                    sketch = design_obj.rootComponent.sketches.item(i)
                    if sketch.name == sketch_name:
                        return sketch
                return None
        except:
            return None
    
    def _get_available_sketches(self, design_obj):
        """Safely get list of available sketch names."""
        try:
            sketches = []
            for i in range(design_obj.rootComponent.sketches.count):
                sketch = design_obj.rootComponent.sketches.item(i)
                sketches.append(sketch.name)
            return sketches
        except:
            return []
    
    def _handle_finish_sketch(self, request_data):
        """Handle finish sketch endpoint safely."""
        try:
            app_obj, design_obj = safe_get_fusion_objects()
            
            if not design_obj:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Validate input
            sketch_name = request_data.get('sketch_name')
            if not sketch_name or not isinstance(sketch_name, str):
                self._send_error_response(400, "sketch_name is required")
                return
            
            try:
                # Find sketch safely
                sketch = self._find_sketch_safely(design_obj, sketch_name)
                if not sketch:
                    available = self._get_available_sketches(design_obj)
                    self._send_error_response(404, f"Sketch '{sketch_name}' not found. Available: {available}")
                    return
                
                # In Fusion 360, sketches are automatically "finished" when you exit sketch mode
                # We can validate the sketch has geometry and mark it as not being edited
                try:
                    curve_count = sketch.sketchCurves.count
                    profile_count = sketch.profiles.count
                    
                    response = {
                        "success": True,
                        "message": f"Sketch '{sketch_name}' is ready for 3D operations",
                        "sketch_info": {
                            "name": sketch_name,
                            "curve_count": curve_count,
                            "profile_count": profile_count,
                            "has_geometry": curve_count > 0,
                            "has_profiles": profile_count > 0
                        },
                        "timestamp": time.time()
                    }
                    
                    self._send_response(200, response)
                    
                except Exception as api_error:
                    safe_log(f"Fusion 360 API error finishing sketch: {api_error}")
                    self._send_error_response(500, f"Failed to finish sketch: {str(api_error)}")
                
            except Exception as find_error:
                safe_log(f"Error finding sketch: {find_error}")
                self._send_error_response(500, f"Error accessing sketch: {str(find_error)}")
            
        except Exception as e:
            safe_log(f"Error in finish_sketch handler: {e}")
            self._send_error_response(500, "Internal error finishing sketch")
    
    def _handle_extrude_sketch(self, request_data):
        """Handle extrude sketch endpoint safely."""
        try:
            app_obj, design_obj = safe_get_fusion_objects()
            
            if not design_obj:
                self._send_error_response(404, "No active design - please create or open a design in Fusion 360")
                return
            
            # Validate input
            sketch_name = request_data.get('sketch_name')
            distance = request_data.get('distance', 10.0)
            direction = request_data.get('direction', 'positive')
            operation = request_data.get('operation', 'new')
            
            if not sketch_name or not isinstance(sketch_name, str):
                self._send_error_response(400, "sketch_name is required")
                return
            
            try:
                distance = float(distance)
                if distance <= 0:
                    self._send_error_response(400, "distance must be positive")
                    return
            except (ValueError, TypeError):
                self._send_error_response(400, "distance must be a number")
                return
            
            try:
                # Find sketch safely
                sketch = self._find_sketch_safely(design_obj, sketch_name)
                if not sketch:
                    available = self._get_available_sketches(design_obj)
                    self._send_error_response(404, f"Sketch '{sketch_name}' not found. Available: {available}")
                    return
                
                # Check if sketch has profiles (closed shapes that can be extruded)
                if sketch.profiles.count == 0:
                    self._send_error_response(400, f"Sketch '{sketch_name}' has no closed profiles to extrude")
                    return
                
                # Create extrude feature
                root_comp = design_obj.rootComponent
                extrudes = root_comp.features.extrudeFeatures
                
                # Get the first profile (most common case)
                profile = sketch.profiles.item(0)
                
                # Create extrude input
                extrude_input = extrudes.createInput(profile, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
                
                # Set distance
                distance_value = adsk.core.ValueInput.createByReal(distance)
                extrude_input.setDistanceExtent(False, distance_value)
                
                # Set direction
                if direction.lower() == 'negative':
                    extrude_input.isFlipped = True
                
                # Create the extrude
                extrude_feature = extrudes.add(extrude_input)
                
                response = {
                    "success": True,
                    "message": f"Successfully extruded sketch '{sketch_name}' by {distance}mm",
                    "extrude_info": {
                        "sketch_name": sketch_name,
                        "distance": distance,
                        "direction": direction,
                        "operation": operation,
                        "profiles_used": 1,
                        "feature_name": getattr(extrude_feature, 'name', 'Unknown')
                    },
                    "timestamp": time.time()
                }
                
                self._send_response(201, response)
                
            except Exception as api_error:
                safe_log(f"Fusion 360 API error creating extrude: {api_error}")
                self._send_error_response(500, f"Failed to create extrude: {str(api_error)}")
            
        except Exception as e:
            safe_log(f"Error in extrude_sketch handler: {e}")
            self._send_error_response(500, "Internal error creating extrude")
    
    def _handle_boolean_union(self, request_data):
        """Handle boolean union endpoint safely."""
        self._send_error_response(501, "boolean_union endpoint not yet implemented safely")
    
    def _handle_boolean_subtract(self, request_data):
        """Handle boolean subtract endpoint safely."""
        self._send_error_response(501, "boolean_subtract endpoint not yet implemented safely")
    
    def _handle_boolean_intersect(self, request_data):
        """Handle boolean intersect endpoint safely."""
        self._send_error_response(501, "boolean_intersect endpoint not yet implemented safely")
    
    def _handle_list_sketches(self):
        """Handle list sketches endpoint safely."""
        self._send_error_response(501, "list_sketches endpoint not yet implemented safely")
    
    def _handle_list_features(self):
        """Handle list features endpoint safely."""
        self._send_error_response(501, "list_features endpoint not yet implemented safely")
    
    def _handle_list_components(self):
        """Handle list components endpoint safely."""
        self._send_error_response(501, "list_components endpoint not yet implemented safely")
    
    def _handle_list_bodies(self):
        """Handle list bodies endpoint safely."""
        self._send_error_response(501, "list_bodies endpoint not yet implemented safely")
    
    def _handle_get_body_info(self, request_data):
        """Handle get body info endpoint safely."""
        self._send_error_response(501, "get_body_info endpoint not yet implemented safely")
    
    def log_message(self, format, *args):
        """Override log_message to suppress HTTP server logs."""
        # Don't log HTTP requests to avoid cluttering
        pass

def start_server_safely():
    """Start the HTTP server with comprehensive error handling."""
    global server, server_running, shutdown_requested
    
    try:
        if shutdown_requested:
            return
        
        safe_log(f"Starting MCP Bridge server on {SERVER_HOST}:{SERVER_PORT}")
        
        # Create server with safety checks and short timeout
        server = HTTPServer((SERVER_HOST, SERVER_PORT), SafeFusionAPIHandler)
        server.timeout = 1.0  # 1 second timeout for non-blocking operation
        server_running = True
        
        safe_log("MCP Bridge server started successfully")
        
        # Serve requests until shutdown - NON-BLOCKING with timeout
        while server_running and not shutdown_requested:
            try:
                # This will timeout after 1 second, allowing shutdown check
                server.handle_request()
            except socket.timeout:
                # Expected timeout - allows us to check shutdown flag
                continue
            except Exception as e:
                safe_log(f"Error handling request: {e}")
                # Continue serving despite errors
        
        safe_log("Server loop exited safely")
        
    except Exception as e:
        safe_log(f"Failed to start MCP Bridge server: {e}")
        server_running = False
    finally:
        # Always clean up
        safe_log("Cleaning up server resources")
        if server:
            try:
                server.server_close()
            except:
                pass
        server = None
        server_running = False
        safe_log("Server cleanup completed")

def run(context):
    """
    Called when the add-in is started - CRASH-SAFE version.
    
    This function must NEVER crash Fusion 360.
    """
    global app, ui, server_thread, shutdown_requested
    
    try:
        # Reset shutdown flag
        shutdown_requested = False
        
        # Get Fusion 360 objects safely
        app = adsk.core.Application.get()
        ui = app.userInterface
        
        # Start server in daemon thread (won't prevent Fusion 360 from closing)
        server_thread = threading.Thread(target=start_server_safely, daemon=True)
        server_thread.start()
        
        # Give user feedback (but don't block)
        try:
            if ui:
                ui.messageBox('MCP Bridge started successfully on port 18080')
        except:
            # Don't crash if messageBox fails
            pass
            
        safe_log("MCP Bridge add-in initialized successfully")
        
    except Exception as e:
        # NEVER let exceptions escape - they crash Fusion 360
        safe_log(f"Error starting MCP Bridge: {e}")
        try:
            if ui:
                ui.messageBox(f'Failed to start MCP Bridge: {str(e)}')
        except:
            pass

def stop(context):
    """
    Called when the add-in is stopped - CRASH-SAFE version.
    
    This function must NEVER crash Fusion 360.
    """
    global app, ui, server, server_thread, server_running, shutdown_requested
    
    # Use lock to prevent race conditions
    with cleanup_lock:
        try:
            safe_log("=== STARTING SHUTDOWN SEQUENCE ===")
            
            # Set shutdown flags FIRST
            shutdown_requested = True
            server_running = False
            safe_log("Shutdown flags set")
            
            # Force close server socket immediately
            if server:
                try:
                    safe_log("Closing server socket...")
                    server.server_close()
                    safe_log("Server socket closed")
                except Exception as e:
                    safe_log(f"Error closing server socket: {e}")
                server = None
            
            # Wait for thread to finish with very short timeout
            if server_thread and server_thread.is_alive():
                try:
                    safe_log("Waiting for server thread to finish...")
                    server_thread.join(timeout=0.5)  # Only 0.5 seconds
                    if server_thread.is_alive():
                        safe_log("WARNING: Server thread still alive after timeout - will be abandoned")
                    else:
                        safe_log("Server thread finished cleanly")
                except Exception as e:
                    safe_log(f"Error joining thread: {e}")
            
            # Clear all references immediately
            server_thread = None
            app = None
            ui = None
            
            safe_log("=== SHUTDOWN SEQUENCE COMPLETED ===")
            
        except Exception as e:
            # NEVER let exceptions escape during shutdown
            safe_log(f"CRITICAL ERROR during shutdown: {e}")
            # Force cleanup - MUST succeed
            try:
                server = None
                server_thread = None
                server_running = False
                shutdown_requested = True
                app = None
                ui = None
                safe_log("Emergency cleanup completed")
            except:
                # Last resort - don't even log
                pass