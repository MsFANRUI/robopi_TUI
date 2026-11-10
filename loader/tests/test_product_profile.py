# SPDX-License-Identifier: GPL-3.0
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from loader import plugin_catalog, product_profile


class ProductProfileTests(unittest.TestCase):
    def test_board_defaults_are_capability_driven(self):
        rd = product_profile.current(Path('/missing'), board='rdkx5')
        self.assertFalse(rd['capabilities']['bms'])
        self.assertFalse(rd['capabilities']['camera'])
        pi = product_profile.current(Path('/missing'), board='robopi2')
        self.assertTrue(pi['capabilities']['bms'])
        self.assertTrue(pi['capabilities']['addon'])

    def test_explicit_capabilities_override_board_defaults(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'product.json'
            path.write_text(json.dumps({
                'schema': 1, 'product': 'rpo', 'profile': 'rpo',
                'capabilities': {'bms': True, 'camera': False},
            }))
            current = product_profile.current(path, board='rdkx5')
            self.assertTrue(current['capabilities']['bms'])
            self.assertFalse(current['capabilities']['camera'])
            plugin = {'capabilities': ['bms', 'camera']}
            self.assertEqual(product_profile.disabled(plugin, current), ['camera'])

    def test_unknown_or_non_boolean_fields_do_not_enable_capabilities(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'product.json'
            path.write_text(json.dumps({
                'schema': 1, 'product': 'rpo',
                'capabilities': {'unknown': True, 'bms': 'yes'},
            }))
            current = product_profile.current(path, board='rdkx5')
            self.assertNotIn('unknown', current['capabilities'])
            self.assertFalse(current['capabilities']['bms'])

    def test_catalog_marks_product_disabled_plugins_unavailable(self):
        plugin = {
            'id': 'RP020', 'name': 'BMS', 'documentation': {'title': '', 'criterion': ''},
            'station': ['rdkx5'], 'clients': ['tui'], 'author': 'x', 'version': '1.0',
            'safety': 'passive', 'lifecycle': 'testing', 'kind': 'test',
            'generic': False, 'category': 'BMS', 'batch': True, 'confirm': '',
            'inputs': [], 'depends_on': [], 'requires': [], 'capabilities': ['bms'],
            'timeout_s': 5,
        }
        with patch.object(plugin_catalog.product_profile, 'disabled',
                          return_value=['bms']):
            runnable, missing = plugin_catalog.available(plugin, lambda name: True)
        self.assertFalse(runnable)
        self.assertIn('product:bms', missing)


if __name__ == '__main__':
    unittest.main()
