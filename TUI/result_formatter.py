# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Human-readable TUI formatter for plugin execution reports."""

import json
import unicodedata


STATUS_LABELS = {
    'pass': '[PASS]',
    'fail': '[FAIL]',
    'needs_review': '[REVIEW]',
    'skip': '[SKIP]',
    'error': '[ERROR]',
}


def _display_width(text):
    """Terminal column width accounting for East Asian wide characters."""
    width = 0
    for ch in str(text):
        if unicodedata.combining(ch):
            continue
        width += 2 if unicodedata.east_asian_width(ch) in ('F', 'W') else 1
    return width


def _pad(text, width):
    text = str(text)
    extra = width - _display_width(text)
    return text + (' ' * extra if extra > 0 else '')


def _truncate(text, max_width):
    text = str(text).replace('\r\n', ' ').replace('\n', ' ').strip()
    if max_width <= 0 or _display_width(text) <= max_width:
        return text
    if max_width <= 3:
        return '.' * max_width
    out = []
    used = 0
    limit = max_width - 3
    for ch in text:
        w = 0 if unicodedata.combining(ch) else (
            2 if unicodedata.east_asian_width(ch) in ('F', 'W') else 1)
        if used + w > limit:
            break
        out.append(ch)
        used += w
    return ''.join(out) + '...'


def _format_scalar(value):
    if value is None:
        return '-'
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, (int, float)):
        return str(value)
    return str(value)


def _is_scalar(value):
    return value is None or isinstance(value, (bool, int, float, str))


def _is_table_candidate(items):
    if not items or not isinstance(items, list):
        return False
    if not all(isinstance(row, dict) for row in items):
        return False
    columns = []
    for row in items:
        for key in row:
            if key not in columns:
                columns.append(key)
    if not columns or len(columns) > 6:
        return False
    for row in items:
        for value in row.values():
            if not _is_scalar(value) and not (
                isinstance(value, list) and all(_is_scalar(x) for x in value) and len(value) <= 4
            ):
                return False
    return True


def _cell_text(value):
    if isinstance(value, list):
        return ', '.join(_format_scalar(x) for x in value)
    return _format_scalar(value)


def _render_table(headers, rows, max_width=82, indent='  '):
    if not headers:
        return []
    str_headers = [str(h) for h in headers]
    str_rows = [[_cell_text(cell) for cell in row] for row in rows]
    widths = [_display_width(h) for h in str_headers]
    for row in str_rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], _display_width(cell))

    sep = ' | '
    avail = max(30, max_width - len(indent) - len(sep) * (len(headers) - 1))
    total = sum(widths)
    if total > avail:
        # Shrink widest columns proportionally down to a readable floor.
        min_col = 6
        while sum(widths) > avail:
            widest = max(range(len(widths)), key=lambda i: widths[i])
            if widths[widest] <= min_col:
                break
            widths[widest] -= 1

    lines = []
    header_line = sep.join(_pad(_truncate(h, w), w) for h, w in zip(str_headers, widths))
    divider = '-+-'.join('-' * w for w in widths)
    lines.append(indent + header_line)
    lines.append(indent + divider)
    for row in str_rows:
        cells = [_pad(_truncate(c, w), w) for c, w in zip(row, widths)]
        lines.append(indent + sep.join(cells))
    return lines


def _render_value(value, max_width=82, indent='  '):
    if _is_scalar(value):
        return [indent + _format_scalar(value)]
    if isinstance(value, list):
        if not value:
            return [indent + '(empty)']
        if _is_table_candidate(value):
            columns = []
            for row in value:
                for key in row:
                    if key not in columns:
                        columns.append(key)
            rows = [[row.get(col) for col in columns] for row in value]
            return _render_table(columns, rows, max_width=max_width, indent=indent)
        if all(_is_scalar(x) for x in value):
            joined = ', '.join(_format_scalar(x) for x in value)
            if _display_width(indent + joined) <= max_width:
                return [indent + joined]
            return [f'{indent}- {_format_scalar(x)}' for x in value]
        lines = []
        for idx, elem in enumerate(value, 1):
            if isinstance(elem, dict):
                lines.append(f'{indent}[{idx}]')
                lines.extend(_render_dict(elem, max_width=max_width, indent=indent + '  '))
            else:
                lines.append(f'{indent}- {_format_scalar(elem)}')
        return lines
    if isinstance(value, dict):
        if not value:
            return [indent + '(empty)']
        return _render_dict(value, max_width=max_width, indent=indent)
    return [indent + str(value)]


