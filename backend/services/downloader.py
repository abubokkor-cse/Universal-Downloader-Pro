"""Download queue and the background worker that runs yt-dlp."""
import os
import re
import signal
import subprocess
import sys
import threading
import time
import uuid

from config import load_config, get_output_folder
from services.events import broadcast

# ── State ─────────────────────────────────────────────────────────────────────
download_queue = []
history = []
queue_lock = threading.Lock()
is_downloading = False
current_process = None
current_item_id = None

YT_CMD_BASE = [sys.executable, '-m', 'yt_dlp']

# Format selectors: always merge best video + best audio within the height cap
FORMAT_ARGS = {
    'audio': ['-f', 'ba/best', '-x', '--audio-format', 'mp3'],
    '1080p': ['-f', 'bv*[height<=1080]+ba/b[height<=1080]'],
    '720p': ['-f', 'bv*[height<=720]+ba/b[height<=720]'],
    '480p': ['-f', 'bv*[height<=480]+ba/b[height<=480]'],
    '360p': ['-f', 'bv*[height<=360]+ba/b[height<=360]'],
}
BEST_FORMAT = ['-f', 'bv*+ba/b']

KNOWN_EXTENSIONS = ['.mp4', '.mkv', '.webm', '.mp3', '.m4a']

PROGRESS_RE = re.compile(
    r'\[download\]\s+([\d.]+)%\s+of\s+([\d.]+\s*\S+)\s+at\s+([\d.]+\s*\S+)\s+ETA\s+(\S+)'
)


# ── Serialisers ───────────────────────────────────────────────────────────────
def queue_data():
    return [
        {'id': i['id'], 'url': i['url'], 'filename': i.get('filename', ''),
         'quality': i.get('quality', 'best'),
         'lang_label': i.get('lang_label', ''),
         'downloaded_resolution': i.get('downloaded_resolution', ''),
         'status': i['status'], 'progress': i.get('progress', {})}
        for i in download_queue
    ]


def history_data():
    return [
        {'id': i['id'], 'url': i['url'], 'filename': i.get('filename', ''),
         'quality': i.get('quality', 'best'),
         'lang_label': i.get('lang_label', ''),
         'downloaded_resolution': i.get('downloaded_resolution', ''),
         'status': i['status'],
         'error': i.get('error', '')}
        for i in history[:30]
    ]


def state_event():
    return {'type': 'queue_update', 'queue': queue_data(), 'history': history_data()}


def _broadcast_state():
    broadcast(state_event())


# ── Public API ────────────────────────────────────────────────────────────────
def add_item(url, filename='', quality='best', format_id='', lang_label=''):
    global is_downloading
    item = {
        'id': str(uuid.uuid4())[:8],
        'url': url,
        'filename': filename,
        'quality': quality,
        'format_id': format_id,
        'lang_label': lang_label,
        'status': 'pending',
        'progress': {},
    }
    with queue_lock:
        download_queue.append(item)

    _broadcast_state()

    if not is_downloading:
        is_downloading = True
        threading.Thread(target=_worker, daemon=True).start()

    return item


def _terminate_process(proc):
    """Stop a running yt-dlp process (and its child ffmpeg/deno processes on POSIX)."""
    if not proc or proc.poll() is not None:
        return
    try:
        if os.name != 'nt':
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        else:
            proc.terminate()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def cancel_item(item_id):
    """Remove a pending item or abort an actively downloading item."""
    proc_to_stop = None
    with queue_lock:
        for item in download_queue:
            if item['id'] != item_id:
                continue
            if item['status'] == 'pending':
                download_queue.remove(item)
                _broadcast_state()
                return True
            if item['status'] in ('downloading', 'cancelling'):
                item['cancelled'] = True
                item['status'] = 'cancelling'
                if current_item_id == item_id:
                    proc_to_stop = current_process
                _broadcast_state()
                break
        else:
            return False

    if proc_to_stop:
        _terminate_process(proc_to_stop)
    return True


# ── Worker ────────────────────────────────────────────────────────────────────
def parse_progress(line):
    m = PROGRESS_RE.search(line)
    if m:
        return {
            'percent': float(m.group(1)),
            'size': m.group(2),
            'speed': m.group(3),
            'eta': m.group(4),
        }
    return None


def _next_pending():
    with queue_lock:
        for item in download_queue:
            if item['status'] == 'pending':
                item['status'] = 'downloading'
                return item
    return None


def _fetch_metadata(item, format_args, cookie_args):
    """Look up the real title and resolution before downloading (cancellable)."""
    global current_process, current_item_id
    proc = None
    try:
        cmd = YT_CMD_BASE + ['--simulate', '--no-warning', '--print', '%(title)s\n%(height)sp']
        cmd += format_args + cookie_args + [item['url']]
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=(os.name != 'nt'),
        )
        with queue_lock:
            current_process = proc
            current_item_id = item['id']
            should_stop = bool(item.get('cancelled'))
        if should_stop:
            _terminate_process(proc)

        stdout, _ = proc.communicate(timeout=15)
        if proc.returncode == 0 and not item.get('cancelled'):
            lines = [l.strip() for l in stdout.strip().split('\n') if l.strip()]
            if len(lines) >= 2:
                if not item.get('filename', '').strip():
                    item['filename'] = lines[0]
                item['downloaded_resolution'] = lines[1]
                _broadcast_state()
    except subprocess.TimeoutExpired:
        if proc:
            _terminate_process(proc)
            proc.wait()
    except Exception:
        pass
    finally:
        with queue_lock:
            current_process = None
            current_item_id = None


