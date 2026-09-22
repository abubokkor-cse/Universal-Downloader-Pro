import os
import sys

# Configure Homebrew expat library if running on macOS
if sys.platform == 'darwin' and os.path.exists('/opt/homebrew/opt/expat/lib'):
    os.environ["DYLD_LIBRARY_PATH"] = "/opt/homebrew/opt/expat/lib"

from flask import Flask, render_template, request, jsonify, Response
import subprocess
import threading
import queue as queue_module
import json
import re
import uuid
import time

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.jinja_env.auto_reload = True

CONFIG_FILE = os.path.join(os.path.dirname(__file__), 'config.json')

# ── Global State ──────────────────────────────────────────────────────────────
download_queue = []
queue_lock = threading.Lock()
is_downloading = False
current_process = None
history = []

# SSE broadcast queue
sse_clients = []
sse_lock = threading.Lock()


# ── Config ────────────────────────────────────────────────────────────────────
def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    return {'output_folder': os.path.expanduser('~/Downloads')}


def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)


# ── SSE Broadcast ─────────────────────────────────────────────────────────────
def broadcast(data):
    payload = json.dumps(data)
    with sse_lock:
        dead = []
        for q in sse_clients:
            try:
                q.put(payload)
            except Exception:
                dead.append(q)
        for q in dead:
            sse_clients.remove(q)


# ── Progress Parser ───────────────────────────────────────────────────────────
def parse_progress(line):
    
    m = re.search(
        r'\[download\]\s+([\d.]+)%\s+of\s+([\d.]+\s*\S+)\s+at\s+([\d.]+\s*\S+)\s+ETA\s+(\S+)',
        line
    )
    if m:
        return {
            'percent': float(m.group(1)),
            'size': m.group(2),
            'speed': m.group(3),
            'eta': m.group(4),
        }
    return None


# ── Download Worker ───────────────────────────────────────────────────────────
def download_worker():
    global is_downloading, current_process

    while True:
        item = None
        with queue_lock:
            for q_item in download_queue:
                if q_item['status'] == 'pending':
                    item = q_item
                    item['status'] = 'downloading'
                    break

        if not item:
            is_downloading = False
            current_process = None
            broadcast({'type': 'idle'})
            return

        is_downloading = True
        broadcast({'type': 'queue_update', 'queue': _queue_data(), 'history': _history_data()})

        config = load_config()
        output_folder = config.get('output_folder', os.path.expanduser('~/Downloads'))
        os.makedirs(output_folder, exist_ok=True)

        quality = item.get('quality', 'best')
        custom_name = item.get('filename', '').strip()

        # Define format arguments to ensure video and audio streams are always merged
        if quality == 'audio':
            format_args = ['-f', 'ba/best', '-x', '--audio-format', 'mp3']
        elif quality == '1080p':
            format_args = ['-f', 'bv*[height<=1080]+ba/b[height<=1080]']
        elif quality == '720p':
            format_args = ['-f', 'bv*[height<=720]+ba/b[height<=720]']
        elif quality == '480p':
            format_args = ['-f', 'bv*[height<=480]+ba/b[height<=480]']
        elif quality == '360p':
            format_args = ['-f', 'bv*[height<=360]+ba/b[height<=360]']
        else:
            format_args = ['-f', 'bv*+ba/b']

        # Determine cookie arguments
        cookies_from = config.get('cookies_from_browser', 'none')
        cookie_args = []
        if cookies_from != 'none':
            cookie_args = ['--cookies-from-browser', cookies_from]

        # Get video metadata (actual title and resolution) before starting download
        try:
            meta_cmd = ['yt-dlp', '--simulate', '--no-warning', '--print', '%(title)s\n%(height)sp']
            meta_cmd.extend(format_args)
            meta_cmd.extend(cookie_args)
            meta_cmd.append(item['url'])
            meta_res = subprocess.run(meta_cmd, capture_output=True, text=True, timeout=15)
            if meta_res.returncode == 0:
                lines = [l.strip() for l in meta_res.stdout.strip().split('\n') if l.strip()]
                if len(lines) >= 2:
                    title = lines[0]
                    resolution = lines[1]
                    if not custom_name:
                        item['filename'] = title
                    item['downloaded_resolution'] = resolution
                    broadcast({'type': 'queue_update', 'queue': _queue_data(), 'history': _history_data()})
        except Exception:
            pass

        filename_to_use = item.get('filename', '').strip()
        default_ext = '.mp3' if quality == 'audio' else '.mp4'
        if filename_to_use:
            if not any(filename_to_use.lower().endswith(ext) for ext in ['.mp4', '.mkv', '.webm', '.mp3', '.m4a']):
                filename_to_use += default_ext
            output_tpl = os.path.join(output_folder, filename_to_use)
        else:
            output_tpl = os.path.join(output_folder, '%(title)s.%(ext)s')

        cmd = [
            'yt-dlp',
            '--no-update',
            '--newline',
            '--concurrent-fragments', '8',
            '--merge-output-format', 'mp4'
        ]
        cmd.extend(format_args)
        cmd.extend(cookie_args)
        cmd.extend(['-o', output_tpl, item['url']])

        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            current_process = process

            for line in process.stdout:
                line = line.strip()
                if not line:
                    continue
                progress = parse_progress(line)
                if progress:
                    item['progress'] = progress
                    broadcast({'type': 'progress', 'id': item['id'], 'progress': progress, 'log': line})
                else:
                    broadcast({'type': 'log', 'id': item['id'], 'log': line})

            process.wait()
            current_process = None

            with queue_lock:
                item['status'] = 'done' if process.returncode == 0 else 'error'
                item['progress'] = {'percent': 100} if process.returncode == 0 else item.get('progress', {})
                download_queue.remove(item)
                history.insert(0, dict(item))

        except Exception as e:
            with queue_lock:
                item['status'] = 'error'
                item['error'] = str(e)
                if item in download_queue:
                    download_queue.remove(item)
                history.insert(0, dict(item))
            current_process = None

        broadcast({'type': 'queue_update', 'queue': _queue_data(), 'history': _history_data()})
        time.sleep(0.5)


