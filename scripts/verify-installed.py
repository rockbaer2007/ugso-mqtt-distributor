"""Read-only installed-service checks; optional explicit ioBroker source assignment."""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, '/opt/ugso-mqtt-distributor/current')
from distributor.controller import rpc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--before', required=True)
    parser.add_argument('--iobroker-user')
    parser.add_argument('--prefix', default='ioBroker')
    args = parser.parse_args()
    base = Path('/etc/ugso-mqtt-distributor')
    before = json.loads(Path(args.before).read_text())
    for name in ('settings.json', 'users.json', 'bridges.json'):
        assert json.loads((base / name).read_text()) == before[name], f'{name} changed during upgrade'
    print('Settings, users/password hashes and target IDs unchanged after installation.')
    if args.iobroker_user:
        user = before['users.json'][args.iobroker_user]
        assert not any(v['settings']['enabled'] for v in rpc({'action': 'state'})['discovery']['values']), 'Review existing discovery before source activation'
        rpc(dict(action='user_save', name=args.iobroker_user, enabled=user['enabled'], password='',
                 source_type='iobroker', topic_prefix=args.prefix, discovery_enabled=True, discovery_prefix='homeassistant'))
        current = json.loads((base / 'users.json').read_text())
        assert current[args.iobroker_user]['hash'] == user['hash']
        for name, old in before['users.json'].items():
            if name != args.iobroker_user:
                assert current[name] == old
        for name in ('settings.json', 'bridges.json'):
            assert json.loads((base / name).read_text()) == before[name]
        print('Requested ioBroker source assigned; all discovered values remain unselected.')
    for _ in range(30):
        state = rpc({'action': 'state'})
        if state['active'] and state['discovery']['connected']:
            break
        time.sleep(1)
    assert state['active'] and state['discovery']['connected'], 'Broker/discovery not ready'
    assert not state['discovery']['error'], state['discovery']['error']
    print(f"Live broker/discovery ready; {len(state['users'])} users, {len(state['bridges'])} target connections.")
    print('No device commands sent; no existing topics or entity IDs changed.')


if __name__ == '__main__':
    main()
