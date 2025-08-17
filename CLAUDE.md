# Fusion 360 MCP Server

This is a Model Context Protocol (MCP) server for Autodesk Fusion 360, enabling AI assistants to interact with Fusion 360's CAD/CAM functionality.

## Project Overview

This MCP server provides tools for:
- Creating and manipulating 3D models in Fusion 360
- Accessing design history and parameters
- Performing CAM operations
- Managing sketches and features
- Exporting models in various formats

## Development Setup

### Activate the virtual environment
```bash
source fusion360_mcp_env/bin/activate
```

### Prerequisites
- Python 3.8+
- Virtual environment (fusion360_mcp_env)
- MCP Python SDK (included in requirements.txt)
- Autodesk Fusion 360 installed (for future integration)
- Fusion 360 API access configured (for future integration)

### Installation
```bash
# Install Python dependencies in the virtual environment
source fusion360_mcp_env/bin/activate
pip install -r requirements.txt
```

### Configuration
No additional configuration required! The MCP server automatically:
1. Detects WSL vs native environment
2. Finds working Windows IP addresses for bridge connectivity
3. Tests HTTP bridge endpoints for Fusion 360 detection

### Running the Server
```bash
# Activate the virtual environment first
source fusion360_mcp_env/bin/activate

# Run the MCP server
python fusion360_mcp_server.py
```

### Testing the MCP Server
```bash
npx @modelcontextprotocol/inspector python fusion360_mcp_server.py
```

## Fusion 360 Setup

### Quick Start

1. **Install MCP Bridge Add-in** (see [BRIDGE_SETUP.md](BRIDGE_SETUP.md) for detailed instructions):
   - Copy `fusion360_addin/MCP_Bridge/` to Fusion 360's add-ins directory
   - Enable the add-in in Fusion 360: **Utilities** → **Add-Ins** → **MCP Bridge** → **Run**

2. **Start Fusion 360** and verify the bridge:
   - You should see: "MCP Bridge server started on http://localhost:18080"
   - Test: Open http://localhost:18080 in your browser

3. **Run the MCP server**:
   ```bash
   source fusion360_mcp_env/bin/activate
   python fusion360_mcp_server.py
   ```

4. **Test the integration**:
   - Use `check_fusion360_connection` to verify both process and bridge detection
   - Try `create_fusion360_cube(10, "TestCube")` to create your first programmatic model

### Bridge Architecture

The MCP Bridge consists of:

1. **Fusion 360 Add-in** (`MCP_Bridge.py`) - Runs inside Fusion 360
   - HTTP server on localhost:18080
   - Direct access to Fusion 360 API
   - REST endpoints for CAD operations

2. **MCP Server** (`fusion360_mcp_server.py`) - Runs externally
   - Detects Fusion 360 process
   - Communicates with bridge via HTTP
   - Provides MCP tools for AI assistants

### Available Operations

Once the bridge is running, you can:
- **Create geometric objects** (cubes, sketches)
- **Query design information** (features, sketches, components)
- **Monitor Fusion 360 status** (active design, connection health)

### Architecture: HTTP Bridge Only

This MCP server uses **local HTTP bridge communication**:

1. **No cloud API required** - works entirely via local bridge
2. **No authentication needed** - direct connection to Fusion 360 bridge
3. **Cross-platform support** - automatic WSL/Windows networking

## Commands

### Running the Server
```bash
# Run the server (it will block and wait for MCP connections)
source fusion360_mcp_env/bin/activate
python fusion360_mcp_server.py
```

### Testing the Server
```bash
# Test the server runs without errors (with timeout)
source fusion360_mcp_env/bin/activate
timeout 5s python fusion360_mcp_server.py
```

### Development Commands (Future)
```bash
# Planned development commands
python -m pytest tests/           # Run tests (when implemented)
python -m flake8 .                # Run linter
python -m mypy fusion360_mcp_server.py  # Run type checking
```

## MCP Tools

### Currently Implemented Tools

#### Basic MCP Tools
- `hello` - Simple greeting tool to test MCP connection
- `get_server_info` - Get information about the server capabilities and status

#### Fusion 360 Status Tools
- `check_fusion360_connection` - Check Fusion 360 connection and process status
- `get_fusion360_status` - Get detailed Fusion 360 application status and information
- `configure_fusion360_auth` - Configure Autodesk Platform Services (APS) authentication