# ── Helpers ───────────────────────────────────────────────────────────────────
def _queue_data():
    return [
        {'id': i['id'], 'url': i['url'], 'filename': i.get('filename', ''),
         'quality': i.get('quality', 'best'),
         'downloaded_resolution': i.get('downloaded_resolution', ''),
         'status': i['status'], 'progress': i.get('progress', {})}
        for i in download_queue
    ]


def _history_data():
    return [
        {'id': i['id'], 'url': i['url'], 'filename': i.get('filename', ''),
         'quality': i.get('quality', 'best'),
         'downloaded_resolution': i.get('downloaded_resolution', ''),
         'status': i['status']}
        for i in history[:30]
    ]


# ── Routes ────────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/config', methods=['GET', 'POST'])
def config_route():
    if request.method == 'POST':
        data = request.json or {}
        cfg = load_config()
        cfg.update(data)
        save_config(cfg)
        return jsonify({'success': True, 'config': cfg})
    return jsonify(load_config())


def choose_folder_dialog(prompt="Select Output Folder"):
    if sys.platform == 'darwin':
        try:
            result = subprocess.run(
                ['osascript', '-e', f'POSIX path of (choose folder with prompt "{prompt}")'],
                capture_output=True, text=True, timeout=60
            )
            return result.stdout.strip().rstrip('/') if result.returncode == 0 else ''
        except Exception:
            return ''
    elif sys.platform == 'win32':
        try:
            ps_cmd = (
                '[System.Reflection.Assembly]::LoadWithPartialName("System.windows.forms") | Out-Null; '
                '$f = New-Object System.Windows.Forms.FolderBrowserDialog; '
                f'$f.Description = "{prompt}"; '
                'if($f.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK){ Write-Output $f.SelectedPath }'
            )
            res = subprocess.run(['powershell', '-NoProfile', '-Command', ps_cmd], capture_output=True, text=True, timeout=60)
            return res.stdout.strip() if res.returncode == 0 else ''
        except Exception:
            pass
    # Linux / Generic Tkinter fallback
    try:
        res = subprocess.run(['zenity', '--file-selection', '--directory', f'--title={prompt}'], capture_output=True, text=True, timeout=60)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        folder = filedialog.askdirectory(title=prompt)
        root.destroy()
        return folder or ''
    except Exception:
        return ''


def choose_file_dialog(prompt="Select File"):
    if sys.platform == 'darwin':
        try:
            result = subprocess.run(
                ['osascript', '-e', f'POSIX path of (choose file with prompt "{prompt}")'],
                capture_output=True, text=True, timeout=60
            )
            return result.stdout.strip() if result.returncode == 0 else ''
        except Exception:
            return ''
    elif sys.platform == 'win32':
        try:
            ps_cmd = (
                '[System.Reflection.Assembly]::LoadWithPartialName("System.windows.forms") | Out-Null; '
                f'$f = New-Object System.Windows.Forms.OpenFileDialog; $f.Title = "{prompt}"; '
                'if($f.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK){ Write-Output $f.FileName }'
            )
            res = subprocess.run(['powershell', '-NoProfile', '-Command', ps_cmd], capture_output=True, text=True, timeout=60)
            return res.stdout.strip() if res.returncode == 0 else ''
        except Exception:
            pass
    # Linux / Generic Tkinter fallback
    try:
        res = subprocess.run(['zenity', '--file-selection', f'--title={prompt}'], capture_output=True, text=True, timeout=60)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        fpath = filedialog.askopenfilename(title=prompt)
        root.destroy()
        return fpath or ''
    except Exception:
        return ''


