import cv2
from cvzone.HandTrackingModule import HandDetector

cap = cv2.VideoCapture(0)
cap.set(3, 640)
cap.set(4, 480)
detector = HandDetector()

while True:
    success, img = cap.read()
    hands = detector.findHands(img)
    cv2.imshow("Hands", img)
    cv2.waitKey(1)