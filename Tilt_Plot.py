import serial
import matplotlib.pyplot as plt
from collections import deque
import time

PORT = 'COM11'
BAUD = 115200

ser = serial.Serial(PORT, BAUD, timeout=1)

time_data = deque(maxlen=300)
tilt_data = deque(maxlen=300)
avg_data = deque(maxlen=300)

plt.ion()

fig, ax = plt.subplots()

running = True

start_time = time.time()

print("Press 'q' in plot window to quit")


def on_key(event):
    global running

    if event.key == 'q':
        running = False


fig.canvas.mpl_connect('key_press_event', on_key)

try:

    while running:

        line = ser.readline().decode(
            'utf-8',
            errors='ignore'
        ).strip()

        if not line:
            continue

        print(line)

        # Ignore calibration messages
        if "Calibration" in line:
            continue

        if "CALIBRATION COMPLETE" in line:
            continue

        if "Average Tilt" in line:
            continue

        # Only process proper data lines
        if "Tilt:" not in line:
            continue

        parts = line.split(',')

        tilt = float(parts[0].split(':')[1])
        avgTilt = float(parts[1].split(':')[1])

        current_time = time.time() - start_time

        time_data.append(current_time)
        tilt_data.append(tilt)
        avg_data.append(avgTilt)

        ax.clear()

        ax.plot(time_data, tilt_data, label='Tilt')

        ax.plot(
            time_data,
            avg_data,
            linestyle='--',
            label='Average Tilt'
        )

        ax.set_title("Tilt vs Time")
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Tilt Angle")

        ax.legend()

        ax.grid(True)

        plt.pause(0.01)

except KeyboardInterrupt:

    print("\nProgram stopped manually")

finally:

    ser.close()
    plt.close()