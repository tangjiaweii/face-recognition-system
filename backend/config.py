"""Configuration for Face Recognition System"""
import os
import cv2

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SECRET_KEY = 'face-recognition-system-secret-key-2026'
SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'data', 'face_recognition.db')
SQLALCHEMY_TRACK_MODIFICATIONS = False

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
FACE_DATA_DIR = os.path.join(BASE_DIR, 'data', 'faces')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'bmp'}

HAAR_CASCADE_PATH = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'

# Face recognition threshold (lower = stricter for LBPH)
# Higher value = more lenient matching (recommended: 100-150)
FACE_CONFIDENCE_THRESHOLD = 120
RECOGNITION_MODEL_PATH = os.path.join(BASE_DIR, 'data', 'lbph_model.yml')
LABEL_MAP_PATH = os.path.join(BASE_DIR, 'data', 'label_map.npy')

# Pagination
RECORDS_PER_PAGE = 20
