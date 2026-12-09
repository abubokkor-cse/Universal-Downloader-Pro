"""Flask entry point for Universal Downloader Pro: mounts the /api blueprint and serves frontend/."""
import os
import sys

# Configure Homebrew expat library if running on macOS
if sys.platform == 'darwin' and os.path.exists('/opt/homebrew/opt/expat/lib'):
    os.environ['DYLD_LIBRARY_PATH'] = '/opt/homebrew/opt/expat/lib'

# Ignore ephemeral IDE/sandbox proxy variables that expire after shell exit
if 'proxy_cert_' in os.environ.get('SSL_CERT_FILE', ''):
    for _var in (
        'HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy', 'ALL_PROXY', 'all_proxy',
        'SSL_CERT_FILE', 'REQUESTS_CA_BUNDLE', 'CURL_CA_BUNDLE', 'AWS_CA_BUNDLE', 'GIT_SSL_CAINFO',
    ):
        os.environ.pop(_var, None)

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from flask import Flask, send_from_directory  # noqa: E402

from config import FRONTEND_DIR  # noqa: E402
from routes import api  # noqa: E402

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path='')
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

app.register_blueprint(api, url_prefix='/api')


@app.route('/')
def index():
    return send_from_directory(FRONTEND_DIR, 'index.html')


if __name__ == '__main__':
    print("\n🎬  Universal Downloader Pro  →  http://localhost:5000\n")
    app.run(debug=False, host='0.0.0.0', port=5000, threaded=True)
