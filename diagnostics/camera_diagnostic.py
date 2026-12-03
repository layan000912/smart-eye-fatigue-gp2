"""Interactive Windows webcam + MediaPipe diagnostic for Smart Eye Fatigue.
Run from the project root: python diagnostics/camera_diagnostic.py
Press q or Esc to close the preview.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import cv2
except Exception as exc:
    print(f"FAIL: OpenCV import failed: {exc}")
    raise SystemExit(2)

try:
    from processing.landmark_extractor import LandmarkExtractor
except Exception as exc:
    print(f"FAIL: MediaPipe/landmark extractor import failed: {exc}")
    print("Install project requirements with Python 3.12: python -m pip install -r requirements.txt")
    raise SystemExit(3)


def main() -> int:
    cap = None
    selected = None
    for index in (0, 1, 2, 3):
        candidate = cv2.VideoCapture(index, cv2.CAP_DSHOW) if sys.platform == "win32" else cv2.VideoCapture(index)
        if candidate.isOpened():
            ok, frame = candidate.read()
            if ok and frame is not None:
                cap, selected = candidate, index
                break
        candidate.release()

    if cap is None:
        print("FAIL: No webcam returned a frame. Check Windows camera permissions and close apps using the camera.")
        return 4

    print(f"PASS: Camera index {selected} opened. Showing live preview; press q or Esc to exit.")
    face_frames = 0
    total_frames = 0
    start = time.monotonic()
    try:
        with LandmarkExtractor() as extractor:
            while True:
                ok, frame = cap.read()
                if not ok or frame is None:
                    print("FAIL: Camera stopped returning frames.")
                    return 5
                total_frames += 1
                eyes = extractor.extract(frame)
                if eyes:
                    face_frames += 1
                    frame = extractor.draw(frame, eyes)
                    status = "FACE / EYES DETECTED"
                    color = (0, 180, 0)
                else:
                    status = "NO FACE - look toward the camera"
                    color = (0, 0, 220)
                cv2.putText(frame, status, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)
                cv2.putText(frame, f"Camera {selected} | q: quit", (12, 54), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1)
                cv2.imshow("Smart Eye - Camera Diagnostic", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
    except Exception as exc:
        print(f"FAIL: Face/eye analysis crashed: {exc}")
        return 6
    finally:
        cap.release()
        cv2.destroyAllWindows()

    elapsed = max(time.monotonic() - start, 0.001)
    print(f"Frames: {total_frames}; face detected: {face_frames}; FPS: {total_frames / elapsed:.1f}")
    if face_frames == 0:
        print("WARNING: Camera works, but MediaPipe did not detect a face during this test.")
        return 7
    print("PASS: Camera capture and MediaPipe face/eye landmarks ran successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
