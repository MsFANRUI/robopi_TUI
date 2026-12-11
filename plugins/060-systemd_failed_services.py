#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Check systemd for failed services."""

import json
import subprocess

from loader.plugin_helpers import result


PLUGIN = {
    'id': 'RP060',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'Systemd failed services',
    'version': '1.0',
    'lifecycle': 'testing',
    'generic': True,
    'safety': 'passive',
    'category': 'System',
    'requires': ['systemd'],
    'timeout_s': 10,
    'documentation': {
        'title': 'Systemd 失败服务检查',
        'criterion': '执行 `systemctl --failed` 无失败服务则通过，存在失败服务则不通过并列出详情。',
    },
}


def parse_failed(stdout):
    units = []
    for line in (stdout or '').splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 4)
        if len(parts) < 4:
            continue
        units.append({
            'unit': parts[0],
            'load': parts[1],
            'active': parts[2],
            'sub': parts[3],
            'description': parts[4] if len(parts) > 4 else '',
        })
    return units


def probe(runner=subprocess.run):
    try:
        completed = runner(
            ['systemctl', '--failed', '--no-legend', '--plain', '--no-pager'],
            capture_output=True, text=True, timeout=8, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return result('error', f'Failed to query systemd: {exc}')
    if completed.returncode != 0:
        err = (completed.stderr or completed.stdout or '').strip()[:200]
        return result('error', f'systemctl --failed exited {completed.returncode}: {err}')
    units = parse_failed(completed.stdout)
    if not units:
        return result('pass', 'No failed systemd units', value=0, unit='units')
    names = ', '.join(u['unit'] for u in units[:5])
    if len(units) > 5:
        names += f' (+{len(units) - 5} more)'
    return result('fail', f'{len(units)} failed systemd unit(s): {names}',
                  value=len(units), unit='units', details={'failed_units': units})


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
