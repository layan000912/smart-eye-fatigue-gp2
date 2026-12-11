import pytest

from analysis.ear_analyzer import BlinkCounter, EyeFatigueAnalyzer, calculate_ear
from ear_calculation import EFICalculator


def eye_points(vertical):
    return [
        (0, 10),
        (10, 10 - vertical),
        (20, 10 - vertical),
        (30, 10),
        (20, 10 + vertical),
        (10, 10 + vertical),
    ]


def test_ear_matches_expected_open_and_closed_geometry():
    assert calculate_ear(eye_points(5)) == pytest.approx(1 / 3)
    assert calculate_ear(eye_points(1)) == pytest.approx(1 / 15)


def test_ear_rejects_nan_coordinates():
    points = eye_points(5)
    points[1] = (float("nan"), 5)
    with pytest.raises(ValueError, match="finite"):
        calculate_ear(points)


def test_blink_counter_counts_once_after_eye_reopens():
    counter = BlinkCounter(ear_threshold=0.22, consecutive_frames=2)
    assert counter.update(0.30, timestamp=1.0) is False
    assert counter.update(0.10, timestamp=1.1) is False
    assert counter.update(0.10, timestamp=1.2) is False
    assert counter.update(0.08, timestamp=1.3) is False
    assert counter.total_blinks == 0
    assert counter.update(0.30, timestamp=1.4) is True
    assert counter.total_blinks == 1
    assert counter.update(0.30, timestamp=1.5) is False
    assert counter.total_blinks == 1


def test_ear_wobbling_around_the_threshold_is_one_blink_not_many():
    counter = BlinkCounter(ear_threshold=0.22, consecutive_frames=2)
    t = 1.0
    for ear in (0.20, 0.21, 0.23, 0.21, 0.23, 0.20, 0.23, 0.21):  # never clearly reopens above 0.242
        t += 0.03
        counter.update(ear, timestamp=t)
    assert counter.total_blinks == 0
    assert counter.update(0.30, timestamp=t + 0.03) is True
    assert counter.total_blinks == 1


def test_long_eye_closure_is_not_a_blink():
    counter = BlinkCounter(ear_threshold=0.22, consecutive_frames=2)
    for i in range(30):  # one second with the eyes half closed (looking at the keyboard)
        counter.update(0.15, timestamp=1.0 + i / 30)
    assert counter.update(0.30, timestamp=2.05) is False
    assert counter.total_blinks == 0


def test_analyzer_returns_both_eye_ears_and_blink_count():
    analyzer = EyeFatigueAnalyzer(ear_threshold=0.22, consecutive_frames=2)
    open_eye = eye_points(5)
    closed_eye = eye_points(1)
    assert analyzer.process({"left_eye": open_eye, "right_eye": open_eye}, 1.0)["avg_ear"] == pytest.approx(0.3333)
    analyzer.process({"left_eye": closed_eye, "right_eye": closed_eye}, 1.1)
    analyzer.process({"left_eye": closed_eye, "right_eye": closed_eye}, 1.2)
    result = analyzer.process({"left_eye": open_eye, "right_eye": open_eye}, 1.3)
    assert result["blink_detected"] is True
    assert result["total_blinks"] == 1


def test_missing_distance_is_not_fabricated_or_counted_as_proximity():
    calculator = EFICalculator(ear_threshold=0.22)
    result = calculator.process(
        {
            "avg_ear": 0.30,
            "left_ear": 0.30,
            "right_ear": 0.30,
            "blink_detected": False,
            "blinks_per_minute": None,
            "blink_rate_ready": False,
            "total_blinks": 0,
            "distance_cm": None,
        },
        dt=1.0,
    )
    assert result["distance_cm"] is None
    assert result["score_distance"] == 0.0
    assert result["blinks_per_min"] is None
    assert result["blink_rate_ready"] is False
    assert result["avg_blink_20m"] is None
    assert result["avg_distance_20m"] is None
    assert 0.0 <= result["strain_score"] <= 100.0


def test_ear_rejects_zero_horizontal_eye_width():
    points = eye_points(5)
    points[3] = points[0]
    with pytest.raises(ValueError, match="horizontal eye width"):
        calculate_ear(points)


def test_reset_interval_keeps_session_totals_but_clears_interval_averages():
    calculator = EFICalculator(ear_threshold=0.22)
    calculator.process(
        {"avg_ear": 0.30, "blink_detected": False, "blinks_per_minute": 15.0, "distance_cm": 50.0},
        dt=1.0,
    )
    assert calculator.get_20min_factors()["avg_total_20m"] is not None
    session_sample_count = len(calculator.session_scores)

    calculator.reset_interval()

    assert calculator.get_20min_factors()["avg_total_20m"] is None
    assert len(calculator.session_scores) == session_sample_count
    assert calculator.stare_time == 0.0