#### Fusion 360 Bridge Tools (via HTTP API)
- `create_fusion360_cube(size, name)` - Create a parametric cube in Fusion 360
- `create_fusion360_sketch(name, plane)` - Create a new sketch on specified plane
- `get_fusion360_design_info()` - Get information about the active design
- `list_fusion360_sketches()` - List all sketches in the active design
- `list_fusion360_features()` - List all features in the active design

### Future Core Tools (Planned)
- `create_sketch` - Create new sketches
- `add_geometry` - Add geometric elements
- `create_feature` - Create 3D features (extrude, revolve, etc.)
- `modify_parameter` - Modify design parameters
- `export_model` - Export models to various formats

### Future CAM Tools (Planned)
- `create_setup` - Create CAM setups
- `generate_toolpath` - Generate toolpaths
- `post_process` - Post-process G-code

### Future Utility Tools (Planned)
- `get_model_info` - Retrieve model information
- `list_features` - List all features in design
- `measure_distance` - Measure distances and dimensions

## API Integration

This server is built using:
- **MCP Python SDK** - Official Model Context Protocol implementation
- **FastMCP** - Fast MCP server framework from the official SDK

### Fusion 360 Integration (Current)
- **Process Detection** - Uses `psutil` to detect running Fusion 360 instances
- **MCP Bridge Add-in** - HTTP server running inside Fusion 360 (port 18080)
- **Direct API Access** - Full access to Fusion 360 API via the bridge add-in
- **Real-time CAD Operations** - Create cubes, sketches, get design info, list features
- **Cross-Platform Support** - Works on Windows, macOS, and Linux

### Architecture: Bridge Approach
```
AI Assistant ↔ MCP Server ↔ HTTP API ↔ Fusion 360 Add-in ↔ Fusion 360 API
   (Claude)   (Python)    (localhost)    (MCP_Bridge)     (Internal)
```

The bridge approach solves Fusion 360's API limitation (internal-only access) by:
1. Running an HTTP server inside Fusion 360 via an add-in
2. Providing REST endpoints for common CAD operations
3. Allowing external MCP servers to communicate with Fusion 360's API

### Future Integration Planned
- Advanced CAD operations (extrusions, assemblies, constraints)
- CAM operations (toolpaths, machining strategies)
- File import/export capabilities
- Advanced sketch operations and parametric modeling

## Security

- API credentials stored securely
- Input validation for all operations
- Safe file handling for exports/imports
- Read-only operations when possible

## Project Structure

```
fusion360-mcp/
├── fusion360_mcp_server.py    # Main MCP server implementation
├── fusion360_api.py           # Fusion 360 integration and API handling
├── requirements.txt           # Python dependencies including MCP SDK
├── fusion360_mcp_env/        # Virtual environment
├── CLAUDE.md                 # Project documentation (this file)
├── BRIDGE_SETUP.md           # Detailed bridge setup guide
├── pytest.ini               # Test configuration
├── fusion360_addin/          # Fusion 360 add-in for bridge
│   └── MCP_Bridge/
│       ├── MCP_Bridge.py     # HTTP server add-in
│       └── MCP_Bridge.manifest # Add-in manifest
└── tests/                    # Comprehensive test suite
    ├── conftest.py          # Test fixtures and configuration
    ├── test_mcp_server.py   # MCP protocol tests
    ├── unit/
    │   └── test_tools.py    # Unit tests for individual tools
    └── integration/
        └── test_fusion360_integration.py  # Integration tests
```

## Contributing

1. Follow Python coding standards (PEP 8)
2. Add tests for new functionality
3. Update documentation
4. Use type hints for all functions
5. Ensure all MCP tools have proper docstrings

## Troubleshooting

### Common Issues
- Fusion 360 not running: Ensure Fusion 360 is open and accessible
- Authentication errors: Check API credentials and permissions
- Connection timeouts: Verify network connectivity and firewall settings

### Debug Mode
Set `DEBUG=true` environment variable for verbose logging.

## Resources

- [Fusion 360 API Documentation](https://help.autodesk.com/view/fusion360/ENU/?guid=GUID-A92A4B10-3781-4925-94C6-47DA85A4F65A)
- [MCP Specification](https://spec.modelcontextprotocol.io/)
- [Autodesk Developer Network](https://aps.autodesk.com/)