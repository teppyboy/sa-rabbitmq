import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dangky import common


class ValidateTest(unittest.TestCase):
    def test_ok(self):
        e = common.make_event("22020001", "INT3105", 3)
        self.assertEqual(common.validate(e), e)

    def test_bad_input(self):
        good = {"event_id": "x", "student_id": "sv", "course_id": "mon", "credits": 3}
        for bad in ([1], {**good, "credits": 0}, {**good, "credits": "3"}, {**good, "credits": True},
                    {**good, "course_id": ""}, {"event_id": "x"}):
            with self.assertRaises(ValueError):
                common.validate(bad)


class StateTest(unittest.TestCase):
    def test_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(common, "DATA_DIR", Path(tmp)):
            a = common.State("demo")
            a.data["sv"] = 1_500_000
            a.save("abc")
            b = common.State("demo")
            self.assertIn("abc", b.done)
            self.assertEqual(b.data, {"sv": 1_500_000})


if __name__ == "__main__":
    unittest.main()
