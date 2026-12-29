"""LAN boundary and local-account handoff for the separately installed MQTTUI.

Upstream MQTTUI stays unmodified. Its service never manages our broker or targets.
"""
import ipaddress
import json
import os
import sys
from pathlib import Path


class LanBoundary:
    def __init__(self, app, address, network, port):
        self.app = app
        self.network = ipaddress.ip_network(network)
        self.host = f'{address}:{port}'
        self.origin = f'http://{self.host}'

    def __call__(self, environ, start_response):
        try:
            peer = ipaddress.ip_address(environ.get('REMOTE_ADDR', ''))
        except ValueError:
            peer = None
        origin = environ.get('HTTP_ORIGIN')
        unsafe = environ.get('REQUEST_METHOD', 'GET') not in ('GET', 'HEAD', 'OPTIONS')
        if (peer not in self.network if peer is not None else True) or \
                environ.get('HTTP_HOST') != self.host or \
                (origin is not None and origin != self.origin) or \
                (unsafe and origin != self.origin):
            start_response('403 Forbidden', [('Content-Type', 'text/plain'), ('Cache-Control', 'no-store')])
            return [b'Access restricted to the configured internal network and origin.']

        def headers(status, response_headers, exc_info=None):
            response_headers = [(key, value) for key, value in response_headers
                                if key.lower() not in ('cache-control', 'access-control-allow-origin',
                                                       'access-control-allow-credentials')]
            response_headers += [('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
                                 ('X-Frame-Options', 'DENY'), ('Referrer-Policy', 'no-referrer')]
            return start_response(status, response_headers, exc_info)

        return self.app(environ, headers)


def build_app(config_path='/etc/ugso-mqttui/config.json', vendor='/opt/ugso-mqttui/current/vendor',
              data_dir='/var/lib/ugso-mqttui'):
    config = json.loads(Path(config_path).read_text(encoding='utf-8'))
    # Only the dedicated account's credentials enter this process, never target passwords.
    env = {
        'SECRET_KEY': config['secret_key'], 'FLASK_ENV': 'production', 'DEBUG': 'false',
        'HOST': config['bind'], 'PORT': str(config['port']),
        'MQTTUI_ADMIN_USER': 'ugso-lan', 'MQTTUI_ADMIN_PASSWORD': config['local_password'],
        'MQTT_BROKER': config['bind'], 'MQTT_PORT': str(config['mqtt_port']),
        'MQTT_USERNAME': config['mqtt_user'], 'MQTT_PASSWORD': config['mqtt_password'],
        'MQTT_VERSION': '5', 'MQTT_TOPICS': '#,$SYS/#',
        'DB_ENABLED': 'false', 'DB_PATH': str(Path(data_dir) / 'messages.db'),
        'LOG_LEVEL': 'WARNING',
    }
    os.environ.update(env)
    sys.path.insert(0, vendor)
    sys.path.insert(0, str(Path(__file__).parent))
    from mqttui_formatter import prepare_runner, install_formatter
    prepare_runner()
    from mqttui.app import create_app
    from mqttui.models import User
    from flask_login import login_user, current_user

    app = create_app()
    install_formatter(app)
    from flask import send_from_directory
    from jinja2 import ChoiceLoader, DictLoader

    # Keep upstream files untouched; add a small, versioned presentation overlay.
    template = app.jinja_env.loader.get_source(app.jinja_env, 'base.html')[0]
    template = template.replace(' x-init="init()"', '')
    template = template.replace('</head>',
        '<link rel="stylesheet" href="/ugso-static/mqttui-graph.css"></head>')
    template = template.replace('{% block scripts %}{% endblock %}',
        '{% block scripts %}{% endblock %}<script src="/ugso-static/mqttui-graph.js"></script>'
        '<script src="/ugso-static/mqttui-formatter.js"></script>')
    index = app.jinja_env.loader.get_source(app.jinja_env, 'index.html')[0]
    index = index.replace('x-text="formatPayload(msg.payload)"',
        'x-text="formatPayload(msg.display_payload ?? msg.payload)"')
    index = index.replace('<span x-show="msg.retain"',
        '<span class="text-xs text-emerald-300" x-show="msg.formatted_by" x-text="msg.formatted_by"></span>'
        '<span x-show="msg.retain"')
    app.jinja_env.loader = ChoiceLoader([DictLoader({'base.html': template, 'index.html': index}), app.jinja_env.loader])
    assets = Path(__file__).parent / 'mqttui-assets'
    if not assets.is_dir():
        assets = Path(__file__).parent / 'static'

    @app.get('/ugso-static/<name>')
    def graph_asset(name):
        if name not in ('mqttui-graph.css', 'mqttui-graph.js', 'mqttui-formatter.js'):
            return '', 404
        return send_from_directory(assets, name)

    app.config.update(SESSION_COOKIE_NAME='ugso_mqttui', SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE='Strict')

    def local_login():
        # All devices inside the explicitly allowed LAN have the same management
        # access as on the existing distributor. No password is sent to browsers.
        if not current_user.is_authenticated:
            user = User.query.filter_by(username='ugso-lan').first()
            if user is None:
                raise RuntimeError('Local MQTTUI account missing')
            login_user(user)

    app.before_request_funcs.setdefault(None, []).insert(0, local_login)
    # Wrap Socket.IO as well as Flask; before_request alone misses websocket/polling.
    app.wsgi_app = LanBoundary(app.wsgi_app, config['bind'], config['network'], config['port'])
    return app


if os.environ.get('UGSO_MQTTUI_START') == '1':
    app = build_app()
