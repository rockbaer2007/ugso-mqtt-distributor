"""LAN-only administration with no login, served by Waitress."""
import hmac
import ipaddress
import json
import os
import secrets
from pathlib import Path
from flask import Flask, Response, abort, jsonify, redirect, request, session

from .config import DATA, read_settings
from .controller import rpc


def create_app(settings, secret_key, backend=rpc):
    root = Path(__file__).parent
    app = Flask(__name__, static_folder=str(root / 'static'), template_folder=str(root / 'templates'))
    app.config.update(SECRET_KEY=secret_key, MAX_CONTENT_LENGTH=2 * 1024 * 1024 + 65536,
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Strict',
                      SESSION_COOKIE_NAME='ugso_mqtt_session')
    allowed = ipaddress.ip_network(settings['network'])
    expected_host = f"{settings['bind']}:{settings['web_port']}"

    @app.before_request
    def boundary():
        try:
            peer = ipaddress.ip_address(request.remote_addr)
        except ValueError:
            abort(403)
        if peer not in allowed:
            abort(403)
        # Exact IP authority only: no forwarded headers, wildcard hosts or DNS rebinding.
        if request.host != expected_host:
            abort(403)
        if request.method not in ('GET', 'POST'):
            abort(405)
        if request.method == 'POST':
            if request.headers.get('Origin') != f'http://{expected_host}':
                abort(403)
            if not request.is_json:
                abort(415)
            token = request.headers.get('X-CSRF-Token', '')
            if not token or not hmac.compare_digest(token.encode('utf-8'), session.get('csrf', '').encode('utf-8')):
                abort(403)

    @app.after_request
    def headers(response):
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.route('/')
    def index():
        from flask import render_template
        return render_template('index.html')

    @app.route('/api/state')
    def state():
        if 'csrf' not in session:
            session['csrf'] = secrets.token_urlsafe(32)
        result = backend({'action': 'state'})
        result['csrf'] = session['csrf']
        return jsonify(result)

    @app.route('/mqttui')
    def mqttui():
        return redirect(f"http://{settings['bind']}:8088/", code=302)

    @app.route('/api/change', methods=['POST'])
    def change():
        message = request.get_json()
        if not isinstance(message, dict) or message.get('action') not in ('settings', 'user_save', 'user_delete', 'backup', 'bridge_save', 'bridge_delete', 'discovery_save', 'import_preview', 'config_import'):
            abort(400)
        if message['action'] not in ('import_preview', 'config_import') and request.content_length and request.content_length > 65536:
            abort(413)
        return jsonify(backend(message))

    @app.route('/api/export', methods=['POST'])
    def export():
        result = backend({'action': 'config_export'})
        return Response(json.dumps(result, ensure_ascii=False, indent=2) + '\n', content_type='application/json; charset=utf-8',
                        headers={'Content-Disposition': 'attachment; filename="ugso-mqtt-settings.json"'})

    @app.errorhandler(ValueError)
    def invalid(exc):
        return jsonify(error=str(exc)), 400

    @app.errorhandler(RuntimeError)
    @app.errorhandler(OSError)
    def unavailable(exc):
        return jsonify(error='Verwaltungsdienst nicht verfügbar. Dienststatus am Pi prüfen.'), 503

    return app


def main():
    from waitress import serve
    secret_path = DATA / 'web' / 'session.key'
    if not secret_path.exists():
        fd = os.open(secret_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'w') as stream:
            stream.write(secrets.token_hex(32))
    settings = read_settings()
    serve(create_app(settings, secret_path.read_text()), host=settings['bind'], port=settings['web_port'],
          threads=4, max_request_body_size=2 * 1024 * 1024 + 65536, clear_untrusted_proxy_headers=True,
          channel_timeout=30, connection_limit=32, ident='UGSo MQTT')


if __name__ == '__main__':
    main()
