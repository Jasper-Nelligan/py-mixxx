from .helpers import wait_until


def test_recording(mx):
    # A run that stopped part-way may have left it recording.
    mx.recording.stop()
    assert mx.recording.status == "off"
    try:
        mx.recording.start()
        wait_until(mx, lambda: mx.recording.status == "recording", "recording")
        mx.recording.start()  # already recording, so it carries on
        assert mx.recording.is_active
    finally:
        mx.recording.stop()
    assert mx.recording.status == "off"
    assert mx.recording.is_active is False
