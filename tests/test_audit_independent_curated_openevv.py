#!/usr/bin/env python3
"""Keep segmental comparisons distinct from accent annotations and F0."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_independent_curated_openevv import paired_metrics


class PairedMetricsTest(unittest.TestCase):
    def test_accent_only_change_is_not_a_segmental_improvement(self):
        reference = ['`[.1he.0lo]']
        previous = ['`[.0he.1lo]']
        result = paired_metrics(reference, previous, reference)
        self.assertEqual(result['gained_exact'], 1)
        self.assertEqual(result['gained_without_accent'], 0)
        self.assertEqual(result['lost_without_accent'], 0)

    def test_segment_change_is_counted_even_if_accents_differ(self):
        reference = ['`[.1he.0lo]']
        previous = ['`[.0ha.1lo]']
        candidate = ['`[.0he.1lo]']
        result = paired_metrics(reference, previous, candidate)
        self.assertEqual(result['gained_exact'], 0)
        self.assertEqual(result['gained_without_accent'], 1)

    def test_unequal_lengths_are_rejected(self):
        with self.assertRaises(ValueError):
            paired_metrics(['x'], [], ['x'])


if __name__ == '__main__':
    unittest.main()
