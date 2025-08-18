"""
Fusion 360 API integration module.

This module handles connection checking, process detection, and communication
with Fusion 360. Due to Fusion 360's API limitations, external applications
must use process detection and HTTP communication with internal scripts.
"""

import logging
import platform
import psutil
import requests
import subprocess
import socket
import re
import time
import json
from dataclasses import dataclass
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)

# Create specialized bridge logger
bridge_logger = logging.getLogger(f"{__name__}.bridge")
timing_logger = logging.getLogger(f"{__name__}.timing")


@dataclass
class Fusion360Connection:
    """Represents a Fusion 360 connection status."""
    is_running: bool
    process_id: Optional[int] = None
    process_name: Optional[str] = None
    version: Optional[str] = None
    install_path: Optional[str] = None
    http_endpoint_available: bool = False
    http_endpoint_port: Optional[int] = None


class Fusion360Manager:
    """
    Manages Fusion 360 connection and communication.
    
    This class provides methods to:
    - Check if Fusion 360 is running
    - Detect Fusion 360 processes
    - Test HTTP endpoint connectivity (for scripts/add-ins)
    - Handle WSL to Windows networking
    - Manage authentication (future)
    """
    
    def __init__(self):
        self.default_http_ports = [18080, 8080, 3000]  # Common ports used by Fusion 360 scripts
        self.process_names = self._get_process_names()
        self.host_candidates = self._get_host_candidates()
    
    def _get_process_names(self) -> List[str]:
        """Get possible Fusion 360 process names based on platform."""
        if platform.system() == "Windows":
            return ["Fusion360.exe", "Autodesk Fusion 360.exe"]
        elif platform.system() == "Darwin":  # macOS
            return ["Autodesk Fusion 360", "Fusion 360"]
        else:  # Linux
            return ["fusion360", "Fusion360"]
    
    def _get_host_candidates(self) -> List[str]:
        """
        Get list of host candidates to try for HTTP connections.
        
        This is especially important for WSL environments where localhost
        doesn't reach Windows services. Prioritizes known working connections.
        
        Returns:
            List of host addresses to try in order of preference.
        """
        hosts = []
        
        # Check if we're in WSL
        is_wsl = self._is_wsl()
        
        if is_wsl:
            logger.info("WSL environment detected, setting up Windows host connectivity")
            
            # PRIORITY 1: WSL gateway IP (known to work: 172.28.192.1)
            gateway_ip = self._get_windows_ip_from_gateway()
            if gateway_ip:
                hosts.append(gateway_ip)
                logger.info(f"Priority 1 - WSL gateway IP: {gateway_ip}")
            
            # PRIORITY 2: Windows network IP (scan for 192.168.x.x range)
            windows_network_ip = self._get_windows_network_ip()
            if windows_network_ip and windows_network_ip not in hosts:
                hosts.append(windows_network_ip)
                logger.info(f"Priority 2 - Windows network IP: {windows_network_ip}")
            
            # PRIORITY 3: Docker compatibility  
            hosts.append("host.docker.internal")
            
        else:
            # Not WSL - use standard localhost
            hosts.append("localhost")
            hosts.append("127.0.0.1")
        
        # Always try localhost as fallback (might work in mirrored mode)
        if "localhost" not in hosts:
            hosts.append("localhost")
        if "127.0.0.1" not in hosts:
            hosts.append("127.0.0.1")
        
        logger.info(f"Host candidates for {'WSL' if is_wsl else 'native'} environment (in priority order): {hosts[:3]}{'...' if len(hosts) > 3 else ''}")
        logger.debug(f"All host candidates: {hosts}")
        return hosts
    
    def _is_wsl(self) -> bool:
        """Check if we're running in WSL."""
        try:
            # Check for WSL in /proc/version
            with open('/proc/version', 'r') as f:
                version_info = f.read().lower()
                return 'microsoft' in version_info or 'wsl' in version_info
        except (FileNotFoundError, IOError):
            return False
    
    
    def _get_windows_ip_from_gateway(self) -> Optional[str]:
        """Get Windows host IP from default gateway."""
        try:
            # Run ip route command to get default gateway
            result = subprocess.run(
                ['ip', 'route', 'show', 'default'],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                # Parse output like: "default via 172.20.144.1 dev eth0"
                match = re.search(r'default via (\d+\.\d+\.\d+\.\d+)', result.stdout)
                if match:
                    return match.group(1)
                    
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError):
            logger.debug("Could not get default gateway via ip route")
        
        return None
    
    
    def _get_windows_network_ip(self) -> Optional[str]:
        """
        Attempt to discover the Windows host's network IP address.
        
        Simplified version that tests the known working pattern (192.168.188.x).
        
        Returns:
            Windows network IP if found, None otherwise.
        """
        try:
            # Test the known working pattern based on user feedback
            # 192.168.188.54 was reported as working
            test_pattern = "192.168.188.{}"
            
            for host_num in [54, 2, 10, 20, 50, 100]:
                test_ip = test_pattern.format(host_num)
                # Quick test if this IP responds (very short timeout)
                if self._quick_ping_test(test_ip):
                    logger.debug(f"Found responsive Windows IP: {test_ip}")
                    return test_ip
            
        except Exception as e:
            logger.debug(f"Error detecting Windows network IP: {e}")
        
        return None
    
    def _quick_ping_test(self, ip: str, timeout: float = 0.5) -> bool:
        """
        Quick connectivity test to see if an IP might be the Windows host.
        
        Args:
            ip: IP address to test
            timeout: Timeout in seconds
            
        Returns:
            True if IP responds, False otherwise.
        """
        try:
            # Try a very quick TCP connection test to common ports
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            
            # Test port 135 (Windows RPC) or 445 (SMB) - common Windows services
            for port in [135, 445]:
                try:
                    result = sock.connect_ex((ip, port))
                    sock.close()
                    if result == 0:
                        return True
                except:
                    continue
                    
            return False
            
        except Exception:
            return False
    
    def _get_bridge_info(self, port: int) -> Dict[str, Any]:
        """
        Get information from the MCP Bridge.
        
        Args:
            port: Port number where bridge is running
            
        Returns:
            Dictionary with bridge information, empty dict if failed.
        """
        try:
            # Try to get status from bridge
            for host in self.host_candidates:
                try:
                    response = requests.get(
                        f"http://{host}:{port}/status",
                        timeout=2.0
                    )
                    if response.status_code == 200:
                        bridge_data = response.json()
                        logger.debug(f"Retrieved bridge info from {host}:{port}")
                        return bridge_data
                except requests.exceptions.RequestException:
                    continue
                    
        except Exception as e:
            logger.debug(f"Failed to get bridge info: {e}")
            
        return {}
    
    def _is_valid_ip(self, ip: str) -> bool:
        """Check if a string is a valid IP address."""
        try:
            socket.inet_aton(ip)
            return True
        except socket.error:
            return False
    
    def check_connection(self) -> Fusion360Connection:
        """
        Check the current Fusion 360 connection status.
        
        In WSL environments, relies on HTTP bridge connectivity instead of
        process detection since WSL can't see Windows processes.
        
        Returns:
            Fusion360Connection object with detailed status information.
        """
        logger.info("Checking Fusion 360 connection status...")
        
        is_wsl = self._is_wsl()
        
        if is_wsl:
            # WSL environment: Use HTTP bridge connectivity as primary detection
            logger.debug("WSL detected: Using HTTP bridge connectivity for Fusion 360 detection")
            return self._check_connection_via_bridge()
        else:
            # Native environment: Use traditional process detection + HTTP
            return self._check_connection_via_process()
    
    def _check_connection_via_bridge(self) -> Fusion360Connection:
        """
        Check Fusion 360 connection via HTTP bridge (WSL-optimized method).
        
        Returns:
            Fusion360Connection based on bridge connectivity.
        """
        # Test HTTP bridge connectivity directly
        http_port = self._check_http_endpoints()
        
        if http_port:
            # Bridge is responding - Fusion 360 is running
            logger.info(f"Fusion 360 detected via HTTP bridge on port {http_port}")
            
            # Try to get additional info from bridge
            bridge_info = self._get_bridge_info(http_port)
            
            return Fusion360Connection(
                is_running=True,
                process_id=None,  # Can't detect from WSL
                process_name="Fusion360.exe (via bridge)",
                install_path=None,  # Can't detect from WSL
                version=bridge_info.get("version"),
                http_endpoint_available=True,
                http_endpoint_port=http_port
            )
        else:
            # No bridge responding - Fusion 360 not running or bridge not installed
            logger.info("No Fusion 360 bridge detected - either Fusion 360 not running or MCP Bridge not installed")
            return Fusion360Connection(
                is_running=False,
                http_endpoint_available=False
            )
    
    def _check_connection_via_process(self) -> Fusion360Connection:
        """
        Check Fusion 360 connection via process detection (native method).
        
        Returns:
            Fusion360Connection based on process detection + HTTP.
        """
        # Check if process is running
        process_info = self._find_fusion360_process()
        
        if not process_info:
            return Fusion360Connection(
                is_running=False,
                http_endpoint_available=False
            )
        
        # Process is running, check HTTP endpoints
        http_port = self._check_http_endpoints()
        
        connection = Fusion360Connection(
            is_running=True,
            process_id=process_info.get("pid"),
            process_name=process_info.get("name"),
            install_path=process_info.get("exe"),
            http_endpoint_available=http_port is not None,
            http_endpoint_port=http_port
        )
        
        logger.info(f"Fusion 360 connection status: {connection}")
        return connection
    
    def _find_fusion360_process(self) -> Optional[Dict[str, Any]]:
        """
        Find Fusion 360 process using psutil.
        
        Returns:
            Dictionary with process information or None if not found.
        """
        try:
            for proc in psutil.process_iter(['pid', 'name', 'exe', 'create_time']):
                try:
                    proc_name = proc.info['name']
                    if any(fusion_name.lower() in proc_name.lower() for fusion_name in self.process_names):
                        logger.info(f"Found Fusion 360 process: {proc_name} (PID: {proc.info['pid']})")
                        return {
                            'pid': proc.info['pid'],
                            'name': proc_name,
                            'exe': proc.info.get('exe'),
                            'create_time': proc.info.get('create_time')
                        }
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    # Process might have terminated or we don't have access
                    continue
            
            logger.info("No Fusion 360 process found")
            return None
            
        except Exception as e:
            logger.error(f"Error checking for Fusion 360 process: {e}")
            return None
    
    def _check_http_endpoints(self) -> Optional[int]:
        """
        Check if any HTTP endpoints are available for communication.
        
        This tests common ports used by Fusion 360 scripts and add-ins
        across multiple host candidates (especially important for WSL).
        
        Returns:
            Port number if endpoint is available, None otherwise.
        """
        for port in self.default_http_ports:
            for host in self.host_candidates:
                if self._test_http_endpoint_on_host(host, port):
                    logger.info(f"Found active HTTP endpoint on {host}:{port}")
                    return port
        
        logger.info("No active HTTP endpoints found on any host")
        return None
    
    def _test_http_endpoint_on_host(self, host: str, port: int, timeout: float = 1.0) -> bool:
        """
        Test if an HTTP endpoint is active on the given host and port.
        
        Args:
            host: Host address to test
            port: Port number to test
            timeout: Request timeout in seconds
            
        Returns:
            True if endpoint responds, False otherwise.
        """
        try:
            # First try the status endpoint (preferred for bridge detection)
            response = requests.get(
                f"http://{host}:{port}/status",
                timeout=timeout
            )
            if response.status_code == 200:
                logger.debug(f"MCP Bridge status endpoint responded on {host}:{port}")
                return True
            elif response.status_code in [500, 404]:
                # Server is responding but may have API issues
                logger.debug(f"Server responding on {host}:{port} (status: {response.status_code})")
                return True
        except requests.exceptions.RequestException:
            pass
        
        try:
            # Fallback to root endpoint
            response = requests.get(
                f"http://{host}:{port}",
                timeout=timeout
            )
            # Any response indicates the port is active
            logger.debug(f"Root endpoint responded on {host}:{port} (status: {response.status_code})")
            return True
        except requests.exceptions.RequestException:
            logger.debug(f"No response from {host}:{port}")
            return False
    
    def _test_http_endpoint(self, port: int, timeout: float = 1.0) -> bool:
        """
        Test if an HTTP endpoint is active on the given port (legacy method).
        
        This method is kept for compatibility but now uses the multi-host approach.
        
        Args:
            port: Port number to test
            timeout: Request timeout in seconds
            
        Returns:
            True if endpoint responds, False otherwise.
        """
        for host in self.host_candidates:
            if self._test_http_endpoint_on_host(host, port, timeout):
                return True
        return False
    
    def is_fusion360_running(self) -> bool:
        """
        Quick check if Fusion 360 is running.
        
        In WSL, uses HTTP bridge connectivity instead of process detection.
        
        Returns:
            True if Fusion 360 is accessible, False otherwise.
        """
        if self._is_wsl():
            # WSL: Check via HTTP bridge
            return self._check_http_endpoints() is not None
        else:
            # Native: Check via process detection
            return self._find_fusion360_process() is not None
    
    def get_fusion360_info(self) -> Dict[str, Any]:
        """
        Get detailed information about the Fusion 360 installation.
        
        Returns:
            Dictionary with installation details.
        """
        connection = self.check_connection()
        is_wsl = self._is_wsl()
        
        info = {
            "status": "running" if connection.is_running else "not_running",
            "process_detected": connection.is_running,
            "process_id": connection.process_id,
            "process_name": connection.process_name,
            "install_path": connection.install_path,
            "http_endpoint_available": connection.http_endpoint_available,
            "http_endpoint_port": connection.http_endpoint_port,
            "platform": platform.system(),
            "architecture": platform.architecture()[0],
            "detection_method": "http_bridge" if is_wsl else "process_detection",
            "wsl_environment": is_wsl,
        }
        
        # Add version info if available from bridge
        if connection.version:
            info["version"] = connection.version
        
        return info
    
    
    def send_command_to_fusion360(self, endpoint: str, method: str = "GET", data: Optional[Dict[str, Any]] = None, port: Optional[int] = None) -> Dict[str, Any]:
        """
        Send a command to Fusion 360 via HTTP endpoint.
        
        This communicates with the MCP Bridge add-in running inside Fusion 360.
        Supports cross-platform networking including WSL to Windows connectivity.
        
        Args:
            endpoint: API endpoint (e.g., '/status', '/create/cube')
            method: HTTP method ('GET' or 'POST')
            data: Data to send (for POST requests)
            port: Specific port to use, or None to try default ports
            
        Returns:
            Response dictionary from Fusion 360
        """
        # Log the bridge command attempt
        bridge_logger.info(f"🚀 BRIDGE COMMAND: {method} {endpoint}")
        if data:
            bridge_logger.info(f"📡 REQUEST DATA: {json.dumps(data, indent=2, default=str)}")
        
        if port:
            ports_to_try = [port]
        else:
            ports_to_try = self.default_http_ports
        
        last_error = None
        attempted_urls = []
        overall_start_time = time.time()
        
        # Try each port on each host
        for test_port in ports_to_try:
            for host in self.host_candidates:
                try:
                    url = f"http://{host}:{test_port}{endpoint}"
                    attempted_urls.append(url)
                    
                    # Log the specific URL attempt
                    bridge_logger.info(f"🌐 TRYING: {method} {url}")
                    request_start_time = time.time()
                    
                    if method.upper() == "GET":
                        response = requests.get(url, timeout=5.0)
                    elif method.upper() == "POST":
                        response = requests.post(url, json=data or {}, timeout=5.0)
                    else:
                        raise ValueError(f"Unsupported HTTP method: {method}")
                    
                    request_duration = time.time() - request_start_time
                    response.raise_for_status()
                    
                    # Log successful response
                    bridge_logger.info(f"✅ BRIDGE SUCCESS: {url} - HTTP {response.status_code}")
                    timing_logger.info(f"⏱️ BRIDGE REQUEST: {url} took {request_duration:.3f}s")
                    
                    try:
                        response_data = response.json()
                        bridge_logger.info(f"📡 RESPONSE DATA: {json.dumps(response_data, indent=2, default=str)[:500]}...")
                        
                        overall_duration = time.time() - overall_start_time
                        timing_logger.info(f"⏱️ BRIDGE TOTAL: {endpoint} completed in {overall_duration:.3f}s")
                        
                        return response_data
                    except json.JSONDecodeError as json_error:
                        bridge_logger.error(f"❌ JSON DECODE ERROR: {url} - {json_error}")
                        bridge_logger.error(f"📄 RAW RESPONSE: {response.text[:200]}...")
                        raise json_error
                    
                except requests.exceptions.RequestException as e:
                    last_error = e
                    request_duration = time.time() - request_start_time
                    
                    # Log the failed attempt
                    bridge_logger.warning(f"❌ BRIDGE FAILED: {url} - {str(e)}")
                    timing_logger.info(f"⏱️ BRIDGE FAILED: {url} took {request_duration:.3f}s")
                    logger.debug(f"Failed to connect to {url}: {e}")
                    continue
        
        # Log final failure and generate comprehensive error message
        overall_duration = time.time() - overall_start_time
        bridge_logger.error(f"💥 BRIDGE TOTAL FAILURE: All attempts failed after {overall_duration:.3f}s")
        bridge_logger.error(f"🔍 ATTEMPTED URLs: {attempted_urls}")
        
        error_msg = self._generate_connection_error_message(attempted_urls, last_error)
        bridge_logger.error(f"📋 FINAL ERROR: {error_msg}")
        raise ConnectionError(error_msg)
    
    def _generate_connection_error_message(self, attempted_urls: List[str], last_error: Exception) -> str:
        """
        Generate a comprehensive error message for connection failures.
        
        Args:
            attempted_urls: List of URLs that were attempted
            last_error: The last exception that occurred
            
        Returns:
            Detailed error message with troubleshooting suggestions
        """
        is_wsl = self._is_wsl()
        
        error_msg = f"Could not connect to Fusion 360 HTTP endpoint. Tried {len(attempted_urls)} URLs:\n"
        for url in attempted_urls[:5]:  # Show first 5 attempts
            error_msg += f"  - {url}\n"
        
        if len(attempted_urls) > 5:
            error_msg += f"  ... and {len(attempted_urls) - 5} more\n"
        
        error_msg += f"\nLast error: {last_error}\n\n"
        
        # Add platform-specific troubleshooting
        if is_wsl:
            error_msg += "WSL Environment Detected:\n"
            error_msg += "1. Ensure Fusion 360 is running on Windows (not in WSL)\n"
            error_msg += "2. Verify the MCP Bridge add-in is installed and running in Fusion 360\n"
            error_msg += "3. Check Windows Defender/firewall settings for port 18080\n"
            error_msg += "4. Try running 'curl <windows_ip>:18080/status' from WSL to test connectivity\n"
            
            # Add specific WSL networking tips
            windows_ip = self._get_windows_ip_from_resolv_conf()
            if windows_ip:
                error_msg += f"5. Windows host IP detected as {windows_ip} - verify this is correct\n"
            else:
                error_msg += "5. Could not auto-detect Windows IP - try manual configuration\n"
        else:
            error_msg += "Troubleshooting Steps:\n"
            error_msg += "1. Ensure Fusion 360 is running\n"
            error_msg += "2. Verify the MCP Bridge add-in is installed and running\n"
            error_msg += "3. Check that port 18080 is not blocked by firewall\n"
            error_msg += "4. Try opening http://localhost:18080/status in a web browser\n"
        
        return error_msg
    
    def create_cube(self, size: float = 5.0, name: str = "MCP_Cube") -> Dict[str, Any]:
        """
        Create a parametric cube in Fusion 360.
        
        Args:
            size: Cube size in current units (default 5.0)
            name: Name for the cube (default "MCP_Cube")
            
        Returns:
            Response from Fusion 360 with cube creation details
        """
        data = {
            "size": size,
            "name": name
        }
        return self.send_command_to_fusion360("/create/cube", "POST", data)
    
    def create_sketch(self, name: str = "MCP_Sketch", plane: str = "xy") -> Dict[str, Any]:
        """
        Create a new sketch in Fusion 360.
        
        Args:
            name: Name for the sketch (default "MCP_Sketch")
            plane: Construction plane ('xy', 'xz', or 'yz')
            
        Returns:
            Response from Fusion 360 with sketch creation details
        """
        data = {
            "name": name,
            "plane": plane
        }
        return self.send_command_to_fusion360("/create/sketch", "POST", data)
    
    def get_design_info(self) -> Dict[str, Any]:
        """
        Get information about the active design.
        
        Returns:
            Design information from Fusion 360
        """
        return self.send_command_to_fusion360("/design/info", "GET")
    
    def list_sketches(self) -> Dict[str, Any]:
        """
        List all sketches in the active design.
        
        Returns:
            List of sketches from Fusion 360
        """
        return self.send_command_to_fusion360("/sketches", "GET")
    
    def list_features(self) -> Dict[str, Any]:
        """
        List all features in the active design.
        
        Returns:
            List of features from Fusion 360
        """
        return self.send_command_to_fusion360("/features", "GET")
    
    def list_components(self) -> Dict[str, Any]:
        """
        List all components in the active design.
        
        Returns:
            List of components from Fusion 360
        """
        return self.send_command_to_fusion360("/components", "GET")
    
    def get_bridge_status(self) -> Dict[str, Any]:
        """
        Get status from the MCP Bridge add-in.
        
        Returns:
            Status information from the bridge
        """
        return self.send_command_to_fusion360("/status", "GET")
    
    def create_extrusion(self, sketch_name: str, distance: float, direction: str = "positive", operation: str = "new") -> Dict[str, Any]:
        """
        Extrude a sketch to create 3D geometry.
        
        Args:
            sketch_name: Name of the sketch to extrude
            distance: Extrusion distance in mm
            direction: Extrusion direction ("positive", "negative", "both")
            operation: Operation type ("new", "join", "cut", "intersect")
            
        Returns:
            Response from Fusion 360 with extrusion details
        """
        data = {
            "sketch_name": sketch_name,
            "distance": distance,
            "direction": direction,
            "operation": operation
        }
        return self.send_command_to_fusion360("/extrude/sketch", "POST", data)
    
    def list_bodies(self) -> Dict[str, Any]:
        """
        List all bodies in the active design.
        
        Returns:
            Response from Fusion 360 with body list
        """
        return self.send_command_to_fusion360("/bodies", "GET")
    
    def get_body_info(self, body_name: str) -> Dict[str, Any]:
        """
        Get detailed information about a specific body.
        
        Args:
            body_name: Name of the body to analyze
            
        Returns:
            Response from Fusion 360 with body information
        """
        data = {"body_name": body_name}
        return self.send_command_to_fusion360("/body/info", "POST", data)
    
    def debug_test(self) -> Dict[str, Any]:
        """
        Test basic Fusion 360 API connectivity.
        
        Returns:
            Response from Fusion 360 with debug information
        """
        return self.send_command_to_fusion360("/debug/test", "GET")


