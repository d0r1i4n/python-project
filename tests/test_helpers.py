import unittest

from neon_caverns_simplified import (
    clamp,
    circle_hits_rectangle,
    distance,
    format_time,
    normalize,
    world_to_screen,
)


class HelperFunctionTests(unittest.TestCase):
    def test_clamp(self):
        self.assertEqual(clamp(5, 0, 10), 5)
        self.assertEqual(clamp(-2, 0, 10), 0)
        self.assertEqual(clamp(12, 0, 10), 10)

    def test_distance(self):
        self.assertAlmostEqual(distance(0, 0, 3, 4), 5)

    def test_normalize(self):
        x, y = normalize(3, 4)
        self.assertAlmostEqual(x, 0.6)
        self.assertAlmostEqual(y, 0.8)
        self.assertEqual(normalize(0, 0), (0, 0))

    def test_world_to_screen(self):
        self.assertEqual(world_to_screen(500, 400, 480, 320), (500, 400))

    def test_circle_hits_rectangle(self):
        rectangle = (10, 10, 30, 30)
        self.assertTrue(circle_hits_rectangle(8, 20, 3, rectangle))
        self.assertFalse(circle_hits_rectangle(0, 0, 2, rectangle))

    def test_format_time(self):
        self.assertEqual(format_time(0), "00:00")
        self.assertEqual(format_time(65), "01:05")
        self.assertEqual(format_time(-5), "00:00")


if __name__ == "__main__":
    unittest.main()
