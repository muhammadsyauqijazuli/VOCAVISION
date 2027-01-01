import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))
from app.services.ml_service import MLService


def test_importances():
    ml = MLService()
    assert not ml.is_dummy, "Model asli gagal dimuat"
    assert ml.train_columns, "Nama fitur model tidak tersedia"
    importances = ml.classifier.feature_importances_
    assert len(importances) == len(ml.train_columns)
    assert np.isfinite(importances).all()


if __name__ == "__main__":
    test_importances()
    print("Model dan feature importance berhasil diperiksa.")
