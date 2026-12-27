import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distributor.controller import Controller
from distributor.target import Echoes, Outbox, permits_return
from types import SimpleNamespace
from test_bridges import TARGET
from test_distributor import SETTINGS


class RoutingTests(unittest.TestCase):
    def test_zigbee_status_and_discovery_cache_never_return_but_nested_commands_work(self):
        config = {**TARGET, 'topics': ['zigbee2mqtt/#', 'ioBroker/#']}
        for topic in ('zigbee2mqtt/bridge/state', 'zigbee2mqtt/Lamp', 'zigbee2mqtt/Lamp/availability',
                      'homeassistant/sensor/any/config', 'unselected/state'):
            for retained in (True, False):
                self.assertFalse(permits_return(config, topic, retained), topic)
        for topic in ('zigbee2mqtt/Lamp/set', 'zigbee2mqtt/PC/TV Wohnzimmer/set/state',
                      'zigbee2mqtt/Room/thermostat/get', 'zigbee2mqtt/bridge/request/health_check'):
            self.assertTrue(permits_return(config, topic), topic)
            self.assertFalse(permits_return(config, topic, True), topic)
        self.assertTrue(permits_return(config, 'ioBroker/test', True))
        self.assertTrue(permits_return(config, 'homeassistant/status'))
        self.assertFalse(permits_return(config, 'homeassistant/status', True))
        self.assertFalse(permits_return({**config, 'discovery': False}, 'homeassistant/status'))

    def test_optional_legacy_return_still_rejects_discovery_and_retained_commands(self):
        config = {**TARGET, 'zigbee_safe': False}
        self.assertTrue(permits_return(config, 'zigbee2mqtt/bridge/state', True))
        self.assertFalse(permits_return(config, 'zigbee2mqtt/Lamp/set', True))
        self.assertFalse(permits_return(config, 'homeassistant/sensor/any/config', True))

    def test_echoes_are_bounded_one_use_and_expire(self):
        now = [0]
        echoes = Echoes(lambda: now[0])
        echoes.mark('test', b'42')
        self.assertTrue(echoes.consume('test', b'42'))
        self.assertFalse(echoes.consume('test', b'42'))
        echoes.mark('test', b'42')
        now[0] = 16
        self.assertFalse(echoes.consume('test', b'42'))
        for i in range(3000):
            echoes.mark(str(i), b'x')
        self.assertEqual(len(echoes.items), 2048)

    def test_outbox_preserves_fifo_and_is_bounded_without_partial_enqueue(self):
        outbox = Outbox()
        for i in range(4096):
            self.assertTrue(outbox.put(SimpleNamespace(topic=f'fixture/{i}', payload=b'value', qos=1, retain=True)))
        self.assertFalse(outbox.put(SimpleNamespace(topic='extra', payload=b'no', qos=1, retain=True)))
        self.assertEqual(outbox.peek()[0][0], 'fixture/0')
        outbox.sent(outbox.peek())
        self.assertEqual(outbox.peek()[0][0], 'fixture/1')
        outbox.clear()
        self.assertIsNone(outbox.peek())
        self.assertEqual(outbox.size, 0)
        self.assertFalse(outbox.put(SimpleNamespace(topic='large', payload=b'x' * (16 * 1024 * 1024), qos=1, retain=True)))


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.manager = Controller(Path(temporary.name), Path(temporary.name) / 'backups')
        self.users = {'test': {'hash': '$7$existinghash', 'enabled': True}, 'live': {'hash': '$7$livehash', 'enabled': True}}
        self.manager.write(SETTINGS, self.users)

    def test_disabling_test_user_reloads_only_and_revokes_only_that_user(self):
        with patch.object(self.manager, 'reload_broker') as reload, patch.object(self.manager, 'restart_broker') as restart, \
             patch.object(self.manager, 'revoke_users') as revoke, patch.object(self.manager, 'restart_target') as target:
            self.manager.dispatch({'action': 'user_save', 'name': 'test', 'enabled': False})
        reload.assert_called_once()
        revoke.assert_called_once_with({'test'}, SETTINGS)
        restart.assert_not_called()
        target.assert_not_called()
        self.assertEqual(self.manager.users()['live'], self.users['live'])

    def test_unavailable_targeted_revoke_rolls_back_without_global_restart(self):
        with patch.object(self.manager, 'reload_broker') as reload, patch.object(self.manager, 'restart_broker') as restart, \
             patch.object(self.manager, 'revoke_users', side_effect=RuntimeError()):
            with self.assertRaisesRegex(RuntimeError, 'zurückgenommen'):
                self.manager.dispatch({'action': 'user_save', 'name': 'test', 'enabled': False})
        self.assertEqual(reload.call_count, 2)
        restart.assert_not_called()
        self.assertEqual(self.manager.users(), self.users)

    def test_only_changed_target_restarts_and_labels_do_not_restart(self):
        old = {'a' * 24: {**TARGET, 'password': 'secret'}, 'b' * 24: {**TARGET, 'host': '192.168.10.179', 'password': 'other'}}
        new = copy.deepcopy(old)
        new['a' * 24]['topics'] = ['zigbee2mqtt4/#']
        with patch.object(self.manager, 'restart_target') as restart, patch.object(self.manager, 'stop_target') as stop:
            self.manager.reconcile_targets(old, new)
            restart.assert_called_once_with('a' * 24)
            stop.assert_not_called()
            restart.reset_mock()
            renamed = copy.deepcopy(new)
            renamed['a' * 24]['name'] = 'New label'
            self.manager.reconcile_targets(new, renamed)
            restart.assert_not_called()

    def test_positive_socket_identity_is_required_for_targeted_kick(self):
        live = {'available': True, 'complete': True, 'users': {
            'test': [{'address': '192.168.10.20', 'port': 43210}],
            'live': [{'address': '192.168.10.21', 'port': 43211}]}}
        empty = {**live, 'users': {'live': live['users']['live']}}
        with patch.object(self.manager.monitor, 'snapshot', side_effect=[live, empty]), \
             patch('distributor.controller.run', return_value='') as run, patch('distributor.controller.time.sleep'):
            self.manager.revoke_users({'test'}, SETTINGS)
        self.assertEqual(run.call_count, 1)
        self.assertIn('dst 192.168.10.20 and dport = :43210', run.call_args.args[0][-1])
        self.assertNotIn('43211', str(run.call_args))
        with patch.object(self.manager.monitor, 'snapshot', return_value={**live, 'complete': False}), \
             patch('distributor.controller.run') as run, patch('distributor.controller.time.sleep'):
            with self.assertRaises(RuntimeError):
                self.manager.revoke_users({'test'}, SETTINGS)
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
