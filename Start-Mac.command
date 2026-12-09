#!/bin/bash
set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

echo "==================================================="
echo "  Universal Downloader Pro - macOS Auto Setup"
echo "==================================================="
echo ""

# 1. Ensure Homebrew is installed
if [ -x /opt/homebrew/bin/brew ]; then
  eval "$(/opt/homebrew/bin/brew shellenv)"
elif [ -x /usr/local/bin/brew ]; then
  eval "$(/usr/local/bin/brew shellenv)"
elif ! command -v brew >/dev/null 2>&1; then
  echo "[1/4] Homebrew not found. Installing Homebrew..."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  if [ -x /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  elif [ -x /usr/local/bin/brew ]; then
    eval "$(/usr/local/bin/brew shellenv)"
  fi
fi
echo "[1/4] Homebrew ready."

# 2. Ensure Python 3, FFmpeg, and Deno are installed
if ! command -v python3 >/dev/null 2>&1; then
  echo "[2/4] Installing Python..."
  brew install python@3.12
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "[2/4] Installing FFmpeg..."
  brew install ffmpeg
fi

if ! command -v deno >/dev/null 2>&1; then
  echo "[2/4] Installing Deno (for YouTube JS challenges)..."
  brew install deno
fi
echo "[2/4] Python, FFmpeg, and Deno ready."

if [ -d "/opt/homebrew/opt/expat/lib" ]; then
  export DYLD_LIBRARY_PATH="/opt/homebrew/opt/expat/lib"
fi

# 3. Create .venv and install Python requirements
PYTHON_BIN="$PROJECT_DIR/.venv/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
  echo "[3/4] Creating Python virtual environment..."
  python3 -m venv "$PROJECT_DIR/.venv"
fi

if ! "$PYTHON_BIN" -c "import flask, yt_dlp, curl_cffi" >/dev/null 2>&1; then
  echo "[3/4] Installing backend dependencies (Flask, yt-dlp, curl_cffi)..."
  "$PYTHON_BIN" -m pip install --upgrade pip
  "$PYTHON_BIN" -m pip install -r "$PROJECT_DIR/backend/requirements.txt"
fi
echo "[3/4] Backend dependencies ready."

# 4. Install /Applications/Universal Downloader Pro.app launcher for 1-click GUI access
APP_DIR="/Applications/Universal Downloader Pro.app"
echo "[4/4] Setting up $APP_DIR ..."
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources"

cat > "$APP_DIR/Contents/Info.plist" << 'PLISTEOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key>
  <string>UniversalDownloaderPro</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>CFBundleIdentifier</key>
  <string>com.abubokkor.universaldownloaderpro</string>
  <key>CFBundleName</key>
  <string>Universal Downloader Pro</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0.0</string>
  <key>LSMinimumSystemVersion</key>
  <string>12.0</string>
  <key>LSUIElement</key>
  <true/>
</dict>
</plist>
PLISTEOF

cat > "$APP_DIR/Contents/MacOS/UniversalDownloaderPro" << LAUNCHEOF
#!/bin/bash
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy \\
      SSL_CERT_FILE REQUESTS_CA_BUNDLE CURL_CA_BUNDLE AWS_CA_BUNDLE \\
      GIT_SSL_CAINFO NODE_EXTRA_CA_CERTS PIP_CERT

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
if [ -d "/opt/homebrew/opt/expat/lib" ]; then
  export DYLD_LIBRARY_PATH="/opt/homebrew/opt/expat/lib"
fi

PROJECT_DIR="$PROJECT_DIR"
PYTHON_BIN="$PROJECT_DIR/.venv/bin/python"
APP_SCRIPT="$PROJECT_DIR/backend/app.py"
LOG_FILE="/tmp/universal-downloader-pro.log"
URL="http://localhost:5000"

if ! curl --noproxy "*" -sf "http://127.0.0.1:5000/api/config" >/dev/null 2>&1; then
  cd "\$PROJECT_DIR" || exit 1
  nohup "\$PYTHON_BIN" "\$APP_SCRIPT" > "\$LOG_FILE" 2>&1 &
  for _ in \$(seq 1 40); do
    if curl --noproxy "*" -sf "http://127.0.0.1:5000/api/config" >/dev/null 2>&1; then
      break
    fi
    sleep 0.25
  done
fi

CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
if [ -x "\$CHROME_BIN" ]; then
  nohup "\$CHROME_BIN" --app="\$URL" >/dev/null 2>&1 &
else
  open "\$URL"
fi
LAUNCHEOF
chmod +x "$APP_DIR/Contents/MacOS/UniversalDownloaderPro"

# Build Neo-Brutalist AppIcon.icns
ICONSET="/tmp/udp_icon_setup.iconset"
rm -rf "$ICONSET"
mkdir -p "$ICONSET"
"$PYTHON_BIN" - << 'PYEOF'
import struct, zlib

def write_png(path, w, h, pixels):
    raw = b''.join(b'\x00' + pixels[y*w*4:(y+1)*w*4] for y in range(h))
    def chunk(tag, data):
        return struct.pack('!I', len(data)) + tag + data + struct.pack('!I', zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack('!IIBBBBB', w, h, 8, 6, 0, 0, 0)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

def point_in_poly(x, y, poly):
    inside = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i+1)%len(poly)]
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-9) + x1):
            inside = not inside
    return inside

S, pad, rad, border = 512, 28, 88, 22
bolt = [(290, 95), (155, 275), (245, 275), (210, 417), (357, 232), (262, 232)]
buf = bytearray(S * S * 4)
for y in range(S):
    for x in range(S):
        idx = (y * S + x) * 4
        dx = max(pad + rad - x, 0, x - (S - pad - rad))
        dy = max(pad + rad - y, 0, y - (S - pad - rad))
        dist = (dx*dx + dy*dy) ** 0.5
        if dx == 0 and dy == 0:
            in_out = (pad <= x <= S - pad) and (pad <= y <= S - pad)
            in_in = (pad + border <= x <= S - pad - border) and (pad + border <= y <= S - pad - border)
        else:
            in_out = dist <= rad
            in_in = dist <= (rad - border)
        if not in_out:
            r, g, b, a = 0, 0, 0, 0
        elif not in_in:
            r, g, b, a = 23, 30, 25, 255
        elif point_in_poly(x, y, bolt):
            r, g, b, a = 23, 30, 25, 255
        else:
            r, g, b, a = 255, 225, 124, 255
        buf[idx:idx+4] = bytes((r, g, b, a))
write_png('/tmp/udp_512_setup.png', S, S, bytes(buf))
PYEOF
for sz in 16 32 128 256 512; do
  sips -z $sz $sz /tmp/udp_512_setup.png --out "$ICONSET/icon_${sz}x${sz}.png" >/dev/null
  sz2=$((sz * 2))
  sips -z $sz2 $sz2 /tmp/udp_512_setup.png --out "$ICONSET/icon_${sz}x${sz}@2x.png" >/dev/null 2>&1 || true
done
iconutil -c icns "$ICONSET" -o "$APP_DIR/Contents/Resources/AppIcon.icns"
rm -rf "$ICONSET" /tmp/udp_512_setup.png
codesign --force --deep --sign - "$APP_DIR" >/dev/null 2>&1 || true

echo ""
echo "Setup complete! Launching Universal Downloader Pro..."
"$APP_DIR/Contents/MacOS/UniversalDownloaderPro"
