"""Shared, visual-only bracket geometry in the J5 cover frame, in millimetres."""
from pathlib import Path

import numpy as np

GEOMETRY = Path(__file__).resolve().parents[1] / "腕部支架/源文件/装配网格.npz"


def bracket():
    with np.load(GEOMETRY) as data:
        for key in data.files:
            if key.endswith("_v"):
                name = key[:-2]
                yield name, data[name+"_c"], data[key], data[name+"_f"]