@app.route('/api/browse-folder')
def browse_folder():
    try:
        folder = choose_folder_dialog("Select Output Folder")
        return jsonify({'folder': folder})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/queue', methods=['GET'])
def get_queue():
    return jsonify({'queue': _queue_data(), 'history': _history_data(), 'is_downloading': is_downloading})


@app.route('/api/queue/add', methods=['POST'])
def add_to_queue():
    global is_downloading
    data = request.json or {}
    url = data.get('url', '').strip()
    if not url:
        return jsonify({'error': 'URL is required'}), 400

    item = {
        'id': str(uuid.uuid4())[:8],
        'url': url,
        'filename': data.get('filename', '').strip(),
        'quality': data.get('quality', 'best').strip(),
        'status': 'pending',
        'progress': {},
    }

    with queue_lock:
        download_queue.append(item)

    broadcast({'type': 'queue_update', 'queue': _queue_data(), 'history': _history_data()})

    if not is_downloading:
        is_downloading = True
        t = threading.Thread(target=download_worker, daemon=True)
        t.start()

    return jsonify({'success': True, 'item': item})


@app.route('/api/queue/<item_id>', methods=['DELETE'])
def remove_item(item_id):
    with queue_lock:
        for item in download_queue:
            if item['id'] == item_id and item['status'] == 'pending':
                download_queue.remove(item)
                broadcast({'type': 'queue_update', 'queue': _queue_data(), 'history': _history_data()})
                return jsonify({'success': True})
    return jsonify({'error': 'Item not found or already downloading'}), 404


@app.route('/api/events')
def sse_events():
    def stream():
        q = queue_module.Queue()
        with sse_lock:
            sse_clients.append(q)
        # Send current state immediately
        yield f"data: {json.dumps({'type': 'queue_update', 'queue': _queue_data(), 'history': _history_data()})}\n\n"
        try:
            while True:
                try:
                    data = q.get(timeout=25)
                    yield f"data: {data}\n\n"
                except queue_module.Empty:
                    yield f"data: {json.dumps({'type': 'ping'})}\n\n"
        except GeneratorExit:
            with sse_lock:
                if q in sse_clients:
                    sse_clients.remove(q)

    return Response(
        stream(),
        mimetype='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no', 'Connection': 'keep-alive'},
    )


@app.route('/api/browse-file')
def browse_file():
    prompt = request.args.get('prompt', 'Select File')
    try:
        filepath = choose_file_dialog(prompt)
        return jsonify({'filepath': filepath})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/combine-media', methods=['POST'])
def combine_media():
    data = request.json or {}
    video_path = data.get('video_path', '').strip()
    audio_path = data.get('audio_path', '').strip()
    output_folder = data.get('output_folder', '').strip()
    output_name = data.get('output_name', '').strip()

    if not video_path or not os.path.exists(video_path):
        return jsonify({'error': 'Valid video file is required'}), 400
    if not audio_path or not os.path.exists(audio_path):
        return jsonify({'error': 'Valid audio file is required'}), 400

    if not output_folder:
        config = load_config()
        output_folder = config.get('output_folder', os.path.expanduser('~/Downloads'))

    os.makedirs(output_folder, exist_ok=True)

    if not output_name:
        base = os.path.splitext(os.path.basename(video_path))[0]
        output_name = f"{base}_combined.mp4"
    elif not output_name.lower().endswith('.mp4'):
        output_name += '.mp4'

    output_path = os.path.join(output_folder, output_name)

    # Stream copy ffmpeg command (1-sec merge, 0 CPU heating)
    cmd = [
        'ffmpeg', '-y',
        '-i', video_path,
        '-i', audio_path,
        '-c:v', 'copy',
        '-c:a', 'aac',
        '-shortest',
        output_path
    ]

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if res.returncode == 0:
            return jsonify({'success': True, 'output_path': output_path})
        else:
            return jsonify({'error': f"FFmpeg error: {res.stderr.strip()[-300:]}"}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    print("\n🎬  yt-dlp Web UI  →  http://localhost:5000\n")
    app.run(debug=False, host='0.0.0.0', port=5000, threaded=True)
