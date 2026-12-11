# SPDX-License-Identifier: GPL-3.0
"""Product capability profile used to filter board-specific plugins."""

import json
import os
from pathlib import Path

from loader.board_context import board_id

PRODUCT_FILE = Path(os.environ.get('ROBOPARTY_PRODUCT_FILE', '/etc/roboparty/product.json'))
CAPABILITIES = ('bms', 'camera', 'addon', 'hipnuc', 'hpm', 'lro', 'adb',
                'head', 'hand', 'lidar')
_EMPTY = {name: False for name in CAPABILITIES}
PRODUCT_CAPABILITIES = {
    'rpo': dict(_EMPTY),
    'rp1': {**_EMPTY, 'bms': True, 'camera': True, 'addon': True,
            'hipnuc': True, 'hpm': True, 'lro': True, 'adb': True},
    'rp1_24dof': {**_EMPTY, 'bms': True, 'camera': True, 'addon': True,
                  'hipnuc': True, 'hpm': True, 'lro': True, 'adb': True},
    'rpo-sim': dict(_EMPTY),
    'rp1-sim': dict(_EMPTY),
    'jetson': {**_EMPTY, 'adb': True},
}
AUTO_BOARD_PRODUCT = {'rdkx5': 'rpo', 'robopi2': 'rp1', 'opi5pro': 'rp1',
                      'jetson': 'jetson', 'x86_64': 'rpo-sim'}


def _read(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def current(path=PRODUCT_FILE, board=None):
    board = board or board_id()[0]
    data = _read(path)
    product = str(data.get('product') or '').strip()
    if product in ('', 'auto'):
        product = AUTO_BOARD_PRODUCT.get(board, '')
    capabilities = dict(PRODUCT_CAPABILITIES.get(product, {}))
    explicit = data.get('capabilities')
    if isinstance(explicit, dict):
        capabilities.update({name: value for name, value in explicit.items()
                             if name in CAPABILITIES and type(value) is bool})
    return {'board': board, 'product': product, 'capabilities': capabilities}


def disabled(plugin, profile=None):
    capabilities = (profile or current())['capabilities']
    return [name for name in plugin.get('capabilities', [])
            if capabilities.get(name) is False]
