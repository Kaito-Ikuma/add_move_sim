import unittest
from stop_propagation import two_body, theoretical

class FiniteStopTests(unittest.TestCase):
    def test_initially_adjacent_without_forced_stop(self):
        self.assertEqual(two_body(0,0)[1], (0,1,None,1))

    def test_touch_on_final_stop(self):
        self.assertEqual(two_body(2,2)[1], (2,3,3,1))

    def test_resume_still_blocks_follower(self):
        self.assertEqual(two_body(2,4)[1], (2,3,5,3))

    def test_separated_at_restart(self):
        self.assertEqual(two_body(3,2)[1], (None,None,3,0))
        self.assertEqual(theoretical(3,2), two_body(3,2)[1])

    def test_reclassification_without_exit_delay(self):
        from stop_propagation import changes, forced
        rows = changes(forced(32, (), 0), forced(32, ("P01",), 1), ("P01",), "test")
        rear = rows[0]
        self.assertEqual((rear["delta_intention"], rear["delta_exclusion"], rear["delta_exit"]),
                         (1, -1, 0))
        self.assertEqual(rear["masked_trials"], "1")
