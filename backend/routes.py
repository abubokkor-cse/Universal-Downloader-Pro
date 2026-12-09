"""HTTP API used by the frontend. Mounted at /api."""
import shutil
import subprocess
import sys

from flask import Blueprint, Response, jsonify, request

from config import load_config, save_config
from services import dialogs, downloader, events, extractor, media

api = Blueprint('api', __name__)


@api.route('/config', methods=['GET', 'POST'])
def config_route():
    if request.method == 'POST':
        cfg = load_config()
        cfg.update(request.json or {})
        save_config(cfg)
        return jsonify({'success': True, 'config': cfg})
    return jsonify(load_config())


@api.route('/browse-folder')
def browse_folder():
    try:
        return jsonify({'folder': dialogs.choose_folder('Select Output Folder')})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api.route('/browse-file')
def browse_file():
    prompt = request.args.get('prompt', 'Select File')
    try:
        return jsonify({'filepath': dialogs.choose_file(prompt)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api.route('/queue', methods=['GET'])
def get_queue():
    return jsonify({
        'queue': downloader.queue_data(),
        'history': downloader.history_data(),
        'is_downloading': downloader.is_downloading,
    })


@api.route('/queue/add', methods=['POST'])
def add_to_queue():
    data = request.json or {}
    url = data.get('url', '').strip()
    if not url:
        return jsonify({'error': 'URL is required'}), 400
    item = downloader.add_item(
        url,
        filename=data.get('filename', '').strip(),
        quality=data.get('quality', 'best').strip(),
        format_id=data.get('format_id', '').strip(),
        lang_label=data.get('lang_label', '').strip(),
    )
    return jsonify({'success': True, 'item': item})


@api.route('/extract', methods=['POST'])
def extract_tracks():
    data = request.json or {}
    url = data.get('url', '').strip()
    if not url:
        return jsonify({'error': 'URL is required'}), 400
    try:
        result = extractor.extract_info(url)
        return jsonify({'success': True, 'data': result})
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@api.route('/subtitles/download', methods=['POST'])
def download_subtitle_route():
    data = request.json or {}
    url = data.get('url', '').strip()
    lang = data.get('lang', 'en').strip()
    fmt = data.get('fmt', 'srt').strip()
    filename = data.get('filename', '').strip()
    if not url:
        return jsonify({'error': 'URL is required'}), 400
    try:
        res = extractor.download_subtitle(url, lang_code=lang, fmt=fmt, custom_name=filename)
        return jsonify({'success': True, **res})
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@api.route('/queue/<item_id>', methods=['DELETE'])
def remove_item(item_id):
    if downloader.cancel_item(item_id):
        return jsonify({'success': True})
    return jsonify({'error': 'Item not found'}), 404


@api.route('/events')
def sse_events():
    return Response(
        events.stream(downloader.state_event()),
        mimetype='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no', 'Connection': 'keep-alive'},
    )


@api.route('/combine-media', methods=['POST'])
def combine_media():
    data = request.json or {}
    try:
        output_path = media.combine(
            data.get('video_path', '').strip(),
            data.get('audio_path', '').strip(),
            data.get('output_folder', '').strip(),
            data.get('output_name', '').strip(),
        )
        return jsonify({'success': True, 'output_path': output_path})
    except media.MediaError as e:
        return jsonify({'error': str(e)}), e.status


@api.route('/system-status', methods=['GET'])
def system_status():
    ytdlp_ver = ''
    try:
        import yt_dlp.version
        ytdlp_ver = yt_dlp.version.__version__
    except Exception:
        pass
    try:
        import curl_cffi  # noqa: F401
        has_curl_cffi = True
    except Exception:
        has_curl_cffi = False

    return jsonify({
        'ytdlp_version': ytdlp_ver,
        'ffmpeg': bool(shutil.which('ffmpeg')),
        'deno': bool(shutil.which('deno')),
        'curl_cffi': has_curl_cffi,
    })


@api.route('/update-ytdlp', methods=['POST'])
def update_ytdlp():
    try:
        res = subprocess.run(
            [sys.executable, '-m', 'pip', 'install', '-U', 'yt-dlp', 'curl_cffi'],
            capture_output=True, text=True, timeout=120,
        )
        if res.returncode != 0:
            err = (res.stderr or res.stdout or '').strip()
            return jsonify({'error': err[-300:] or 'Update failed'}), 500
        ver_res = subprocess.run(
            [sys.executable, '-m', 'yt_dlp', '--version'],
            capture_output=True, text=True, timeout=15,
        )
        return jsonify({'success': True, 'version': ver_res.stdout.strip()})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
