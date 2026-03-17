# mcp-qemu-vnc

MCP server for QEMU VM management via QMP, VNC, and QEMU Guest Agent. Gives AI agents the ability to see, control, and manage QEMU/KVM virtual machines -- take screenshots, send keyboard/mouse input, hotplug devices, manage snapshots, read serial consoles, execute commands inside guest VMs, and query OS-level diagnostics.

Works with any guest OS -- Linux (Ubuntu, Fedora, RHEL, etc.), Windows, FreeBSD -- on both aarch64 and x86_64 hosts.

## Features

- **VNC visual interaction** -- screenshots, keyboard, mouse, clipboard, OCR text finding
- **QMP VM control** -- pause, resume, reset, snapshots, device hotplug
- **QMP input** -- mouse move/click via `input-send-event` (works without VNC)
- **QMP screendump** -- capture framebuffer via QMP (works without VNC)
- **Guest Agent (QGA)** -- execute commands, read/write files inside the VM
- **OS-aware tools** -- Windows Event Viewer, Registry, Services; Linux dmesg, journalctl, systemd
- **TPM diagnostics** -- query TPM status and Event ID 15 from Windows guests
- **Crash detection** -- combined QGA + QMP health checks
- **Serial console** -- read boot logs, send commands to Linux guests
- **VNC-only mode** -- works as a generic VNC MCP without QEMU
- **Multi-session** -- connect to multiple VMs simultaneously
- **Pure Python** -- runs on aarch64 and x86_64, install via `uvx`

## Installation

```bash
# Using uvx (recommended)
uvx mcp-qemu-vnc

# Using pip
pip install mcp-qemu-vnc
```

## Configuration

Add to your MCP client config (Cursor, Claude Desktop, etc.):

```json
{
  "mcpServers": {
    "qemu-vnc": {
      "command": "uvx",
      "args": ["mcp-qemu-vnc"]
    }
  }
}
```

No environment variables needed -- all connection details are passed per-call via `vm_connect`.

## Usage

### Full QEMU mode (QMP + VNC + Serial + Guest Agent)

```
vm_connect(
    qmp_socket="/tmp/qmp.sock",
    vnc_host="localhost",
    vnc_port=5910,
    serial_socket="/tmp/serial.sock",
    qga_socket="/tmp/qga.sock"
)
```

### Remote QEMU via TCP (all channels over network)

```
vm_connect(
    qmp_socket="10.0.0.1:4444",
    vnc_host="10.0.0.1",
    vnc_port=5910,
    serial_socket="10.0.0.1:9000",
    qga_socket="10.0.0.1:4445"
)
```

All socket addresses (QMP, serial, QGA) accept both Unix socket paths (`/path/to/sock`) and TCP `host:port` strings.

### VNC-only mode (any VNC server)

```
vm_connect(
    vnc_host="my-server.example.com",
    vnc_port=5900,
    vnc_password="optional"
)
```

## Available Tools (52 tools)

### VM Lifecycle (QMP)

| Tool | Description |
|------|-------------|
| `vm_connect` | Connect to a VM via VNC, QMP, serial, and/or guest agent |
| `vm_disconnect` | Disconnect and clean up all connections |
| `vm_list` | List all active VM sessions |
| `vm_status` | Query VM running state (running/paused) |
| `vm_pause` | Freeze the VM |
| `vm_resume` | Resume a paused VM |
| `vm_reset` | Hard reset the VM |
| `vm_boot_from_media` | Reset + spam key to catch "boot from CD" prompt |

### Snapshots (QMP)

| Tool | Description |
|------|-------------|
| `vm_snapshot_create` | Save full VM state (RAM + devices + disk) |
| `vm_snapshot_restore` | Restore VM to a saved snapshot |
| `vm_snapshot_delete` | Delete a snapshot |
| `vm_snapshot_list` | List all snapshots |

### Device Hotplug (QMP)

| Tool | Description |
|------|-------------|
| `vm_device_add` | Hotplug a PCIe/USB/virtio device |
| `vm_device_del` | Unplug a device |

### Screen (VNC + QMP)

| Tool | Description |
|------|-------------|
| `vnc_screenshot` | Capture full desktop screenshot (optional OCR text extraction) |
| `vnc_find_text` | Locate text on screen with bounding-box coordinates for clicking |
| `vnc_screenshot_region` | Capture a specific rectangular area |
| `vnc_screen_info` | Get display resolution |
| `vnc_wait_for_change` | Wait until the screen updates |
| `qmp_screendump` | Capture framebuffer via QMP (saves PPM on host, works without VNC) |

### Input (VNC + QMP)

| Tool | Description |
|------|-------------|
| `vnc_type_text` | Type a string of text |
| `vnc_press_key` | Press a single key (Enter, Escape, F2, etc.) |
| `vnc_key_combo` | Press a key combination (Ctrl+C, Alt+F4, etc.) |
| `vm_send_key` | Send keys via QMP (works at BIOS/UEFI level) |
| `vnc_click` | Click at coordinates via VNC |
| `vnc_double_click` | Double-click at coordinates via VNC |
| `vnc_move` | Move mouse cursor via VNC |
| `vnc_scroll` | Scroll mouse wheel |
| `vnc_drag` | Drag from one point to another |
| `vnc_execute_sequence` | Execute a batch of actions in sequence |
| `qmp_mouse_move` | Move mouse via QMP input-send-event (works without VNC) |
| `qmp_mouse_click` | Click at coordinates via QMP (works without VNC) |
| `qmp_mouse_double_click` | Double-click via QMP (works without VNC) |

