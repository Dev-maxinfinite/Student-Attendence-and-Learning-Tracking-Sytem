import cv2
import pandas as pd
from datetime import datetime
import os
import time

# ================== Step 1: CSV setup ==================
CSV_FILE = 'attendance.csv'

if not os.path.exists(CSV_FILE):
    with open(CSV_FILE, 'w') as f:
        f.write('StudentID,Name,Date,Time,Emotion\n')

today = datetime.now().strftime('%d-%m-%Y')

# Read already marked IDs
try:
    df = pd.read_csv(CSV_FILE)
    already_marked = set(df[df['Date'] == today]['StudentID'].astype(str))
except (FileNotFoundError, pd.errors.EmptyDataError):
    already_marked = set()

print(f"🗓️ Already marked today: {already_marked}")

# ================== Step 2: Camera setup ==================
cap = cv2.VideoCapture(0)
detector = cv2.QRCodeDetector()

if not cap.isOpened():
    print("❌ Error: Camera not detected!")
    exit()

print("\n📸 QR Code Scanner started. Press 'q' to quit.\n")

# ================== Step 3: Main loop ==================
while True:
    ret, frame = cap.read()
    if not ret:
        print("❌ Frame not captured from camera.")
        break

    # Convert to grayscale (better for detection)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # Detect and decode QR code
    data, bbox, _ = detector.detectAndDecode(gray)

    if bbox is not None:
        # Draw a bounding box around detected QR
        for i in range(len(bbox)):
            pt1 = tuple(map(int, bbox[i][0]))
            pt2 = tuple(map(int, bbox[(i + 1) % len(bbox)][0]))
            cv2.line(frame, pt1, pt2, (0, 255, 0), 2)

    if data:
        print(f"📥 QR Data received: {data}")
        lines = data.strip().split('\n')
        details = {}

        for line in lines:
            parts = line.split(':', 1)
            if len(parts) == 2:
                details[parts[0].strip()] = parts[1].strip()

        sid = details.get('StudentID')
        name = details.get('Name', 'Unknown')

        if sid:
            if sid not in already_marked:
                # Mark attendance
                with open(CSV_FILE, 'a') as f:
                    f.write(f"{sid},{name},{today},{datetime.now().strftime('%H:%M:%S')},\n")
                already_marked.add(sid)
                print(f"✅ Attendance marked for {name} ({sid})")

                cv2.putText(frame, f"Marked: {name}", (50, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3)
                cv2.imshow("QR Attendance", frame)
                cv2.waitKey(1500)
            else:
                cv2.putText(frame, "Already Marked", (50, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
                cv2.imshow("QR Attendance", frame)
                cv2.waitKey(1500)
        else:
            print("⚠️ QR does not contain StudentID")

    cv2.imshow("QR Attendance", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("🛑 Scanner stopped by user.")
        break

cap.release()
cv2.destroyAllWindows()
