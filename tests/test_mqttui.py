"""Boundary checks cover Flask and Socket.IO, including forged proxy headers."""
import unittest
from distributor.mqttui_runtime import LanBoundary


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def inner(environ, start):
            self.calls.append(environ)
            start('200 OK', [('Access-Control-Allow-Origin', '*'), ('Cache-Control', 'public')])
            return [b'ok']

        self.app = LanBoundary(inner, '192.168.10.8', '192.168.10.0/24', 8088)

    def request(self, **changes):
        env = dict(REMOTE_ADDR='192.168.10.20', HTTP_HOST='192.168.10.8:8088',
                   REQUEST_METHOD='GET', PATH_INFO='/')
        env.update(changes)
        result = {}

        def start(status, headers, exc_info=None):
            result.update(status=status, headers=dict(headers))

        result['body'] = b''.join(self.app(env, start))
        return result

    def test_allowed_lan_and_no_public_cache_or_cors(self):
        result = self.request()
        self.assertEqual(result['status'], '200 OK')
        self.assertNotIn('Access-Control-Allow-Origin', result['headers'])
        self.assertEqual(result['headers']['Cache-Control'], 'no-store')

    def test_foreign_peer_and_proxy_spoof_rejected(self):
        for peer in ('8.8.8.8', '', '::1', '192.168.11.20'):
            self.assertEqual(self.request(REMOTE_ADDR=peer, HTTP_X_FORWARDED_FOR='192.168.10.20')['status'], '403 Forbidden')
        self.assertFalse(self.calls)

    def test_dns_rebinding_rejected(self):
        self.assertEqual(self.request(HTTP_HOST='attacker.example:8088')['status'], '403 Forbidden')
        self.assertFalse(self.calls)

    def test_publish_requires_exact_origin(self):
        for origin in ('https://attacker.example', 'null', 'http://192.168.10.8:8080', None):
            env = dict(REQUEST_METHOD='POST', PATH_INFO='/api/v1/publish')
            if origin is not None:
                env['HTTP_ORIGIN'] = origin
            self.assertEqual(self.request(**env)['status'], '403 Forbidden')
        self.assertFalse(self.calls)
        self.assertEqual(self.request(REQUEST_METHOD='POST', HTTP_ORIGIN='http://192.168.10.8:8088')['status'], '200 OK')

    def test_socketio_checked_before_extension_middleware(self):
        for method in ('GET', 'POST'):
            self.assertEqual(self.request(REQUEST_METHOD=method, PATH_INFO='/socket.io/',
                             HTTP_ORIGIN='http://attacker.example')['status'], '403 Forbidden')
        self.assertFalse(self.calls)


if __name__ == '__main__':
    unittest.main()
