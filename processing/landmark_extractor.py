import argparse
import sys

import cv2
import mediapipe as mp
import numpy as np

# ترقيم MediaPipe Face Mesh، مرتب p1..p6
LEFT_EYE_IDX = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_IDX = [33, 160, 158, 133, 153, 144]


class LandmarkExtractor:
    def __init__(self, static_image_mode=False, min_detection_confidence=0.5,
                 min_tracking_confidence=0.5):
        self._face_mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=static_image_mode,
            max_num_faces=1,
            refine_landmarks=False,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def extract(self, frame):
        if frame is None or frame.size == 0:
            return None

        h, w = frame.shape[:2]

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self._face_mesh.process(rgb)

        if not results.multi_face_landmarks:
            return None

        lm = results.multi_face_landmarks[0].landmark

        def to_pixels(indices):
            return [(lm[i].x * w, lm[i].y * h) for i in indices]

        return {
            "left_eye": to_pixels(LEFT_EYE_IDX),
            "right_eye": to_pixels(RIGHT_EYE_IDX),
            "frame_size": (w, h),
        }

    def draw(self, frame, eyes):
        if eyes is None:
            return frame
        for key in ("left_eye", "right_eye"):
            pts = [(int(x), int(y)) for x, y in eyes[key]]
            for i, p in enumerate(pts, start=1):
                cv2.circle(frame, p, 2, (0, 255, 0), -1)
                cv2.putText(frame, str(i), (p[0], p[1] - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 0), 1)
            pts_arr = np.array(pts, dtype=np.int32)
            cv2.polylines(frame, [pts_arr], True, (0, 200, 255), 1)
        return frame

    def close(self):
        self._face_mesh.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def _test_image(path):
    frame = cv2.imread(path)
    if frame is None:
        sys.exit(f"ما قدرت أفتح الصورة: {path}")
    with LandmarkExtractor(static_image_mode=True) as ext:
        eyes = ext.extract(frame)
        print(eyes if eyes else "ما انكشف وجه")
        cv2.imshow("Task 2 - image", ext.draw(frame, eyes))
        cv2.waitKey(0)
    cv2.destroyAllWindows()


def _test_stream(source):
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        sys.exit("ما قدرت أفتح المصدر (فيديو/كاميرا)")
    with LandmarkExtractor() as ext:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            eyes = ext.extract(frame)
            status = "Face OK" if eyes else "No face"
            frame = ext.draw(frame, eyes)
            cv2.putText(frame, status, (10, 25), cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (0, 255, 0) if eyes else (0, 0, 255), 2)
            cv2.imshow("Task 2 - press q to quit", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    g = parser.add_mutually_exclusive_group(required=False)
    g.add_argument("--image", help="مسار صورة")
    g.add_argument("--video", help="مسار فيديو مسجل")
    g.add_argument("--webcam", action="store_true", help="الويب كام مباشرة")
    args = parser.parse_args()

    if args.image:
        _test_image(args.image)
    elif args.video:
        _test_stream(args.video)
    else:
        _test_stream(0)
