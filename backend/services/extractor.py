"""Extract multi-language dubbed audio tracks and download clean subtitles via yt-dlp."""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qs, urlparse

from config import get_output_folder, load_config

YT_CMD_BASE = [sys.executable, '-m', 'yt_dlp']
CACHE_TTL = 300  # 5 minutes
EXTRACT_TIMEOUT = 45
BLOCKED_PROTOCOLS = {'m3u8', 'm3u8_native', 'http_dash_segments'}

_cache = {}
_cache_lock = threading.Lock()

LANG_NAMES = {
    'en': 'English', 'en-US': 'English (US)', 'en-GB': 'English (UK)', 'en-IN': 'English (India)',
    'hi': 'Hindi', 'hi-Latn': 'Hindi (Latin)', 'bn': 'Bangla', 'ja': 'Japanese', 'ko': 'Korean',
    'fr': 'French', 'fr-FR': 'French', 'fr-CA': 'French (Canada)', 'de': 'German', 'de-DE': 'German',
    'es': 'Spanish', 'es-US': 'Spanish (US)', 'es-ES': 'Spanish (Spain)', 'es-419': 'Spanish (Latin America)',
    'pt': 'Portuguese', 'pt-BR': 'Portuguese (BR)', 'pt-PT': 'Portuguese (PT)',
    'it': 'Italian', 'it-IT': 'Italian', 'ru': 'Russian', 'zh': 'Chinese',
    'zh-CN': 'Chinese (Simplified)', 'zh-Hans': 'Chinese (Simplified)',
    'zh-Hant': 'Chinese (Traditional)', 'zh-TW': 'Chinese (Traditional)',
    'ar': 'Arabic', 'tr': 'Turkish', 'th': 'Thai', 'vi': 'Vietnamese',
    'id': 'Indonesian', 'ms': 'Malay', 'pl': 'Polish', 'nl': 'Dutch',
    'sv': 'Swedish', 'da': 'Danish', 'no': 'Norwegian', 'fi': 'Finnish',
    'uk': 'Ukrainian', 'cs': 'Czech', 'ro': 'Romanian', 'el': 'Greek',
    'he': 'Hebrew', 'fa': 'Persian', 'ur': 'Urdu', 'ta': 'Tamil',
    'te': 'Telugu', 'mr': 'Marathi', 'gu': 'Gujarati', 'kn': 'Kannada',
    'ml': 'Malayalam', 'pa': 'Punjabi', 'sw': 'Swahili',
}

KEEP_HYPHEN_LANGS = {'zh-Hans', 'zh-Hant', 'zh-TW', 'zh-CN', 'en-US', 'en-GB', 'en-IN', 'pt-BR', 'pt-PT', 'es-419', 'es-ES', 'es-US', 'fr-CA', 'fr-FR'}


def normalize_url(raw_url):
    """Normalize short youtu.be URLs and strip tracking query params."""
    try:
        parsed = urlparse(raw_url)
        host = parsed.netloc.lower()
        if host == 'youtu.be':
            vid = parsed.path.lstrip('/').split('/')[0]
            if vid:
                return f'https://www.youtube.com/watch?v={vid}'
        if host.endswith('youtube.com'):
            vid = parse_qs(parsed.query).get('v', [None])[0]
            if vid:
                return f'https://www.youtube.com/watch?v={vid}'
    except Exception:
        pass
    return raw_url


def _is_youtube(url):
    low = url.lower()
    return 'youtube.com' in low or 'youtu.be' in low


def _safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]+', '_', name).strip() or 'download'


