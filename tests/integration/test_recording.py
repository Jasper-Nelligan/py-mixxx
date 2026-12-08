from .helpers import wait_until


def test_recording(mx):
    # A run that stopped part-way may have left it recording.
    mx.stop_recording()
    assert mx.recording_status == "off"
    try:
        mx.start_recording()
        wait_until(mx, lambda: mx.recording_status == "recording", "recording")
        mx.start_recording()  # already recording, so it carries on
        assert mx.is_recording
    finally:
        mx.stop_recording()
    assert mx.recording_status == "off"
    assert mx.is_recording is False
