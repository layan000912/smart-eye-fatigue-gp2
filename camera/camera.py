import os

import cv2

class Camera:
    """
    Handles video capture from the webcam (Input Layer).
    Provides capture_frame(), which returns a frame or None on error.
    """

    def __init__(self, camera_id: int = 0, resolution=(640, 480)):
        self.camera_id = camera_id
        self.resolution = resolution
        self.cap = None

    def open(self) -> bool:
        """Attempts to open the camera. Returns True on success, False on failure."""
        self.cap = None
        if os.name == "nt":
            # Windows: try DirectShow, then Media Foundation. Some laptop cameras "open" on one
            # backend but only ever return empty frames, so a backend counts only once it has
            # delivered a real frame.
            for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF):
                cap = cv2.VideoCapture(self.camera_id, backend)
                if cap.isOpened():
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
                    if self._delivers_frames(cap):
                        self.cap = cap
                        return True
                cap.release()
        if self.cap is None:
            self.cap = cv2.VideoCapture(self.camera_id)

        if not self.cap.isOpened():
            print(f"[ERROR] Camera not found at index {self.camera_id}")
            self.cap.release()
            self.cap = None
            return False

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
        return True

    @staticmethod
    def _delivers_frames(cap, attempts: int = 15) -> bool:
        """Cameras need a few reads to warm up; give them up to `attempts` tries."""
        for _ in range(attempts):
            ok, frame = cap.read()
            if ok and frame is not None:
                return True
        return False

    def capture_frame(self):
        """
        Returns a single frame from the camera, or None if an error occurs
        (camera not opened, or disconnected during capture).
        """
        if self.cap is None or not self.cap.isOpened():
            return None

        ret, frame = self.cap.read()
        if not ret or frame is None:
            return None

        return frame

    def release(self):
        """Releases the camera and frees resources."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None


# ---- Standalone test ----
if __name__ == "__main__":
    camera = Camera(camera_id=0)

    if not camera.open():
        print("Could not start the camera. Please check the connection.")
    else:
        print("Camera started successfully. Press 'q' to quit.")
        while True:
            frame = camera.capture_frame()

            if frame is None:
                print("Camera disconnected or a read error occurred.")
                break

            cv2.imshow("Camera Module Test", frame)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

        camera.release()
        cv2.destroyAllWindows()