"""Frequency/volume persistence: last set values are restored on startup."""
import wx

import tone_generator
from tone_generator import MainFrame


_APP = None


def _ensure_app():
    # The app object must stay referenced, or it is destroyed as soon as the
    # helper returns and every later wx call reports that no app exists.
    global _APP
    if _APP is None:
        _APP = wx.GetApp() or wx.App(False)
    return _APP


def _no_devices(monkeypatch):
    """Keep frame construction off real audio hardware."""
    monkeypatch.setattr(tone_generator, "list_loopback_devices", lambda: [])
    monkeypatch.setattr(tone_generator, "list_capture_devices", lambda: [])
    monkeypatch.setattr(tone_generator, "list_playback_devices", lambda: [])


def _use_config_file(monkeypatch, path):
    """Point MainFrame at a wx.FileConfig on a temp file, fresh per call.

    A new FileConfig per _config() call mirrors a new process reading the
    backing store, which is what makes the restore assertions meaningful.
    """
    monkeypatch.setattr(
        MainFrame,
        "_config",
        lambda self: wx.FileConfig(localFilename=str(path)),
    )


def _read_saved(path):
    cfg = wx.FileConfig(localFilename=str(path))
    return cfg.ReadFloat("frequency", -1.0), cfg.ReadInt("volume", -1)


def test_first_run_uses_defaults(tmp_path, monkeypatch):
    _ensure_app()
    _no_devices(monkeypatch)
    _use_config_file(monkeypatch, tmp_path / "prefs.ini")
    frame = MainFrame()
    try:
        assert frame.freq_input.GetValue() == tone_generator.DEFAULT_FREQUENCY
        assert frame.vol_slider.GetValue() == tone_generator.DEFAULT_VOLUME
        assert frame.gen.frequency == tone_generator.DEFAULT_FREQUENCY
        assert frame.gen.volume == tone_generator.DEFAULT_VOLUME / 100.0
    finally:
        frame.Destroy()


def test_frequency_and_volume_are_saved_and_restored(tmp_path, monkeypatch):
    _ensure_app()
    _no_devices(monkeypatch)
    path = tmp_path / "prefs.ini"
    _use_config_file(monkeypatch, path)

    frame = MainFrame()
    try:
        frame.freq_input.SetValue(440)
        frame._on_freq_change(None)
        # A preset choice replaces the typed value and is remembered too.
        frame.preset_choice.SetSelection(5)  # 3000 Hz
        frame._on_preset(None)
        frame.vol_slider.SetValue(55)
        frame._on_volume(None)
        assert _read_saved(path) == (3000.0, 55)
    finally:
        frame.Destroy()

    restored = MainFrame()
    try:
        assert restored.freq_input.GetValue() == 3000
        assert restored.vol_slider.GetValue() == 55
        assert restored.gen.frequency == 3000.0
        assert restored.gen.volume == 0.55
    finally:
        restored.Destroy()


def test_out_of_range_stored_values_are_clamped(tmp_path, monkeypatch):
    _ensure_app()
    _no_devices(monkeypatch)
    path = tmp_path / "prefs.ini"
    seed = wx.FileConfig(localFilename=str(path))
    seed.WriteFloat("frequency", 999999.0)
    seed.WriteInt("volume", 250)
    seed.Flush()
    del seed

    _use_config_file(monkeypatch, path)
    frame = MainFrame()
    try:
        assert frame.freq_input.GetValue() == MainFrame.FREQ_MAX
        assert frame.vol_slider.GetValue() == 100
    finally:
        frame.Destroy()
