import json
import unittest

from distributor.connections import ConnectionMonitor, connected_users, tcp_peers, user_connection

SETTINGS = {'bind': '192.168.10.8', 'mqtt_port': 1883}


def journal(*messages):
    return '\n'.join(json.dumps({'MESSAGE': message}) for message in messages)


def connect(user, client='zigbee-garage', port=50000):
    return f"New client connected from 192.168.10.20:{port} as {client} (p5, c1, k60, u'{user}')."


class ConnectionTests(unittest.TestCase):
    def test_raw_mosquitto_timestamped_journal_messages_are_recognized(self):
        for prefix in ('1798372800: ', '1798372800:', '1798372800.125: ', ''):
            with self.subTest(prefix=prefix):
                users, unmatched = connected_users(journal(prefix + connect('mqtt-test')),
                                                   {('192.168.10.20', 50000)})
                self.assertEqual(unmatched, 0)
                self.assertEqual(users['mqtt-test'][0]['client_id'], 'zigbee-garage')

    def test_timestamped_new_socket_does_not_inherit_previous_login(self):
        users, unmatched = connected_users(journal('1798372800: ' + connect('old'),
            '1798372801: New connection from 192.168.10.20:50000 on port 1883.'),
            {('192.168.10.20', 50000)})
        self.assertEqual(users, {})
        self.assertEqual(unmatched, 1)

    def test_multiple_connections_per_user_and_no_password_data(self):
        data, unknown = connected_users(journal(connect('garage'), connect('garage', 'tablet', 50001)),
                                        {('192.168.10.20', 50000), ('192.168.10.20', 50001)})
        self.assertEqual(unknown, 0)
        self.assertEqual(len(data['garage']), 2)
        result = user_connection('garage', {'users': data, 'available': True, 'complete': True})
        self.assertEqual(result['connection_count'], 2)
        self.assertEqual(result['connection_status'], 'connected')

    def test_disconnected_tcp_is_removed_despite_old_connect_message(self):
        data, unknown = connected_users(journal(connect('garage')), set())
        self.assertEqual(data, {})
        self.assertEqual(unknown, 0)
        self.assertEqual(user_connection('garage', {'users': data, 'available': True, 'complete': True})['connection_status'], 'disconnected')

    def test_reused_peer_port_waiting_for_auth_does_not_inherit_old_user(self):
        data, unknown = connected_users(journal(connect('garage'), 'New connection from 192.168.10.20:50000 on port 1883.'),
                                        {('192.168.10.20', 50000)})
        self.assertEqual(data, {})
        self.assertEqual(unknown, 1)

    def test_reused_peer_port_new_authenticated_user_replaces_old(self):
        data, _ = connected_users(journal(connect('old'), connect('new')), {('192.168.10.20', 50000)})
        self.assertNotIn('old', data)
        self.assertIn('new', data)

    def test_missing_logs_mean_unknown_and_known_connections_are_minimum(self):
        data, unknown = connected_users(journal(connect('garage')), {('192.168.10.20', 50000), ('192.168.10.21', 40000)})
        snapshot = {'users': data, 'available': True, 'complete': unknown == 0}
        self.assertEqual(user_connection('absent', snapshot)['connection_status'], 'unknown')
        self.assertFalse(user_connection('garage', snapshot)['connection_count_complete'])
        self.assertEqual(user_connection('garage', snapshot)['connection_status'], 'connected')

    def test_invalid_or_unrelated_log_messages_are_not_connections(self):
        data, unknown = connected_users(journal('Client garage disconnected.', 'Unrelated message') + '\ninvalid JSON\n[]',
                                        {('192.168.10.20', 50000)})
        self.assertEqual(data, {})
        self.assertEqual(unknown, 1)

    def test_tcp_parser_only_matches_selected_listener(self):
        output = '0 0 192.168.10.8:1883 192.168.10.20:50000\n0 0 192.168.10.9:1883 192.168.10.21:50001\n'
        self.assertEqual(tcp_peers(output, SETTINGS['bind'], 1883), {('192.168.10.20', 50000)})
        with self.assertRaises(ValueError):
            tcp_peers('unexpected format', SETTINGS['bind'], 1883)

    def test_snapshot_uses_only_current_invocation_and_cached_reads(self):
        commands = []
        now = [0]

        def command(args):
            commands.append(args)
            if args[0].endswith('systemctl'):
                return 'a' * 32 + '\n'
            if args[0].endswith('journalctl'):
                self.assertIn('_SYSTEMD_INVOCATION_ID=' + 'a' * 32, args)
                return journal(connect('garage'))
            return '0 0 192.168.10.8:1883 192.168.10.20:50000\n'

        monitor = ConnectionMonitor(command=command, clock=lambda: now[0])
        snapshot = monitor.snapshot(SETTINGS)
        self.assertTrue(snapshot['available'])
        self.assertTrue(snapshot['complete'])
        monitor.snapshot(SETTINGS)
        self.assertEqual(len(commands), 3)
        now[0] = 5
        monitor.snapshot(SETTINGS)
        self.assertEqual(len(commands), 6)
        monitor.invalidate()
        monitor.snapshot(SETTINGS)
        self.assertEqual(len(commands), 9)

    def test_failed_or_unavailable_monitor_never_reports_not_connected(self):
        def unavailable(args):
            raise OSError()

        snapshot = ConnectionMonitor(command=unavailable).snapshot(SETTINGS)
        self.assertFalse(snapshot['available'])
        self.assertEqual(user_connection('garage', snapshot)['connection_status'], 'unknown')

    def test_inactive_broker_has_no_connections_without_system_commands(self):
        def unexpected(args):
            self.fail('Inactive broker should not require journal commands')

        snapshot = ConnectionMonitor(command=unexpected).snapshot(SETTINGS, False)
        self.assertTrue(snapshot['complete'])
        self.assertEqual(user_connection('garage', snapshot)['connection_status'], 'disconnected')

    def test_client_list_is_bounded_but_count_remains_correct(self):
        clients = [{'client_id': str(index), 'address': '192.168.10.20'} for index in range(10)]
        snapshot = {'available': True, 'complete': True, 'users': {'garage': clients}}
        result = user_connection('garage', snapshot)
        self.assertEqual(result['connection_count'], 10)
        self.assertEqual(len(result['clients']), 5)
        self.assertTrue(result['clients_truncated'])


if __name__ == '__main__':
    unittest.main()
