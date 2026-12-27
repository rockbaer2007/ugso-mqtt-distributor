"""Real Mosquitto test, isolated on loopback; never touches installed services."""
import os
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

AVAILABLE = os.name == 'posix' and all(shutil.which(x) for x in ('mosquitto', 'mosquitto_passwd', 'mosquitto_pub', 'mosquitto_sub'))


@unittest.skipUnless(AVAILABLE, 'Linux with Mosquitto tools required')
class BrokerIntegrationTests(unittest.TestCase):
    def test_two_accounts_bidirectional_denied_anonymous_and_retained_restart(self):
        # All credentials are disposable test data, never real account secrets.
        import pwd
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            passwd = root / 'passwords'
            passwd.write_text('client_a:dummy-test-a\nclient_b:dummy-test-b\n')
            passwd.chmod(0o600)
            subprocess.run(['mosquitto_passwd', '-U', str(passwd)], check=True, capture_output=True)
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', 0))
                port = probe.getsockname()[1]
            config = root / 'mosquitto.conf'
            config.write_text(f'listener {port} 127.0.0.1\nallow_anonymous false\npassword_file {passwd}\n'
                              f'user {pwd.getpwuid(os.geteuid()).pw_name}\npersistence true\npersistence_location {root}/\n')
            broker = None

            def start():
                process = subprocess.Popen(['mosquitto', '-c', str(config)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                for _ in range(50):
                    if process.poll() is not None:
                        raise AssertionError('Isolated broker failed to start')
                    try:
                        with socket.create_connection(('127.0.0.1', port), 0.1):
                            return process
                    except OSError:
                        time.sleep(0.1)
                process.terminate()
                process.wait(timeout=5)
                raise AssertionError('Isolated broker did not become ready')

            def command(tool, user=None, secret=None, *extra):
                args = [tool, '-h', '127.0.0.1', '-p', str(port)]
                if user:
                    args += ['-u', user, '-P', secret]
                return args + list(extra)

            def exchange(writer, reader, sequence):
                topic = f'ugso-test/{sequence}'
                sub = subprocess.Popen(command('mosquitto_sub', reader, 'dummy-test-' + reader[-1],
                                               '-t', topic, '-C', '1', '-W', '5'), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                try:
                    time.sleep(0.3)
                    subprocess.run(command('mosquitto_pub', writer, 'dummy-test-' + writer[-1], '-t', topic, '-m', 'test-data', '-q', '1'),
                                   check=True, capture_output=True, timeout=8)
                    out, _ = sub.communicate(timeout=8)
                    self.assertEqual(sub.returncode, 0)
                    self.assertEqual(out.strip(), b'test-data')
                finally:
                    if sub.poll() is None:
                        sub.terminate()
                    sub.communicate(timeout=5)

            try:
                broker = start()
                exchange('client_a', 'client_b', 1)
                exchange('client_b', 'client_a', 2)
                for user, secret in [(None, None), ('client_a', 'wrong-test-password')]:
                    result = subprocess.run(command('mosquitto_pub', user, secret, '-t', 'ugso-test/denied', '-m', 'denied'),
                                            capture_output=True, timeout=8)
                    self.assertNotEqual(result.returncode, 0)
                subprocess.run(command('mosquitto_pub', 'client_a', 'dummy-test-a', '-t', 'ugso-test/retained', '-m', 'persisted', '-r', '-q', '1'),
                               check=True, capture_output=True, timeout=8)
                broker.terminate()
                broker.wait(timeout=8)
                broker = start()
                result = subprocess.run(command('mosquitto_sub', 'client_b', 'dummy-test-b', '-t', 'ugso-test/retained', '-C', '1', '-W', '5'),
                                        check=True, capture_output=True, timeout=8)
                self.assertEqual(result.stdout.strip(), b'persisted')
            finally:
                if broker and broker.poll() is None:
                    broker.terminate()
                    broker.wait(timeout=8)
