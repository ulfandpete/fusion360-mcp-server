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
                    "/create/extrude - Create an extrusion feature"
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
            
            status = {
                "server_status": "running",
                "fusion360_status": "active",
                "active_design": design.name if design else None,
                "design_type": type(design).__name__ if design else None,
                "version": app.version,
                "timestamp": time.time()
            }
            
            self._send_response(200, status)
            
        except Exception as e:
            self._send_error_response(500, f"Failed to get status: {str(e)}")
    
    def _handle_design_info(self):
        """Handle design info endpoint."""
        try:
            app = adsk.core.Application.get()
            design = app.activeProduct
            
            if not design:
                self._send_error_response(404, "No active design")
                return
            
            # Get design information
            info = {
                "name": design.name,
                "type": type(design).__name__,
                "units": design.unitsManager.defaultLengthUnits,
                "component_count": design.rootComponent.allComponents.count,
                "sketch_count": design.rootComponent.sketches.count,
                "feature_count": design.rootComponent.features.count,
                "timeline_count": design.timeline.count,
                "timestamp": time.time()
            }
            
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
                self._send_error_response(404, "No active design")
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
        
        # Start serving
        server.serve_forever()
        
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
    """Stop the HTTP server."""
    global server, server_running, server_thread
    
    if server:
        server_running = False
        server.shutdown()
        server.server_close()
        server = None
        
        if server_thread and server_thread.is_alive():
            server_thread.join(timeout=2)
        
        if ui:
            ui.messageBox('MCP Bridge server stopped')


def run(context):
    """Entry point for the add-in."""
    global app, ui, server_thread
    
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        
        # Check if port is available on all interfaces
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            # Test binding to the actual interface we'll use
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((SERVER_HOST, SERVER_PORT))
            sock.close()
            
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
        server_thread = threading.Thread(target=start_server, daemon=True)
        server_thread.start()
        
    except Exception as e:
        if ui:
            ui.messageBox(f'Failed to initialize MCP Bridge: {str(e)}')


def stop(context):
    """Called when the add-in is stopped."""
    try:
        stop_server()
        
        if ui:
            ui.messageBox('MCP Bridge add-in stopped')
            
    except Exception as e:
        if ui:
            ui.messageBox(f'Error stopping MCP Bridge: {str(e)}')