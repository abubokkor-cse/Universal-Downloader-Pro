"""Merge a video file and an audio file with FFmpeg (video stream copied, no re-encode)."""
import os
import subprocess

from config import get_output_folder

FFMPEG_TIMEOUT = 120  # seconds


class MediaError(Exception):
    def __init__(self, message, status=500):
        super().__init__(message)
        self.status = status


def combine(video_path, audio_path, output_folder='', output_name=''):
    """Returns the output file path, or raises MediaError."""
    if not video_path or not os.path.exists(video_path):
        raise MediaError('Valid video file is required', 400)
    if not audio_path or not os.path.exists(audio_path):
        raise MediaError('Valid audio file is required', 400)

    output_folder = output_folder or get_output_folder()
    os.makedirs(output_folder, exist_ok=True)

    if not output_name:
        base = os.path.splitext(os.path.basename(video_path))[0]
        output_name = f"{base}_combined.mp4"
    elif not output_name.lower().endswith('.mp4'):
        output_name += '.mp4'

    output_path = os.path.join(output_folder, output_name)
    if os.path.abspath(output_path) == os.path.abspath(video_path):
        base, ext = os.path.splitext(output_path)
        output_path = f"{base}_combined{ext}"

    # Explicitly map video from input 0 and replace audio with input 1
    cmd = [
        'ffmpeg', '-y',
        '-i', video_path,
        '-i', audio_path,
        '-map', '0:v:0',
        '-map', '1:a:0',
        '-c:v', 'copy',
        '-c:a', 'aac',
        '-b:a', '192k',
        '-movflags', '+faststart',
        '-shortest',
        output_path,
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=FFMPEG_TIMEOUT)
    except Exception as e:
        raise MediaError(str(e))
    if res.returncode != 0:
        raise MediaError(f"FFmpeg error: {res.stderr.strip()[-300:]}")
    return output_path
