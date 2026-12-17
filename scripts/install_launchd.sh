#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLIST_DIR="$HOME/Library/LaunchAgents"
PLIST_PATH="$PLIST_DIR/com.voxelriot.studio.plist"
mkdir -p "$PLIST_DIR" "$ROOT_DIR/logs"

cat > "$PLIST_PATH" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.voxelriot.studio</string>
  <key>ProgramArguments</key>
  <array>
    <string>$ROOT_DIR/.venv/bin/voxelriot</string>
    <string>start</string>
    <string>--daemon</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$ROOT_DIR</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>$ROOT_DIR/logs/launchd_stdout.log</string>
  <key>StandardErrorPath</key>
  <string>$ROOT_DIR/logs/launchd_stderr.log</string>
</dict>
</plist>
EOF

echo "Created LaunchAgent plist at: $PLIST_PATH"
echo "NOTE: Your Mac must stay awake during scheduled times for local 3D rendering."
echo "To load now: launchctl load -w $PLIST_PATH"
echo "To unload:   launchctl unload $PLIST_PATH"