def _run_ytdlp_json(url, player_client=None, use_impersonate=False, cookies_from='none'):
    cmd = YT_CMD_BASE + [
        '--no-update',
        '--no-warnings',
        '--dump-single-json',
        '--skip-download',
        '--no-playlist',
    ]
    if _is_youtube(url):
        if use_impersonate:
            cmd.extend(['--impersonate', 'chrome'])
        if player_client:
            cmd.extend(['--extractor-args', f'youtube:player_client={player_client}'])
    if cookies_from and cookies_from != 'none':
        cmd.extend(['--cookies-from-browser', cookies_from])
    cmd.append(url)

    res = subprocess.run(cmd, capture_output=True, text=True, timeout=EXTRACT_TIMEOUT)
    if res.returncode != 0:
        err = (res.stderr or res.stdout or '').strip()
        raise RuntimeError(err.splitlines()[-1] if err else f'yt-dlp exited with {res.returncode}')
    return json.loads(res.stdout)


def _process_info(info):
    all_formats = info.get('formats') or []
    video = {
        'id': info.get('id') or '',
        'title': info.get('title') or 'Unknown Title',
        'thumbnail': info.get('thumbnail') or '',
        'duration': info.get('duration') or 0,
        'uploader': info.get('uploader') or info.get('channel') or 'Unknown',
    }

    audio_formats = [f for f in all_formats if f.get('acodec') not in (None, 'none') and f.get('vcodec') in (None, 'none')]
    if not audio_formats:
        audio_formats = [f for f in all_formats if f.get('acodec') not in (None, 'none')]

    lang_groups = {}
    for f in audio_formats:
        code = f.get('language') or 'default'
        lang_groups.setdefault(code, []).append(f)

    has_explicit_orig = any('original' in (f.get('format_note') or '').lower() for f in audio_formats)
    audio_tracks = []

    for code, fmts in lang_groups.items():
        fmts.sort(key=lambda f: (
            1 if (f.get('url') and f.get('protocol') and f.get('protocol') not in BLOCKED_PROTOCOLS) else 0,
            f.get('abr') or 0,
            0 if 'drc' in (f.get('format_id') or '') else 1,
        ), reverse=True)

        best = fmts[0]
        notes = [(f.get('format_note') or '').lower() for f in fmts]
        first_note = (best.get('format_note') or '').split(',')[0].split(' - ')[0].strip()

        lang_name = LANG_NAMES.get(code) or first_note or 'Original Audio'
        if lang_name.lower() in ('default', 'dash audio', ''):
            lang_name = 'Original Audio'

        is_original = (
            code == 'default'
            or any('original' in n for n in notes)
            or (not has_explicit_orig and any('default' in n and 'dubbed' not in n for n in notes))
        )
        if is_original and 'original' not in lang_name.lower():
            lang_name = f'{lang_name} (Original)'

        is_dubbed = any('dubbed' in n for n in notes)

        audio_tracks.append({
            'langCode': code,
            'langName': lang_name,
            'isOriginal': is_original,
            'isDubbed': is_dubbed,
            'formatId': best.get('format_id') or 'ba',
            'ext': best.get('ext') or 'm4a',
            'bitrate': round(best.get('abr') or 0),
            'filesize': best.get('filesize') or best.get('filesize_approx') or 0,
        })

    audio_tracks.sort(key=lambda t: (0 if t['isOriginal'] else 1, t['langName'].lower()))

    # Subtitles: manual first, then auto-generated
    sub_map = {}
    for is_auto, source in [(False, info.get('subtitles') or {}), (True, info.get('automatic_captions') or {})]:
        for code, entries in source.items():
            if code in sub_map or not entries:
                continue
            # Skip YouTube translated caption pairs like "en-bn" while keeping valid regional codes
            if '-' in code and code not in KEEP_HYPHEN_LANGS and not is_auto:
                pass
            elif '-' in code and code not in KEEP_HYPHEN_LANGS and is_auto:
                continue
            name = (entries[0].get('name') if isinstance(entries[0], dict) else None) or LANG_NAMES.get(code) or code
            sub_map[code] = {
                'langCode': code,
                'langName': name,
                'isAutoGenerated': is_auto,
            }

    subtitles = sorted(sub_map.values(), key=lambda s: (1 if s['isAutoGenerated'] else 0, s['langName'].lower()))

    return {
        'video': video,
        'audioTracks': audio_tracks,
        'subtitles': subtitles,
    }


