# Fusion 360 MCP Bridge Setup Guide

This guide explains how to set up the Fusion 360 MCP Bridge, which allows external AI assistants to interact with Fusion 360 through a local HTTP server running inside Fusion 360.

## Architecture Overview

```
AI Assistant (Claude) ↔ MCP Server ↔ HTTP (localhost:18080) ↔ Fusion 360 Add-in ↔ Fusion 360 API
```

The bridge consists of two main components:

1. **MCP Server** (`fusion360_mcp_server.py`) - Runs externally and provides MCP tools
2. **Fusion 360 Add-in** (`MCP_Bridge`) - Runs inside Fusion 360 and provides HTTP API

## Installation

### Step 1: Install the Fusion 360 Add-in

1. **Copy the Add-in Files**:
   ```bash
   # Copy the entire MCP_Bridge folder to Fusion 360's add-ins directory
   
   # Windows:
   cp -r fusion360_addin/MCP_Bridge "%APPDATA%/Autodesk/Autodesk Fusion 360/API/AddIns/"
   
   # macOS:
   cp -r fusion360_addin/MCP_Bridge "~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns/"
   
   # Linux:
   cp -r fusion360_addin/MCP_Bridge "~/.local/share/Autodesk/Autodesk Fusion 360/API/AddIns/"
   ```

2. **Enable the Add-in in Fusion 360**:
   - Open Fusion 360
   - Go to **Utilities** → **Add-Ins**
   - Find "MCP Bridge" in the list
   - Click **Run** to start the add-in
   - Optionally click **Run on Startup** for automatic loading

3. **Verify Installation**:
   - You should see a message: "MCP Bridge server started on http://localhost:18080"
   - Test by opening http://localhost:18080 in your browser

### Step 2: Run the MCP Server

```bash
# Activate the virtual environment
source fusion360_mcp_env/bin/activate

# Run the MCP server
python fusion360_mcp_server.py
```

## Available MCP Tools

### Basic Tools
- `hello` - Test MCP connection
- `get_server_info` - Get MCP server information
- `check_fusion360_connection` - Check Fusion 360 and bridge status
- `get_fusion360_status` - Detailed Fusion 360 status

### Fusion 360 Bridge Tools
- `create_fusion360_cube(size, name)` - Create a parametric cube
- `create_fusion360_sketch(name, plane)` - Create a new sketch
- `get_fusion360_design_info()` - Get active design information
- `list_fusion360_sketches()` - List all sketches in the design
- `list_fusion360_features()` - List all features in the design

## API Endpoints (Advanced)

The MCP Bridge add-in exposes these HTTP endpoints:

### GET Endpoints
- `GET /` - API information and available endpoints
- `GET /status` - Server and Fusion 360 status
- `GET /design/info` - Active design information
- `GET /sketches` - List all sketches
- `GET /features` - List all features
- `GET /components` - List all components

### POST Endpoints
- `POST /create/cube` - Create a parametric cube
  ```json
  {
    "size": 5.0,
    "name": "MyCube"
  }
  ```

- `POST /create/sketch` - Create a new sketch
  ```json
  {
    "name": "MySketch",
    "plane": "xy"
  }
  ```

## Testing the Bridge

### 1. Test HTTP Connectivity
```bash
# Test if the bridge is running
curl http://localhost:18080/status

# Expected response:
# {
#   "server_status": "running",
#   "fusion360_status": "active",
#   "active_design": "Untitled1",
#   ...
# }
```

### 2. Test MCP Tools
```bash
# Test via MCP (if you have an MCP client)
echo '{"jsonrpc":"2.0","method":"tools/call","params":{"name":"check_fusion360_connection","arguments":{}},"id":1}' | python fusion360_mcp_server.py
```

### 3. Test Cube Creation
```bash
# Create a cube via HTTP API
curl -X POST http://localhost:18080/create/cube \
  -H "Content-Type: application/json" \
  -d '{"size": 10.0, "name": "TestCube"}'
```

## Troubleshooting

### Common Issues

#### "Port 18080 is already in use"
- **Cause**: Another application is using port 18080
- **Solution**: 
  - Close other applications using the port
  - Or modify the port in `MCP_Bridge.py` (line with `SERVER_PORT = 18080`)

#### "MCP Bridge add-in is not running"
- **Cause**: The add-in hasn't been started or crashed
- **Solutions**:
  1. Check Fusion 360 **Utilities** → **Add-Ins** → **MCP Bridge** → **Run**
  2. Restart Fusion 360
  3. Check the add-in files are in the correct directory

#### "Fusion 360 is not running"
- **Cause**: Fusion 360 process not detected
- **Solutions**:
  1. Start Fusion 360
  2. Check the process is visible in Task Manager/Activity Monitor
  3. Restart the MCP server

#### "Failed to create cube/sketch"
- **Cause**: No active design or API error
- **Solutions**:
  1. Ensure you have an active design open in Fusion 360
  2. Check that you're in Design workspace (not CAM or other)
  3. Verify the add-in is responding at http://localhost:18080/status

#### "Connection refused from WSL"
- **Cause**: Bridge is only listening on localhost instead of all interfaces
- **Solutions**:
  1. Ensure you're using the updated MCP_Bridge.py that listens on 0.0.0.0:18080
  2. Check Windows Defender/firewall settings for port 18080
  3. Test connectivity from WSL: `curl http://<windows_ip>:18080/status`
  4. Verify Windows IP detection: The MCP server should auto-detect Windows IPs
  5. Try manual connection: `telnet <windows_ip> 18080`

#### "Access forbidden from [IP]"
- **Cause**: Security filtering blocked the connection
- **Solutions**:
  1. This is normal for public IPs - the bridge only accepts local network connections
  2. Ensure your WSL IP is in a private range (10.x.x.x, 172.16-31.x.x, 192.168.x.x)
  3. Check that the request is coming from the expected WSL network interface

### Debug Mode

Enable debug logging in the MCP server:
```python
# In fusion360_mcp_server.py, change:
logging.basicConfig(level=logging.DEBUG)
```

### Testing Without Fusion 360

You can test the MCP server without Fusion 360 running:
```bash
# This will show that Fusion 360 is not running
python -c "
import fusion360_mcp_server
result = fusion360_mcp_server.check_fusion360_connection()
print('Connected:', result['connected'])
print('Message:', result['message'])
"
```

## Security Notes

- The HTTP server listens on all interfaces (0.0.0.0:18080) for WSL compatibility
- Access is restricted to local network ranges only (127.x.x.x, 10.x.x.x, 172.16-31.x.x, 192.168.x.x, 169.254.x.x)
- Public internet connections are automatically blocked
- No authentication is required for local network access
- The server automatically starts when the add-in loads
- All communication is unencrypted HTTP (suitable for local networks only)

## Next Steps

Once the bridge is working:

1. **Integrate with AI assistants** (Claude Desktop, etc.)
2. **Add more complex CAD operations** (extrusions, assemblies, etc.)
3. **Implement CAM features** (toolpaths, operations)
4. **Add file import/export capabilities**

## File Locations

```
fusion360-mcp/
├── fusion360_mcp_server.py           # Main MCP server
├── fusion360_api.py                  # Bridge communication
├── BRIDGE_SETUP.md                   # This guide
└── fusion360_addin/
    └── MCP_Bridge/
        ├── MCP_Bridge.py             # Fusion 360 add-in
        └── MCP_Bridge.manifest       # Add-in manifest
```