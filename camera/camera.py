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
            # Prefer DirectShow on Windows, then fall back to OpenCV's default backend.
            cap = cv2.VideoCapture(self.camera_id, cv2.CAP_DSHOW)
            if cap.isOpened():
                self.cap = cap
            else:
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