def extract_info(raw_url):
    """Extract available dubbed audio tracks & subtitles with 5-minute caching."""
    url = normalize_url(raw_url.strip())
    config = load_config()
    cookies_from = config.get('cookies_from_browser', 'none')
    cache_key = (url, cookies_from)

    with _cache_lock:
        entry = _cache.get(cache_key)
        if entry and (time.time() - entry['ts'] < CACHE_TTL):
            return entry['data']

    if _is_youtube(url):
        strategies = [
            {'player_client': 'all', 'use_impersonate': True, 'cookies': 'none'},
            {'player_client': 'tv_samsung,web_safari,web_embedded', 'use_impersonate': True, 'cookies': 'none'},
            {'player_client': 'all', 'use_impersonate': False, 'cookies': cookies_from},
        ]
        if cookies_from and cookies_from != 'none':
            strategies.insert(2, {'player_client': 'all', 'use_impersonate': True, 'cookies': cookies_from})
    else:
        strategies = [
            {'player_client': None, 'use_impersonate': False, 'cookies': cookies_from},
            {'player_client': None, 'use_impersonate': False, 'cookies': 'none'},
        ]

    best_result = None
    last_error = None

    for strat in strategies:
        try:
            info = _run_ytdlp_json(
                url,
                player_client=strat['player_client'],
                use_impersonate=strat['use_impersonate'],
                cookies_from=strat['cookies'],
            )
            result = _process_info(info)
            if len(result['audioTracks']) > 1:
                best_result = result
                break
            if not best_result or len(result['audioTracks']) > len(best_result['audioTracks']):
                best_result = result
        except Exception as e:
            last_error = e

    if not best_result:
        raise RuntimeError(str(last_error) if last_error else 'Could not extract tracks for this URL')

    if len(best_result['audioTracks']) > 1 or best_result['subtitles']:
        with _cache_lock:
            _cache[cache_key] = {'ts': time.time(), 'data': best_result}

    return best_result


def _parse_vtt_cues(vtt_text):
    """Parse VTT text into deduplicated cues (handles YouTube rolling auto-captions)."""
    lines = vtt_text.splitlines()
    time_re = re.compile(r'((?:\d{2}:)?\d{2}:\d{2}\.\d{3})')
    raw_cues = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if '-->' in line:
            parts = line.split('-->', 1)
            m1 = time_re.search(parts[0])
            m2 = time_re.search(parts[1])
            if m1 and m2:
                start = m1.group(1)
                end = m2.group(1)
                if start.count(':') == 1:
                    start = '00:' + start
                if end.count(':') == 1:
                    end = '00:' + end
                i += 1
                text_lines = []
                while i < len(lines) and lines[i].strip() != '':
                    cleaned = html.unescape(re.sub(r'<[^>]+>', '', lines[i])).strip()
                    if cleaned:
                        text_lines.append(cleaned)
                    i += 1
                text = '\n'.join(text_lines).strip()
                if text:
                    raw_cues.append({'start': start, 'end': end, 'text': text})
                continue
        i += 1

    # Deduplicate overlapping auto-caption lines
    deduped = []
    for cue in raw_cues:
        if deduped and deduped[-1]['text'] == cue['text']:
            deduped[-1]['end'] = cue['end']
        else:
            deduped.append(cue)
    return deduped


def _format_cues(cues, fmt):
    if fmt == 'srt':
        out = []
        for idx, c in enumerate(cues, 1):
            s = c['start'].replace('.', ',')
            e = c['end'].replace('.', ',')
            out.append(f'{idx}\n{s} --> {e}\n{c["text"]}\n')
        return '\n'.join(out).strip() + '\n'
    if fmt == 'txt':
        lines = []
        for c in cues:
            for line in c['text'].splitlines():
                if not lines or lines[-1] != line:
                    lines.append(line)
        return '\n'.join(lines).strip() + '\n'
    # vtt
    out = ['WEBVTT\n']
    for c in cues:
        out.append(f'{c["start"]} --> {c["end"]}\n{c["text"]}\n')
    return '\n'.join(out).strip() + '\n'


