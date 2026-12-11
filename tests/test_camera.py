from camera.camera import Camera


class FakeCapture:
    def __init__(self, opened=True, frame_ok=True):
        self.opened = opened
        self.frame_ok = frame_ok
        self.released = False
        self.settings = {}

    def isOpened(self):
        return self.opened

    def read(self):
        return self.frame_ok, object() if self.frame_ok else None

    def set(self, key, value):
        self.settings[key] = value

    def release(self):
        self.released = True


def test_camera_open_and_capture(monkeypatch):
    fake = FakeCapture()
    monkeypatch.setattr("camera.camera.os.name", "posix")
    monkeypatch.setattr("camera.camera.cv2.VideoCapture", lambda *args: fake)
    camera = Camera(camera_id=0)
    assert camera.open() is True
    assert camera.capture_frame() is not None
    camera.release()
    assert fake.released is True
    assert camera.cap is None


def test_camera_open_failure_returns_false(monkeypatch):
    fake = FakeCapture(opened=False)
    monkeypatch.setattr("camera.camera.os.name", "posix")
    monkeypatch.setattr("camera.camera.cv2.VideoCapture", lambda *args: fake)
    camera = Camera(camera_id=0)
    assert camera.open() is False
    camera.release()
    assert fake.released is True


def test_camera_read_failure_returns_none(monkeypatch):
    fake = FakeCapture(frame_ok=False)
    monkeypatch.setattr("camera.camera.os.name", "posix")
    monkeypatch.setattr("camera.camera.cv2.VideoCapture", lambda *args: fake)
    camera = Camera(camera_id=0)
    assert camera.open() is True
    assert camera.capture_frame() is None
    camera.release()


def test_windows_skips_a_backend_that_opens_but_gives_no_frames(monkeypatch):
    import camera.camera as cam

    dead, alive = FakeCapture(frame_ok=False), FakeCapture()
    captures = {cam.cv2.CAP_DSHOW: dead, cam.cv2.CAP_MSMF: alive}
    monkeypatch.setattr("camera.camera.os.name", "nt")
    monkeypatch.setattr("camera.camera.cv2.VideoCapture", lambda index, backend=None: captures[backend])
    camera = Camera(camera_id=0)
    assert camera.open() is True
    assert camera.cap is alive and dead.released is True
