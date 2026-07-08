import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from utils import classify_sea_status


def test_classify_danger_conditions():
    assert classify_sea_status(40, 980, 90, 70, 3.5) == "danger"


def test_classify_caution_conditions():
    assert classify_sea_status(24, 1001, 88, 35, 1.8) == "caution"


def test_classify_safe_conditions():
    assert classify_sea_status(12, 1015, 72, 10, 1.0) == "safe"