def download_subtitle(raw_url, lang_code='en', fmt='srt', custom_name=''):
    """Download subtitle for `lang_code` in `srt`, `vtt`, or `txt` into the output folder."""
    url = normalize_url(raw_url.strip())
    fmt = fmt.lower() if fmt.lower() in ('srt', 'vtt', 'txt') else 'srt'
    if not re.match(r'^[a-zA-Z0-9_-]+$', lang_code):
        raise ValueError('Invalid language code')

    config = load_config()
    output_folder = get_output_folder(config)
    os.makedirs(output_folder, exist_ok=True)
    cookies_from = config.get('cookies_from_browser', 'none')

    # Try getting video title from cache for a clean filename
    base_name = _safe_filename(custom_name) if custom_name.strip() else ''
    if not base_name:
        with _cache_lock:
            for (c_url, _), entry in _cache.items():
                if c_url == url:
                    base_name = _safe_filename(entry['data']['video'].get('title', ''))
                    break
    if not base_name:
        base_name = 'subtitle'

    temp_dir = tempfile.mkdtemp(prefix='udp_sub_')
    try:
        if _is_youtube(url):
            strategies = [
                {'player_client': 'web', 'use_impersonate': True, 'cookies': 'none'},
                {'player_client': 'web_embedded,android', 'use_impersonate': True, 'cookies': 'none'},
                {'player_client': 'ios', 'use_impersonate': True, 'cookies': 'none'},
                {'player_client': 'web_embedded,android', 'use_impersonate': False, 'cookies': cookies_from},
            ]
        else:
            strategies = [
                {'player_client': None, 'use_impersonate': False, 'cookies': cookies_from},
                {'player_client': None, 'use_impersonate': False, 'cookies': 'none'},
            ]

        vtt_path = None
        last_err = None
        for strat in strategies:
            out_tpl = os.path.join(temp_dir, 'sub')
            cmd = YT_CMD_BASE + [
                '--no-update',
                '--no-warnings',
                '--write-subs',
                '--write-auto-subs',
                '--sub-langs', lang_code,
                '--sub-format', 'vtt/srt/best',
                '--skip-download',
                '--no-playlist',
                '-o', out_tpl,
            ]
            if _is_youtube(url):
                if strat['use_impersonate']:
                    cmd.extend(['--impersonate', 'chrome'])
                if strat['player_client']:
                    cmd.extend(['--extractor-args', f'youtube:player_client={strat["player_client"]}&skip=hls,dash&formats=missing_pot'])
            if strat['cookies'] and strat['cookies'] != 'none':
                cmd.extend(['--cookies-from-browser', strat['cookies']])
            cmd.append(url)

            res = subprocess.run(cmd, capture_output=True, text=True, timeout=EXTRACT_TIMEOUT)
            files = [f for f in os.listdir(temp_dir) if f.startswith('sub.') and (f.endswith('.vtt') or f.endswith('.srt'))]
            if res.returncode == 0 and files:
                vtt_path = os.path.join(temp_dir, files[0])
                break
            last_err = (res.stderr or res.stdout or '').strip()
            for f in os.listdir(temp_dir):
                try:
                    os.remove(os.path.join(temp_dir, f))
                except OSError:
                    pass

        if not vtt_path:
            raise RuntimeError(last_err.splitlines()[-1] if last_err else f'No subtitles found for "{lang_code}"')

        with open(vtt_path, 'r', encoding='utf-8', errors='replace') as f:
            raw_text = f.read()

        cues = _parse_vtt_cues(raw_text)
        formatted = _format_cues(cues, fmt) if cues else raw_text

        out_filename = f'{base_name} [{lang_code}].{fmt}'
        out_path = os.path.join(output_folder, out_filename)
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(formatted)

        return {'filename': out_filename, 'filepath': out_path}
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
