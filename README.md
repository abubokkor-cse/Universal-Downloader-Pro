# ⚡ Universal Downloader Pro • Queue 100+ Videos & Sleep. Download Any Protected 4K Stream.

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Flask-3.0+-000000?style=for-the-badge&logo=flask&logoColor=white" alt="Flask" />
  <img src="https://img.shields.io/badge/yt--dlp-2024+-red?style=for-the-badge&logo=youtube&logoColor=white" alt="yt-dlp" />
  <img src="https://img.shields.io/badge/FFmpeg-Hardware_Accel-007808?style=for-the-badge&logo=ffmpeg&logoColor=white" alt="FFmpeg" />
  <img src="https://img.shields.io/badge/Platform-Windows%20|%20macOS%20|%20Linux-blue?style=for-the-badge" alt="Cross-Platform" />
  <img src="https://img.shields.io/badge/UI_Style-Neo--Brutalist-ffe17c?style=for-the-badge&labelColor=171e19" alt="Neo-Brutalist" />
</p>

<p align="center">
  <img src="./docs/ytdlpneo.png" alt="Universal Downloader Pro UI Preview" width="100%" />
</p>

> **Queue 100+ videos overnight & sleep soundly.** High-performance Neo-Brutalist web application to download 4K/1080p videos from 1,000+ sites—including private Facebook Reels, member-only content, and raw protected `.m3u8` streams. Features browser cookie bot-bypass, real-time live queue monitoring, and instant 1-second lossless audio/video merging.

---

## ✨ Features

- 🎨 **Neo-Brutalist Interface**: Built with high-impact aesthetics (`#ffe17c` yellow, `#171e19` charcoal, `#b7c6c2` sage), 2px solid black borders, 0-blur hard shadows, tactile push buttons, and a macOS-inspired browser dashboard.
- 📺 **4K Ultra HD & 1080p Support**: Download video streams in original high bitrate or convert to standalone MP3 audio.
- 🎧 **Multi-Language Dubbed Audio Tracks**: Select **Dubbed Audio Tracks** in Target Quality to inspect all available original & AI-dubbed audio languages (via Chrome TLS impersonation) and download as original audio, MP3, or merged with Best Video.
- 📝 **Subtitle Downloader (SRT / VTT / TXT)**: Select **Subtitles** in Target Quality to search manual & auto-generated captions across 150+ languages and save clean `.srt`, `.vtt`, or `.txt` files directly to your output folder.
- ⚡ **Instant 1-Second Media Combiner**: Merge separate video (`.mp4`, `.mkv`, `.mov`) and audio files (`.mp3`, `.wav`, `.m4a`) in 1–2 seconds via lossless stream copy (`-c:v copy -c:a aac`) without heating your laptop or spinning fans.
- 🚀 **8-Fragment Concurrency & 10MB HTTP Chunking**: Downloads HLS/DASH fragments concurrently and uses 10MB HTTP chunks to bypass single-stream throttling.
- 🛑 **Live Cancel & Real-Time Queue (SSE)**: Server-Sent Events stream live progress, speed, ETA, and logs, with instant cancellation for both pending and active downloads.
- 🍪 **Bot & DRM Cookie Bypass**: Seamlessly share browser session cookies (**Chrome, Edge, Firefox, Safari, Brave**) to bypass bot detection, age gates, and download member-only/private videos.
- 🖥️ **Cross-Platform Native Dialogs**: Automatically triggers native folder and file pickers across **Windows** (PowerShell Forms), **macOS** (Finder AppleScript), and **Linux** (Zenity/Tkinter).

---

## 📁 Project Structure

```text
Universal-Downloader-Pro/
├── frontend/                   # Client UI (static HTML, CSS, JS)
│   ├── index.html              # Neo-Brutalist single-page dashboard
│   ├── css/
│   │   └── style.css           # Neo-Brutalist theme & layout styles
│   └── js/
│       └── app.js              # SSE listener, queue & combiner client logic
├── backend/                    # Flask API server & download workers
│   ├── app.py                  # Flask entry point & frontend static server
│   ├── config.py               # Path resolution & config persistence
│   ├── routes.py               # REST & SSE API routes (/api/*)
│   ├── requirements.txt        # Python dependencies
│   └── services/
│       ├── downloader.py       # Queue manager, yt-dlp worker & progress parser
│       ├── extractor.py        # Dubbed audio track & subtitle extractor
│       ├── events.py           # Server-Sent Events (SSE) broadcaster
│       ├── media.py            # Lossless FFmpeg video/audio combiner
│       └── dialogs.py          # Cross-platform native folder/file pickers
├── docs/
│   └── ytdlpneo.png            # Hero preview graphic
├── Start-Windows.bat           # 1-Click Windows auto-installer & launcher
├── Start-Mac.command           # 1-Click macOS auto-installer & .app creator
├── start-linux.sh              # 1-Click Linux auto-installer & launcher
├── .gitignore                  # Ignore venvs, media files, logs & local config
└── README.md                   # Documentation & setup guide
```

---

