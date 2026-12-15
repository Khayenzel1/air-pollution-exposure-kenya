"""Offline tests for the exposure maths. Run: python -m unittest -v"""

import unittest

import numpy as np

from exposure import metrics


class PopulationWeightedMean(unittest.TestCase):
    def test_weights_by_people(self):
        pm = np.array([[10.0, 30.0]])
        pop = np.array([[300.0, 100.0]])
        # (10*300 + 30*100) / 400 = 15
        self.assertAlmostEqual(metrics.population_weighted_mean(pm, pop), 15.0)

    def test_ignores_nan_and_empty_cells(self):
        pm = np.array([[10.0, np.nan, 50.0]])
        pop = np.array([[100.0, 100.0, 0.0]])
        self.assertAlmostEqual(metrics.population_weighted_mean(pm, pop), 10.0)

    def test_no_people_gives_nan(self):
        self.assertTrue(np.isnan(metrics.population_weighted_mean(np.ones((2, 2)), np.zeros((2, 2)))))


class BandBreakdown(unittest.TestCase):
    def test_band_edges_and_shares(self):
        pm = np.array([4.0, 5.0, 5.1, 12.0, 20.0, 30.0, 40.0])
        pop = np.full(7, 10.0)
        rows = metrics.band_breakdown(pm, pop)
        people = [n for _, n, _ in rows]
        # <=5 holds 4.0 and 5.0 (upper edge inclusive); every other band one value.
        self.assertEqual(people, [20, 10, 10, 10, 10, 10])
        self.assertAlmostEqual(sum(s for _, _, s in rows), 1.0)


class Summarise(unittest.TestCase):
    def test_row(self):
        bands = {
            'pm25': np.array([[10.0, 20.0]]),
            'pm25_cams': np.array([[12.0, 12.0]]),
            'population': np.array([[100.0, 100.0]]),
            'maiac_cover': np.array([[1.0, 0.5]]),
        }
        row = metrics.summarise('Test', bands)
        self.assertEqual(row['population'], 200)
        self.assertEqual(row['pm25_pop_weighted'], 15.0)
        self.assertEqual(row['times_who_guideline'], 3.0)
        self.assertEqual(row['share_above_who_guideline'], 1.0)
        self.assertEqual(row['people_above_15'], 100)
        self.assertEqual(row['maiac_month_coverage'], 0.75)


if __name__ == '__main__':
    unittest.main()
