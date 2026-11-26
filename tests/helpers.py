import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.dirname(__file__))
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

_MD = None


def master():
    """Shared MasterData, or skip the test when the dataset is not present."""
    global _MD
    if _MD is None:
        from lifeline.loader import MasterData, DataError
        try:
            _MD = MasterData()
        except DataError as e:
            raise unittest.SkipTest(f"master dataset not available: {e}")
    return _MD
