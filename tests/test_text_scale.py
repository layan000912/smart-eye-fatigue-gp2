import pytest

from ui.styles import typography


@pytest.fixture(autouse=True)
def restore_scale():
    original = typography.text_scale()
    yield
    typography.set_text_scale(original)


def test_scaled_px_follows_the_chosen_text_size():
    typography.set_text_scale(1.0)
    base = typography.scaled_px(14)
    typography.set_text_scale(1.3)
    assert typography.scaled_px(14) > base


def test_text_scale_is_clamped():
    typography.set_text_scale(9.0)
    assert typography.text_scale() == 1.4
    typography.set_text_scale(0.1)
    assert typography.text_scale() == 0.85


def test_changing_the_scale_notifies_listeners():
    seen = []
    typography.set_text_scale(1.0)
    typography.scale_signals.changed.connect(lambda: seen.append(True))
    typography.set_text_scale(1.15)
    assert seen


def test_settings_slider_follows_and_saves_the_text_size(qtbot=None):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from types import SimpleNamespace
    from ui.pages.settings_page import SettingsPage

    saved = SimpleNamespace(text_scale=1.0)
    ctx = SimpleNamespace(preferences=saved, user=None, weekly=None, user_changed=SimpleNamespace(connect=lambda *_: None))
    page = SettingsPage(ctx)
    slider = page.text_size_slider
    low, high = typography.TEXT_SCALE_PERCENT_RANGE
    assert (slider.minimum(), slider.maximum()) == (low, high)

    slider.setValue(115)
    page._apply_text_slider()
    assert typography.text_scale() == 1.15
    assert saved.text_scale == 1.15
    assert page.text_size_value.text() == "115%"
