"""
test_seed_data.py
The sample data must stay reproducible: the README, the Azure SQL copy and the
Power BI report all quote numbers from it.

Run with: python3 -m unittest test_seed_data.py -v
"""

import random
import unittest

import seed_data


class SampleDataTestCase(unittest.TestCase):
    def test_same_seed_gives_the_published_sample_data(self):
        sets = list(seed_data.generate_sets(random.Random(seed_data.SAMPLE_DATA_SEED)))
        self.assertEqual(len(sets), 729)
        self.assertEqual(len({day for day, *_ in sets}), 52)
        volume = sum(weight * reps for *_, weight, reps in sets)
        self.assertAlmostEqual(volume, 286740.5, places=4)


if __name__ == "__main__":
    unittest.main()