## ⚡ 1-Click Auto Setup (Recommended for New Users)

No manual Python, FFmpeg, or terminal commands needed! Download or clone the repo and run the launcher for your OS — it automatically installs any missing prerequisites (**Python**, **FFmpeg**, **Deno**, and Python packages) and opens the app:

- **🪟 Windows 10 / 11:** Double-click **`Start-Windows.bat`**
  *(Auto-installs Python, FFmpeg, and Deno via `winget`, creates `.venv`, installs dependencies, and opens the Chrome App window.)*
- **🍏 macOS:** Double-click **`Start-Mac.command`** *(or run `bash Start-Mac.command` if Gatekeeper asks the first time)*
  *(Auto-installs Homebrew, Python, FFmpeg, and Deno if missing, creates `.venv`, installs **`/Applications/Universal Downloader Pro.app`** so you can put it in your Dock, and launches the app.)*
- **🐧 Linux:** Run **`./start-linux.sh`**
  *(Auto-installs Python, FFmpeg, and Deno, sets up `.venv`, and opens the app.)*

> 💡 You can also check tool health (`FFmpeg`, `Deno`, `Chrome TLS`) and update `yt-dlp` with 1 click anytime inside the **Storage & Cookie Bypass** card.

---

## 🛠️ Manual Setup (Developers)

### Prerequisites

Make sure you have installed:
1. **Python 3.9+** ([python.org](https://www.python.org/downloads/))
2. **FFmpeg** (Required for combining video & audio streams)
3. **Deno** (Required by `yt-dlp` for YouTube JS challenges)

---

### 🍏 macOS Installation

1. **Clone or download the project**:
   ```bash
   git clone https://github.com/abubokkor-cse/Universal-Downloader-Pro.git
   cd Universal-Downloader-Pro
   ```

2. **Install FFmpeg & yt-dlp (via Homebrew)**:
   ```bash
   brew install ffmpeg yt-dlp
   ```

3. **Create a virtual environment & install Python requirements**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r backend/requirements.txt
   ```

4. **Launch the application**:
   ```bash
   python backend/app.py
   ```
   Open your browser at: **[http://localhost:5000](http://localhost:5000)**

---

### 🪟 Windows Installation

1. **Clone or extract the project folder**:
   ```powershell
   git clone https://github.com/abubokkor-cse/Universal-Downloader-Pro.git
   cd Universal-Downloader-Pro
   ```

2. **Install FFmpeg** (choose one):
   * Using Windows Package Manager (recommended):
     ```powershell
     winget install Gyan.FFmpeg
     ```
   * Or using Chocolatey:
     ```powershell
     choco install ffmpeg
     ```

3. **Create a virtual environment & install Python requirements**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r backend/requirements.txt
   ```

4. **Launch the application**:
   ```powershell
   python backend/app.py
   ```
   Open your browser at: **[http://localhost:5000](http://localhost:5000)**

---

### 🐧 Linux (Ubuntu / Debian / Arch)

1. **Install FFmpeg**:
   ```bash
   # Debian / Ubuntu / Mint
   sudo apt update && sudo apt install -y ffmpeg

   # Arch Linux
   sudo pacman -S ffmpeg
   ```

2. **Setup virtual environment & run**:
   ```bash
   git clone https://github.com/abubokkor-cse/Universal-Downloader-Pro.git
   cd Universal-Downloader-Pro
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r backend/requirements.txt
   python backend/app.py
   ```
   Open your browser at: **[http://localhost:5000](http://localhost:5000)**

---

## 💡 How to Use

1. **Set Your Output Folder**:
   Click **Browse** under *Storage & Cookie Bypass* to choose where videos will be saved.
2. **Select Cookie Browser (Optional)**:
   If downloading from YouTube or Facebook and encountering bot verification or sign-in blocks, select **Google Chrome** (or Edge/Firefox).
3. **Add Video, Dubbed Audio, or Subtitles**:
   * Paste any video link (YouTube, Facebook Reel, TikTok, Dailymotion, etc.).
   * Choose target quality: **Best (up to 4K)**, **1080p**, **720p**, **Audio Only (MP3)**, **Dubbed Audio Tracks**, or **Subtitles (SRT / VTT / TXT)**.
   * For standard video/audio, click **Add Video To Queue**. For dubbed audio or subtitles, pick your language & format directly in the expanded panel.
4. **Instant 1-Second Media Combiner**:
   * Click **Video** to choose any video file.
   * Click **Audio** to choose a separate voiceover/soundtrack file.
   * Click **Merge Video & Audio Instantly** — merged in 1 second with 0 CPU heating!

---

## 🛠️ Tech Stack

- **Backend**: Python, Flask, Subprocess, SSE (Server-Sent Events)
- **Engine**: yt-dlp & FFmpeg
- **Frontend**: Vanilla HTML5, Modern CSS, Space Grotesk & Plus Jakarta Sans, Font Awesome 6
- **Architecture**: Lightweight single-process server with non-blocking threaded download workers

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
Feel free to star ⭐️, fork, and contribute!
