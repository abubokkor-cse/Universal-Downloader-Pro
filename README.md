# ⚡ yt-dlp Neo • Queue 100+ Videos & Sleep. Download Any Protected 4K Stream.

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Flask-3.0+-000000?style=for-the-badge&logo=flask&logoColor=white" alt="Flask" />
  <img src="https://img.shields.io/badge/yt--dlp-2024+-red?style=for-the-badge&logo=youtube&logoColor=white" alt="yt-dlp" />
  <img src="https://img.shields.io/badge/FFmpeg-Hardware_Accel-007808?style=for-the-badge&logo=ffmpeg&logoColor=white" alt="FFmpeg" />
  <img src="https://img.shields.io/badge/Platform-Windows%20|%20macOS%20|%20Linux-blue?style=for-the-badge" alt="Cross-Platform" />
  <img src="https://img.shields.io/badge/UI_Style-Neo--Brutalist-ffe17c?style=for-the-badge&labelColor=171e19" alt="Neo-Brutalist" />
</p>

<p align="center">
  <img src="./ytdlpneo.png" alt="yt-dlp Neo UI Preview" width="100%" />
</p>

> **Queue 100+ videos overnight & sleep soundly.** High-performance Neo-Brutalist web application to download 4K/1080p videos from 1,000+ sites—including private Facebook Reels, member-only content, and raw protected `.m3u8` streams. Features browser cookie bot-bypass, real-time live queue monitoring, and instant 1-second lossless audio/video merging.

---

## ✨ Features

- 🎨 **Neo-Brutalist Interface**: Built with high-impact aesthetics (`#ffe17c` yellow, `#171e19` charcoal, `#b7c6c2` sage), 2px solid black borders, 0-blur hard shadows, tactile push buttons, and a macOS-inspired browser dashboard.
- 📺 **4K Ultra HD & 1080p Support**: Download video streams in original high bitrate or convert to standalone MP3 audio.
- ⚡ **Instant 1-Second Media Combiner**: Merge separate video (`.mp4`, `.mkv`, `.mov`) and audio files (`.mp3`, `.wav`, `.m4a`) in 1–2 seconds via lossless stream copy (`-c:v copy -c:a aac`) without heating your laptop or spinning fans.
- 🚀 **8-Fragment Concurrency**: Downloads HLS and DASH video fragments concurrently with 8 parallel HTTP streams for maximum speed.
- 🍪 **Bot & DRM Cookie Bypass**: Seamlessly share browser session cookies (**Chrome, Edge, Firefox, Safari, Brave**) to bypass bot detection, age gates, and download member-only/private videos.
- 📡 **Real-Time Live Queue (SSE)**: Server-Sent Events stream live download progress, speed, ETA, file size, and terminal logs without page refreshing.
- 🖥️ **Cross-Platform Native Dialogs**: Automatically triggers native folder and file pickers across **Windows** (PowerShell Forms), **macOS** (Finder AppleScript), and **Linux** (Zenity/Tkinter).

---

## 📁 Project Structure

```text
yt-dlp-neo/
├── app.py                  # Flask backend server & queue manager
├── config.json             # Persistent user settings (output folder & cookies)
├── requirements.txt        # Python library dependencies
├── .gitignore              # Git ignore rules for media, logs, and venvs
├── README.md               # Documentation & setup guide
├── ytdlpneo.png            # Hero preview graphic
└── templates/
    └── index.html          # Neo-Brutalist single-page UI
```

---

## 🚀 Quick Start Guide

### Prerequisites

Make sure you have installed:
1. **Python 3.9+** ([python.org](https://www.python.org/downloads/))
2. **FFmpeg** (Required for combining video & audio streams)

---

### 🍏 macOS Installation

1. **Clone or download the project**:
   ```bash
   git clone https://github.com/your-username/yt-dlp-neo.git
   cd yt-dlp-neo
   ```

2. **Install FFmpeg & yt-dlp (via Homebrew)**:
   ```bash
   brew install ffmpeg yt-dlp
   ```

3. **Create a virtual environment & install Python requirements**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

4. **Launch the application**:
   ```bash
   python app.py
   ```
   Open your browser at: **[http://localhost:5000](http://localhost:5000)**

---

### 🪟 Windows Installation

1. **Clone or extract the project folder**:
   ```powershell
   git clone https://github.com/your-username/yt-dlp-neo.git
   cd yt-dlp-neo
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
   pip install -r requirements.txt
   ```

4. **Launch the application**:
   ```powershell
   python app.py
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
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python app.py
   ```
   Open your browser at: **[http://localhost:5000](http://localhost:5000)**

---

## 💡 How to Use

1. **Set Your Output Folder**:
   Click **Browse** under *Storage & Cookie Bypass* to choose where videos will be saved.
2. **Select Cookie Browser (Optional)**:
   If downloading from YouTube or Facebook and encountering bot verification or sign-in blocks, select **Google Chrome** (or Edge/Firefox).
3. **Add Video to Download**:
   * Paste any video link (YouTube, Facebook Reel, TikTok, Dailymotion, etc.).
   * Choose target quality: **Best (up to 4K)**, **1080p**, **720p**, or **Audio Only (MP3)**.
   * Click **Add Video To Queue**.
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
