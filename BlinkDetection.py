import cv2
import dlib  # type: ignore
import imutils
import numpy as np
import threading
import requests
import matplotlib.pyplot as plt
import time

from scipy.spatial import distance as dist
from imutils import face_utils


# =========================
# EAR Calculation
# =========================
def calculate_EAR(eye):
    y1 = dist.euclidean(eye[1], eye[5])
    y2 = dist.euclidean(eye[2], eye[4])
    x1 = dist.euclidean(eye[0], eye[3])

    return (y1 + y2) / (2.0 * x1)


# =========================
# CONFIG
# =========================
BLINK_THRESH = 0.21
SUCC_FRAMES = 2   #We are only trying to capture slow blinks
DROWSY_TIME = 2  # seconds

ESP_IP = "10.78.121.227"

URL = f"http://{ESP_IP}/cam-lo.jpg"


# =========================
# STATE VARIABLES
# =========================
count_frame = 0
total_blinks = 0
show_blink = 0

eye_closed_start = None
buzzer_on = False

latest_frame = None
frame_lock = threading.Lock()
fetch_running = True


# =========================
# EAR GRAPH VARIABLES
# =========================
ear_values = []
time_values = []

start_time = time.time()


# =========================
# LOAD DLIB MODELS
# =========================
print("[INFO] Loading models...")

detector = dlib.get_frontal_face_detector()

landmark_predict = dlib.shape_predictor(
    "Model/shape_predictor_68_face_landmarks.dat"
)

(L_start, L_end) = face_utils.FACIAL_LANDMARKS_IDXS["left_eye"]
(R_start, R_end) = face_utils.FACIAL_LANDMARKS_IDXS["right_eye"]


# =========================
# FRAME FETCH THREAD
# =========================
session = requests.Session()


def fetch_loop():
    global latest_frame

    while fetch_running:
        try:
            response = session.get(URL, timeout=3)

            img_array = np.frombuffer(response.content, np.uint8)

            img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

            if img is not None:
                with frame_lock:
                    latest_frame = img

        except Exception as e:
            print("[FETCH ERROR]", e)


fetcher = threading.Thread(target=fetch_loop, daemon=True)
fetcher.start()


# =========================
# MATPLOTLIB GRAPH
# =========================
plt.ion()

fig, ax = plt.subplots()

line, = ax.plot([], [])

ax.set_xlabel("Time (seconds)")
ax.set_ylabel("EAR")
ax.set_title("EAR vs Time")

ax.set_ylim(0.0, 0.5)


# =========================
# START
# =========================
print("[INFO] Starting Blink Detection...")
print("[INFO] Press 'q' to quit")


# =========================
# MAIN LOOP
# =========================
while True:

    with frame_lock:

        if latest_frame is None:
            continue

        frame = latest_frame.copy()

    # Resize
    frame = imutils.resize(frame, width=640)

    # Convert
    img_rgb = np.ascontiguousarray(
        cv2.cvtColor(frame, cv2.COLOR_BGR2RGB),
        dtype=np.uint8
    )

    img_gray = np.ascontiguousarray(
        cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY),
        dtype=np.uint8
    )

    # Detect faces
    faces = detector(img_rgb, 0)

    for face in faces:

        # Facial landmarks
        shape = face_utils.shape_to_np(
            landmark_predict(img_gray, face)
        )

        left_eye = shape[L_start:L_end]
        right_eye = shape[R_start:R_end]

        # EAR
        left_EAR = calculate_EAR(left_eye)
        right_EAR = calculate_EAR(right_eye)

        avg_EAR = (left_EAR + right_EAR) / 2.0

        # Draw eye contours
        for eye in (left_eye, right_eye):

            hull = cv2.convexHull(eye)

            cv2.drawContours(
                frame,
                [hull],
                -1,
                (0, 255, 0),
                1
            )

        # =========================
        # EAR GRAPH UPDATE
        # =========================
        current_time = time.time() - start_time

        time_values.append(current_time)
        ear_values.append(avg_EAR)

        # Keep last 200 values
        time_values = time_values[-200:]
        ear_values = ear_values[-200:]

        line.set_xdata(time_values)
        line.set_ydata(ear_values)

        ax.relim()
        ax.autoscale_view()

        plt.draw()
        plt.pause(0.001)

        # =========================
        # BLINK + FATIGUE DETECTION
        # =========================
        if avg_EAR < BLINK_THRESH:

            count_frame += 1

            # Start timer if eyes just closed
            if eye_closed_start is None:
                eye_closed_start = time.time()

            closed_duration = time.time() - eye_closed_start

            # Drowsiness Alert
            if closed_duration >= DROWSY_TIME:

                cv2.putText(
                    frame,
                    "DROWSINESS ALERT!",
                    (20, 100),
                    cv2.FONT_HERSHEY_DUPLEX,
                    1.1,
                    (0, 0, 255),
                    2
                )

                # Turn buzzer ON
                if not buzzer_on:

                    try:
                        requests.get(
                            f"http://{ESP_IP}/buzzer/on",
                            timeout=1
                        )

                        buzzer_on = True

                        print("[INFO] Buzzer ON")

                    except Exception as e:
                        print("[BUZZER ERROR]", e)

        else:

            # Blink Detected
            if count_frame >= SUCC_FRAMES:

                total_blinks += 1
                show_blink = 10

            count_frame = 0

            eye_closed_start = None

            # Turn buzzer OFF
            if buzzer_on:

                try:
                    requests.get(
                        f"http://{ESP_IP}/buzzer/off",
                        timeout=1
                    )

                    buzzer_on = False

                    print("[INFO] Buzzer OFF")

                except Exception as e:
                    print("[BUZZER ERROR]", e)

        # =========================
        # TEXT DISPLAY
        # =========================
        cv2.putText(
            frame,
            f"EAR: {avg_EAR:.2f}",
            (420, 30),
            cv2.FONT_HERSHEY_DUPLEX,
            0.8,
            (255, 255, 0),
            1
        )

        cv2.putText(
            frame,
            f"Blinks: {total_blinks}",
            (420, 60),
            cv2.FONT_HERSHEY_DUPLEX,
            0.8,
            (255, 255, 0),
            1
        )

    # Blink popup
    if show_blink > 0:

        cv2.putText(
            frame,
            "Blink Detected!",
            (20, 50),
            cv2.FONT_HERSHEY_DUPLEX,
            1.0,
            (0, 255, 0),
            2
        )

        show_blink -= 1

    # =========================
    # SHOW FRAME
    # =========================
    cv2.imshow("Fatigue Detection System", frame)

    key = cv2.waitKey(1) & 0xFF

    if key == ord('q'):
        break


# =========================
# CLEANUP
# =========================
fetch_running = False

cv2.destroyAllWindows()

plt.ioff()
plt.close()

print(f"[DONE] Total Blinks: {total_blinks}")