def _render_dict(mapping, max_width=82, indent='  '):
    lines = []
    scalars = [(k, v) for k, v in mapping.items() if _is_scalar(v)]
    complex_items = [(k, v) for k, v in mapping.items() if not _is_scalar(v)]

    if scalars:
        key_width = min(24, max(_display_width(k) for k, _ in scalars))
        for key, val in scalars:
            lines.append(f'{indent}{_pad(key, key_width)} : {_format_scalar(val)}')

    for key, val in complex_items:
        if isinstance(val, list) and all(_is_scalar(x) for x in val):
            joined = ', '.join(_format_scalar(x) for x in val) if val else '(empty)'
            if _display_width(f'{indent}{key}: {joined}') <= max_width:
                lines.append(f'{indent}{key}: {joined}')
                continue
        lines.append(f'{indent}{key}:')
        lines.extend(_render_value(val, max_width=max_width, indent=indent + '  '))
    return lines


def _looks_like_json_object(text):
    stripped = str(text or '').strip()
    if not (stripped.startswith('{') and stripped.endswith('}')):
        return False
    try:
        return isinstance(json.loads(stripped), dict)
    except ValueError:
        return False


def _relevant_logs(item):
    status = item.get('result') or item.get('status')
    is_error = status == 'error'
    kept = []
    for log in item.get('logs') or []:
        source = log.get('source', '')
        msg = (log.get('message') or '').strip()
        if not msg:
            continue
        if source == 'stderr':
            kept.append(log)
        elif source == 'stdout':
            if is_error or not _looks_like_json_object(msg):
                kept.append(log)
        elif is_error and source == 'runner':
            kept.append(log)
    return kept


def _format_value_unit(item):
    if item.get('value') is None:
        return ''
    unit = item.get('unit') or ''
    return f"{item['value']} {unit}".strip()


def format_report(report, saved_path=None, width=82):
    """Format a plugin_executor report dict into a human-readable text view."""
    rule = '=' * min(78, max(40, width - 4))
    subrule = '-' * min(78, max(40, width - 4))
    outcome = str(report.get('outcome') or 'unknown').upper()
    summary = report.get('summary') or {}
    results = report.get('results') or []

    lines = [rule]
    if summary:
        counts = (
            f"pass:{summary.get('pass', 0)}  fail:{summary.get('fail', 0)}  "
            f"review:{summary.get('needs_review', 0)}  skip:{summary.get('skip', 0)}  "
            f"error:{summary.get('error', 0)}"
        )
        lines.append(f'Outcome : {outcome}   ({counts})')
    else:
        lines.append(f'Outcome : {outcome}')
    if report.get('run_id'):
        lines.append(f"Run ID  : {report['run_id']}")
    if saved_path:
        lines.append(f'Report  : {saved_path}')
    lines.append(rule)
    lines.append('')

    if len(results) > 1:
        lines.append('Summary:')
        overview_rows = []
        for item in results:
            status = item.get('result') or item.get('status') or ''
            overview_rows.append([
                item.get('id', ''),
                item.get('name', ''),
                STATUS_LABELS.get(status, f'[{status.upper()}]'),
                _format_value_unit(item) or '-',
                item.get('message', ''),
            ])
        lines.extend(_render_table(
            ['ID', 'Name', 'Status', 'Value', 'Message'],
            overview_rows,
            max_width=width,
            indent='',
        ))
        lines.append('')

    for item in results:
        status = item.get('result') or item.get('status') or 'unknown'
        badge = STATUS_LABELS.get(status, f'[{status.upper()}]')
        val_str = _format_value_unit(item)
        version = item.get('plugin_version') or ''
        lifecycle = item.get('lifecycle') or ''
        meta_parts = [p for p in (f'v{version}' if version else '', lifecycle) if p]
        meta_suffix = f" ({', '.join(meta_parts)})" if meta_parts else ''
        dur = item.get('duration_ms')
        dur_suffix = f' [{dur} ms]' if dur is not None else ''

        header = f"{badge} {item.get('id', '')} {item.get('name', '')}{meta_suffix}"
        if val_str:
            header += f'  =>  {val_str}'
        header += dur_suffix
        lines.append(header)
        lines.append(subrule)

        if item.get('message'):
            lines.append(f"  Message : {item['message']}")
        if item.get('parameters'):
            params = ', '.join(f'{k}={_format_scalar(v)}' for k, v in item['parameters'].items())
            lines.append(f'  Params  : {params}')
        if item.get('exit_code') not in (None, 0):
            lines.append(f"  Exit    : {item['exit_code']}")

        details = item.get('details')
        if isinstance(details, dict) and details:
            lines.append('  Details :')
            lines.extend(_render_dict(details, max_width=width, indent='    '))

        logs = _relevant_logs(item)
        if logs:
            lines.append('  Logs    :')
            for log in logs:
                source = log.get('source', 'log')
                msg = (log.get('message') or '').rstrip()
                for line in msg.splitlines():
                    lines.append(f'    [{source}] {line}')
        lines.append('')

    return '\n'.join(lines).rstrip() + '\n'


def format_raw_json(report):
    return json.dumps(report, ensure_ascii=False, indent=2) + '\n'