def _output_template(item, quality, output_folder):
    filename = item.get('filename', '').strip()
    if not filename:
        return os.path.join(output_folder, '%(title)s.%(ext)s')
    if quality == 'dub_m4a':
        if not any(filename.lower().endswith(ext) for ext in KNOWN_EXTENSIONS):
            return os.path.join(output_folder, f'{filename}.%(ext)s')
        return os.path.join(output_folder, filename)
    if not any(filename.lower().endswith(ext) for ext in KNOWN_EXTENSIONS):
        filename += '.mp3' if quality in ('audio', 'dub_mp3') else '.mp4'
    return os.path.join(output_folder, filename)


def _format_args_for_item(item):
    quality = item.get('quality', 'best')
    fmt_id = item.get('format_id', '').strip()
    if quality == 'dub_m4a' and fmt_id:
        return ['-f', fmt_id], True
    if quality == 'dub_mp3' and fmt_id:
        return ['-f', fmt_id, '-x', '--audio-format', 'mp3', '--audio-quality', '192K'], True
    if quality == 'dub_video' and fmt_id:
        return ['-f', f'bv*+{fmt_id}/b'], False
    return FORMAT_ARGS.get(quality, BEST_FORMAT), (quality == 'audio')


def _build_command(format_args, cookie_args, output_tpl, url, is_audio_only=False, use_impersonate=False):
    cmd = YT_CMD_BASE + [
        '--no-update',
        '--newline',
        '--concurrent-fragments', '8',
        '--http-chunk-size', '10M',  # short requests dodge YouTube's per-connection throttling
    ]
    if not is_audio_only:
        cmd.extend(['--merge-output-format', 'mp4'])
    if use_impersonate:
        # Dubbed tracks require Chrome TLS impersonation + player_client=all
        cmd.extend(['--impersonate', 'chrome', '--extractor-args', 'youtube:player_client=all'])
    return cmd + format_args + cookie_args + ['-o', output_tpl, url]


def _finish(item, status, error=None):
    with queue_lock:
        item['status'] = status
        if error:
            item['error'] = error
        if item in download_queue:
            download_queue.remove(item)
        history.insert(0, dict(item))


def _run_download(item):
    global current_process, current_item_id

    if item.get('cancelled'):
        _finish(item, 'cancelled')
        return

    config = load_config()
    output_folder = get_output_folder(config)
    os.makedirs(output_folder, exist_ok=True)

    quality = item.get('quality', 'best')
    format_args, is_audio_only = _format_args_for_item(item)
    is_dub = quality.startswith('dub_')
    is_yt = 'youtube.com' in item['url'].lower() or 'youtu.be' in item['url'].lower()

    cookies_from = config.get('cookies_from_browser', 'none')
    cookie_args = ['--cookies-from-browser', cookies_from] if (cookies_from != 'none' and not (is_dub and is_yt)) else []

    if not is_dub:
        _fetch_metadata(item, format_args, cookie_args)
        if item.get('cancelled'):
            _finish(item, 'cancelled')
            return
    elif item.get('lang_label'):
        item['downloaded_resolution'] = item['lang_label']
        _broadcast_state()

    output_tpl = _output_template(item, quality, output_folder)
    cmd = _build_command(format_args, cookie_args, output_tpl, item['url'], is_audio_only=is_audio_only, use_impersonate=(is_dub and is_yt))

    last_error_log = []
    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            start_new_session=(os.name != 'nt'),
        )
        with queue_lock:
            current_process = process
            current_item_id = item['id']
            should_stop_now = bool(item.get('cancelled'))

        if should_stop_now:
            _terminate_process(process)

        for line in process.stdout:
            if item.get('cancelled'):
                break
            line = line.strip()
            if not line:
                continue
            if 'error' in line.lower():
                last_error_log.append(line)
            progress = parse_progress(line)
            if progress:
                item['progress'] = progress
                broadcast({'type': 'progress', 'id': item['id'], 'progress': progress, 'log': line})
            else:
                broadcast({'type': 'log', 'id': item['id'], 'log': line})

        process.wait()
        with queue_lock:
            current_process = None
            current_item_id = None
            was_cancelled = bool(item.get('cancelled'))

        if was_cancelled:
            _finish(item, 'cancelled')
        elif process.returncode == 0:
            item['progress'] = {'percent': 100}
            _finish(item, 'done')
        else:
            _finish(item, 'error', last_error_log[-1] if last_error_log else None)

    except Exception as e:
        with queue_lock:
            current_process = None
            current_item_id = None
            was_cancelled = bool(item.get('cancelled'))
        if was_cancelled:
            _finish(item, 'cancelled')
        else:
            _finish(item, 'error', str(e))


def _worker():
    global is_downloading, current_process

    while True:
        item = _next_pending()
        if not item:
            is_downloading = False
            current_process = None
            broadcast({'type': 'idle'})
            return

        is_downloading = True
        _broadcast_state()
        _run_download(item)
        _broadcast_state()
        time.sleep(0.5)
