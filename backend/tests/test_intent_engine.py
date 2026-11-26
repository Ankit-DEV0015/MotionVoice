"""Unit tests for the IntentEngine state machine."""
from app.recognition.intent_engine import IntentConfig, IntentEngine, RecognitionState


def _pred(gesture: str, confidence: float, margin: float = 0.4, valid_ratio: float = 1.0):
    return {
        "predicted_class": gesture,
        "confidence": confidence,
        "probability_margin": margin,
        "valid_frame_ratio": valid_ratio,
        "inference_ms": 12,
    }


def test_intent_confirmation_and_repeat_suppression():
    cfg = IntentConfig(
        confidence_threshold=0.85,
        probability_margin=0.15,
        stability_duration_ms=500,
        cooldown_ms=2000,
        repeat_suppression=True,
    )
    engine = IntentEngine(cfg, {"wave": "Hello!"})

    # Hand detected -> TRACKING -> CANDIDATE
    r1 = engine.update("tracking", _pred("wave", 0.92), timestamp=10.0)
    assert r1["recognition_state"] == RecognitionState.CANDIDATE.value
    assert r1["confirmed_phrase"] is None

    # Before stability duration -> CONFIRMING
    r2 = engine.update("tracking", _pred("wave", 0.92), timestamp=10.25)
    assert r2["recognition_state"] == RecognitionState.CONFIRMING.value
    assert r2["confirmed_phrase"] is None

    # After stability duration -> CONFIRMED -> COOLDOWN
    r3 = engine.update("tracking", _pred("wave", 0.95), timestamp=10.6)
    assert r3["confirmed_phrase"] == "Hello!"
    assert r3["event_id"] is not None
    assert r3["recognition_state"] == RecognitionState.COOLDOWN.value

    # During cooldown -> remains in COOLDOWN
    r4 = engine.update("tracking", _pred("wave", 0.95), timestamp=11.0)
    assert r4["confirmed_phrase"] is None
    assert r4["recognition_state"] == RecognitionState.COOLDOWN.value

    # After cooldown expires -> IDLE
    r5 = engine.update("tracking", _pred("wave", 0.95), timestamp=13.0)
    assert r5["recognition_state"] == RecognitionState.IDLE.value


def test_low_confidence_and_neutral_rejection():
    cfg = IntentConfig(confidence_threshold=0.85, probability_margin=0.15)
    engine = IntentEngine(cfg, {"wave": "Hello!"})

    r_low = engine.update("tracking", _pred("wave", 0.60), timestamp=1.0)
    assert r_low["confirmed_phrase"] is None
    assert "low_confidence" in (r_low["rejection_reason"] or "")

    r_margin = engine.update("tracking", _pred("wave", 0.90, margin=0.05), timestamp=1.2)
    assert "low_margin" in (r_margin["rejection_reason"] or "")

    r_neutral = engine.update("tracking", _pred("neutral", 0.95, margin=0.8), timestamp=1.4)
    assert r_neutral["rejection_reason"] == "neutral_gesture"


def test_hand_lost_resets_to_idle():
    cfg = IntentConfig()
    engine = IntentEngine(cfg, {"wave": "Hello!"})
    engine.update("tracking", _pred("wave", 0.95), timestamp=1.0)
    r_lost = engine.update("no_hand", None, timestamp=1.2)
    assert r_lost["recognition_state"] == RecognitionState.IDLE.value
    assert r_lost["rejection_reason"] == "hand_lost"
