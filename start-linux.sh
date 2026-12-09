#!/usr/bin/env bash
set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

echo "==================================================="
echo "  Universal Downloader Pro - Linux Auto Setup"
echo "==================================================="
echo ""

# 1. Install system prerequisites (python3, venv, ffmpeg, curl)
if ! command -v python3 >/dev/null 2>&1 || ! command -v ffmpeg >/dev/null 2>&1; then
  echo "[1/4] Installing Python 3 and FFmpeg..."
  if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update && sudo apt-get install -y python3 python3-venv python3-pip ffmpeg curl unzip
  elif command -v dnf >/dev/null 2>&1; then
    sudo dnf install -y python3 ffmpeg curl unzip
  elif command -v pacman >/dev/null 2>&1; then
    sudo pacman -Sy --noconfirm python ffmpeg curl unzip
  else
    echo "Please install python3, python3-venv, and ffmpeg using your distro package manager."
    exit 1
  fi
else
  echo "[1/4] Python 3 and FFmpeg ready."
fi

# 2. Install Deno if missing (for YouTube JS challenges)
export PATH="$HOME/.deno/bin:$PATH"
if ! command -v deno >/dev/null 2>&1; then
  echo "[2/4] Installing Deno..."
  curl -fsSL https://deno.land/install.sh | sh -s -- -y
  export PATH="$HOME/.deno/bin:$PATH"
else
  echo "[2/4] Deno ready."
fi

# 3. Create .venv & install Python requirements
PYTHON_BIN="$PROJECT_DIR/.venv/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
  echo "[3/4] Creating Python virtual environment..."
  python3 -m venv "$PROJECT_DIR/.venv"
fi

if ! "$PYTHON_BIN" -c "import flask, yt_dlp, curl_cffi" >/dev/null 2>&1; then
  echo "[3/4] Installing backend dependencies..."
  "$PYTHON_BIN" -m pip install --upgrade pip
  "$PYTHON_BIN" -m pip install -r "$PROJECT_DIR/backend/requirements.txt"
fi
echo "[3/4] Backend dependencies ready."

# 4. Launch server and open browser
echo "[4/4] Launching Universal Downloader Pro at http://localhost:5000 ..."
if ! curl -sf "http://127.0.0.1:5000/api/config" >/dev/null 2>&1; then
  nohup "$PYTHON_BIN" "$PROJECT_DIR/backend/app.py" > /tmp/universal-downloader-pro.log 2>&1 &
  for _ in $(seq 1 40); do
    if curl -sf "http://127.0.0.1:5000/api/config" >/dev/null 2>&1; then
      break
    fi
    sleep 0.25
  done
fi

if command -v google-chrome >/dev/null 2>&1; then
  nohup google-chrome --app=http://localhost:5000 >/dev/null 2>&1 &
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open http://localhost:5000 >/dev/null 2>&1 &
fi
echo "Running! Logs: /tmp/universal-downloader-pro.log"
