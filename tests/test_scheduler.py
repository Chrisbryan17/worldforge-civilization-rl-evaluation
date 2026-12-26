import unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
class TestScheduler(unittest.TestCase):
 def test_replay_and_public_feature_boundary(self):
  self.assertTrue((R/'native/scheduler_core.h').exists(),'dynamic scheduler missing')
  from scheduler_support import verify_scheduler
  verify_scheduler()
