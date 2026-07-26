"""Regression tests for the voice I/O setup guard.

Run from the repository root:
    .venv\\Scripts\\python.exe voice-agent\\test_voice_io_config.py
"""

from pathlib import Path


SOURCE = Path(__file__).with_name("agent.py").read_text(encoding="utf-8")


def test_no_silent_dummy_audio_fallback() -> None:
    assert "class DummySTT" not in SOURCE
    assert "class DummyTTS" not in SOURCE
    assert "def create_voice_io()" in SOURCE
    assert "Voice I/O is not configured: set OPENAI_API_KEY" in SOURCE


def test_openai_livekit_plugin_is_declared() -> None:
    requirements = Path(__file__).parents[1].joinpath("requirements.txt").read_text(
        encoding="utf-8"
    )
    assert "livekit-plugins-openai==1.6.6" in requirements


if __name__ == "__main__":
    test_no_silent_dummy_audio_fallback()
    test_openai_livekit_plugin_is_declared()
    print("voice I/O configuration regression tests passed")
