"""End-to-end tests for HandTracker, GRU training/inference, and Random Forest baseline."""
import tempfile
from pathlib import Path

import cv2
import numpy as np

from app.computer_vision.hand_tracker import HandTracker
from app.ml.inference import create_inference_engine
from app.ml.trainer import train_baseline_model, train_gru_model


def _make_synthetic_recording(path: Path, shift_x: float, shift_y: float) -> None:
    seq = []
    for t in range(15):
        lms = [
            {"x": 0.3 + shift_x + 0.01 * t + 0.005 * i, "y": 0.4 + shift_y + 0.005 * i, "z": -0.01 * i}
            for i in range(21)
        ]
        seq.append({"landmarks": lms, "timestamp": float(t) * 0.1})
    np.save(str(path), {"landmark_sequence": seq}, allow_pickle=True)


def test_hand_tracker_initializes_and_handles_blank_frame():
    tracker = HandTracker(max_num_hands=1)
    assert tracker._mode in ("tasks", "solutions")
    blank = np.zeros((240, 320, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", blank)
    assert ok
    res = tracker.process_frame_bytes(buf.tobytes())
    assert res["tracking_status"] == "no_hand"
    assert res["landmarks"] == []
    tracker.close()


def test_gru_and_baseline_training_and_inference():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        recordings = {"wave": [], "fist": []}
        for i in range(6):
            p1 = tmp / f"wave_{i}.npy"
            _make_synthetic_recording(p1, shift_x=0.1, shift_y=0.0)
            recordings["wave"].append(str(p1))

            p2 = tmp / f"fist_{i}.npy"
            _make_synthetic_recording(p2, shift_x=-0.1, shift_y=0.2)
            recordings["fist"].append(str(p2))

        gru_ckpt = tmp / "gru.pt"
        gru_metrics = train_gru_model(
            recordings_by_gesture=recordings,
            output_path=gru_ckpt,
            num_epochs=6,
            batch_size=4,
            patience=5,
        )
        assert gru_ckpt.exists()
        assert "val_accuracy" in gru_metrics

        engine = create_inference_engine("gru", str(gru_ckpt), {"target_frames": 30})
        sample = np.load(recordings["wave"][0], allow_pickle=True).item()["landmark_sequence"]
        pred = engine.predict(sample)
        assert pred["predicted_class"] in ("wave", "fist")
        assert 0.0 <= pred["confidence"] <= 1.0

        rf_ckpt = tmp / "rf.pkl"
        rf_metrics = train_baseline_model(recordings_by_gesture=recordings, output_path=rf_ckpt)
        assert rf_ckpt.exists()
        assert rf_metrics["n_classes"] == 2

        rf_engine = create_inference_engine("random_forest", str(rf_ckpt), {})
        rf_pred = rf_engine.predict(sample)
        assert rf_pred["predicted_class"] in ("wave", "fist")