### Guest Agent (QGA)

| Tool | Description |
|------|-------------|
| `guest_ping` | Check if the QEMU Guest Agent is responsive |
| `guest_exec` | Execute a shell command inside the guest (Linux or Windows) |
| `guest_file_read` | Read a file from inside the guest VM |
| `guest_file_write` | Write content to a file inside the guest VM |
| `guest_network` | Get network interface info from inside the guest |

### OS-Aware Tools (QGA)

| Tool | Description |
|------|-------------|
| `win_eventlog` | Query Windows Event Viewer (filter by level, Event ID, provider) |
| `win_registry` | Get or set Windows registry values |
| `win_service` | Check or control Windows services |
| `win_tpm_status` | Query TPM status + Event ID 15 from Windows guest |
| `linux_dmesg` | Get kernel ring buffer messages from Linux guest |
| `linux_journal` | Query systemd journal from Linux guest |
| `linux_service` | Check or control systemd services in Linux guest |
| `crash_check` | Cross-OS crash detection (QGA ping + critical events/dmesg) |

### Serial Console

| Tool | Description |
|------|-------------|
| `serial_read` | Read output from serial console |
| `serial_send` | Send commands to serial console |

### Clipboard (VNC)

| Tool | Description |
|------|-------------|
| `vnc_get_clipboard` | Read remote clipboard |
| `vnc_set_clipboard` | Write to remote clipboard |

### Raw QMP

| Tool | Description |
|------|-------------|
| `qmp_raw` | Execute any QMP command (including query-pci, query-block, etc.) |
| `qmp_hmp_command` | Execute a human monitor command |

## QEMU Flags for Guest Agent

To use guest agent tools, add these flags when launching QEMU:

```bash
# Local (Unix socket)
-chardev socket,path=/tmp/qga.sock,server=on,wait=off,id=qga0 \
-device virtio-serial-pci \
-device virtserialport,chardev=qga0,name=org.qemu.guest_agent.0

# Remote (TCP, for mcp-qemu-vnc on a different machine)
-chardev socket,host=0.0.0.0,port=4445,server=on,wait=off,id=qga0 \
-device virtio-serial-pci \
-device virtserialport,chardev=qga0,name=org.qemu.guest_agent.0
```

Inside the guest, install and start the guest agent:
- **Linux**: `systemctl enable --now qemu-guest-agent`
- **Windows**: Install via virtio-win drivers ISO, service starts automatically

## Typical Workflow

```python
# 1. Start QEMU with VNC, QMP, and guest agent:
#    qemu-system-x86_64 ... -vnc :10 \
#      -chardev socket,path=/tmp/qmp.sock,server=on,wait=off,id=qmp0 \
#      -mon chardev=qmp0,mode=control \
#      -chardev socket,path=/tmp/qga.sock,server=on,wait=off,id=qga0 \
#      -device virtio-serial-pci \
#      -device virtserialport,chardev=qga0,name=org.qemu.guest_agent.0
#
#    (use qemu-system-aarch64 on ARM, or your distro's wrapper like
#     /usr/libexec/qemu-kvm on RHEL/Fedora)

# 2. Connect (with guest agent)
vm_connect(
    qmp_socket="/tmp/qmp.sock",
    vnc_host="localhost", vnc_port=5910,
    qga_socket="/tmp/qga.sock"
)

# 3. Watch the boot / install
vnc_screenshot(session_id)
vnc_wait_for_change(session_id, timeout=60)

# 4. Interact via VNC or QMP mouse
vnc_click(session_id, x=500, y=400)           # via VNC
qmp_mouse_click(session_id, x=500, y=400)     # via QMP (no VNC needed)
vnc_type_text(session_id, "password")
vm_send_key(session_id, keys=["ctrl", "alt", "delete"])

# 5. Once guest OS is booted, use guest agent
guest_ping(session_id)
guest_exec(session_id, command="whoami", guest_os="windows")

# 6. OS-aware diagnostics
win_eventlog(session_id, log_name="System", level="Error")
win_tpm_status(session_id)
crash_check(session_id, guest_os="windows")

# 7. Snapshot before testing
vm_snapshot_create(session_id, name="pre-hotplug")

# 8. Hotplug test
vm_device_add(session_id, driver="virtio-blk-pci", bus="pcie_extra_root_port_0")

# 9. Restore if needed
vm_snapshot_restore(session_id, name="pre-hotplug")
```

## Dependencies

| Package | Purpose |
|---------|---------|
| [fastmcp](https://github.com/PrefectHQ/fastmcp) | MCP framework |
| [qemu.qmp](https://gitlab.com/qemu-project/python-qemu-qmp) | Official QEMU QMP client |
| [asyncvnc2](https://pypi.org/project/asyncvnc2/) | Async VNC client |
| [Pillow](https://python-pillow.org/) | Screenshot handling |
| [numpy](https://numpy.org/) | Framebuffer processing |

## Development

```bash
git clone https://github.com/faizbawa/mcp-qemu-vnc.git
cd mcp-qemu-vnc
uv sync --group dev          # install all deps including test tools
uv run pytest tests/ -v      # run the test suite
uv run ruff check src/ tests/  # lint
```

For OCR features (text extraction from screenshots), install with the `ocr` extra and ensure Tesseract is available on the host:

```bash
pip install mcp-qemu-vnc[ocr]
# Plus: sudo apt install tesseract-ocr  (Debian/Ubuntu)
#    or: sudo dnf install tesseract      (Fedora/RHEL)
```

## License

Apache-2.0
