"""Face detection and recognition utilities using OpenCV"""
import os
import sys
import cv2
import numpy as np
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FACE_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'faces')
os.makedirs(FACE_DATA_DIR, exist_ok=True)

# Face detector
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

# Constants
FACE_SIZE = (100, 100)


def detect_face(image):
    """Detect face in image, return (face_img, box) or (None, None)"""
    if image is None:
        return None, None

    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image

    # Equalize histogram for better detection
    gray = cv2.equalizeHist(gray)

    faces = face_cascade.detectMultiScale(gray, 1.05, 3, minSize=(40, 40))

    if len(faces) == 0:
        faces = face_cascade.detectMultiScale(gray, 1.1, 2, minSize=(30, 30))

    if len(faces) == 0:
        return None, None

    (x, y, w, h) = max(faces, key=lambda f: f[2] * f[3])

    # Add margin
    m = int(w * 0.1)
    x, y = max(0, x - m), max(0, y - m)
    w = min(gray.shape[1] - x, w + 2 * m)
    h = min(gray.shape[0] - y, h + 2 * m)

    face_img = gray[y:y + h, x:x + w]
    face_img = cv2.resize(face_img, FACE_SIZE)
    return face_img, (x, y, w, h)


def extract_face_from_file(filepath):
    """Extract face from image file"""
    image = cv2.imread(filepath)
    if image is None:
        return None, None
    return detect_face(image)


def preprocess(face_img):
    """Normalize face for comparison"""
    if face_img is None:
        return None
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(face_img)


def compute_ssim(img1, img2):
    """Compute Structural Similarity Index between two images"""
    C1 = (0.01 * 255) ** 2
    C2 = (0.03 * 255) ** 2

    img1 = img1.astype(np.float64)
    img2 = img2.astype(np.float64)

    mu1 = cv2.GaussianBlur(img1, (11, 11), 1.5)
    mu2 = cv2.GaussianBlur(img2, (11, 11), 1.5)

    mu1_sq = mu1 ** 2
    mu2_sq = mu2 ** 2
    mu1_mu2 = mu1 * mu2

    sigma1_sq = cv2.GaussianBlur(img1 ** 2, (11, 11), 1.5) - mu1_sq
    sigma2_sq = cv2.GaussianBlur(img2 ** 2, (11, 11), 1.5) - mu2_sq
    sigma12 = cv2.GaussianBlur(img1 * img2, (11, 11), 1.5) - mu1_mu2

    ssim_map = ((2 * mu1_mu2 + C1) * (2 * sigma12 + C2)) / \
               ((mu1_sq + mu2_sq + C1) * (sigma1_sq + sigma2_sq + C2))

    return float(ssim_map.mean())


def compare_faces(face1, face2):
    """
    Compare two face images. Returns score 0-1 (higher = more similar).
    """
    if face1 is None or face2 is None:
        return 0.0

    p1 = preprocess(face1)
    p2 = preprocess(face2)

    # Method 1: SSIM (structural similarity) - best for face comparison
    ssim_score = compute_ssim(p1, p2)
    ssim_score = max(0, ssim_score)

    # Method 2: Normalized cross-correlation
    f1 = p1.flatten().astype(np.float64)
    f2 = p2.flatten().astype(np.float64)
    ncc = np.dot(f1, f2) / (np.linalg.norm(f1) * np.linalg.norm(f2) + 1e-10)
    ncc = max(0, ncc)

    # Method 3: Histogram correlation (辅助)
    h1 = cv2.calcHist([p1], [0], None, [64], [0, 256])
    h2 = cv2.calcHist([p2], [0], None, [64], [0, 256])
    cv2.normalize(h1, h1, 0, 1, cv2.NORM_MINMAX)
    cv2.normalize(h2, h2, 0, 1, cv2.NORM_MINMAX)
    hist_corr = cv2.compareHist(h1, h2, cv2.HISTCMP_CORREL)
    hist_corr = max(0, hist_corr)

    # Weighted combination: SSIM is most important
    score = 0.50 * ssim_score + 0.35 * ncc + 0.15 * hist_corr
    return float(score)


class FaceDatabase:
    """Face storage and matching"""

    def __init__(self):
        self.db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'face_db.npy')
        self.data = {}  # {user_id: [face_img1, face_img2, ...]}
        self.load()

    def load(self):
        if os.path.exists(self.db_path):
            try:
                self.data = np.load(self.db_path, allow_pickle=True).item()
            except:
                self.data = {}

    def save(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        np.save(self.db_path, self.data)

    def add_face(self, user_id, face_img):
        face_img = cv2.resize(face_img, FACE_SIZE)
        if user_id not in self.data:
            self.data[user_id] = []
        self.data[user_id].append(face_img.copy())
        self.save()

    def recognize(self, face_img, threshold=0.50):
        """
        Recognize face. Returns (user_id, confidence) or (None, None).
        """
        face_img = cv2.resize(face_img, FACE_SIZE)

        best_user = None
        best_score = 0

        for uid, stored_faces in self.data.items():
            scores = []
            for stored in stored_faces:
                s = compare_faces(face_img, stored)
                scores.append(s)
            if scores:
                # Use top-3 average for stability
                top_scores = sorted(scores, reverse=True)[:3]
                avg_score = sum(top_scores) / len(top_scores)
                if avg_score > best_score:
                    best_score = avg_score
                    best_user = uid

        if best_user and best_score > threshold:
            confidence = (1.0 - best_score) * 100
            return best_user, confidence

        return None, None

    def get_user_count(self):
        return len(self.data)

    def get_total_faces(self):
        return sum(len(v) for v in self.data.values())


_face_db = None

def get_face_db():
    global _face_db
    if _face_db is None:
        _face_db = FaceDatabase()
    return _face_db


def load_all_face_data():
    """Load face images from disk"""
    faces, user_ids = [], []
    if not os.path.exists(FACE_DATA_DIR):
        return [], []
    for fname in os.listdir(FACE_DATA_DIR):
        if fname.endswith(('.png', '.jpg', '.jpeg')):
            try:
                uid = int(Path(fname).stem.split('_')[0])
                img = cv2.imread(os.path.join(FACE_DATA_DIR, fname), cv2.IMREAD_GRAYSCALE)
                if img is not None:
                    faces.append(cv2.resize(img, FACE_SIZE))
                    user_ids.append(uid)
            except:
                continue
    return faces, user_ids


def save_face_with_augmentation(user_id, face_img):
    """Save face with augmented versions"""
    import uuid
    db = get_face_db()

    h, w = face_img.shape[:2]
    augmented = [face_img]

    # Brightness
    for b in [-30, -15, 15, 30]:
        augmented.append(cv2.convertScaleAbs(face_img, alpha=1.0, beta=b))

    # Rotation
    for a in [-8, -4, 4, 8]:
        M = cv2.getRotationMatrix2D((w/2, h/2), a, 1.0)
        augmented.append(cv2.warpAffine(face_img, M, (w, h), borderMode=cv2.BORDER_REFLECT))

    # Flip
    augmented.append(cv2.flip(face_img, 1))

    # Scale
    for s in [0.9, 1.1]:
        nw, nh = int(w * s), int(h * s)
        sc = cv2.resize(face_img, (nw, nh))
        if s > 1:
            st = (nw - w) // 2
            sc = sc[st:st+h, st:st+w]
        else:
            ph, pw = (h - nh) // 2, (w - nw) // 2
            sc = cv2.copyMakeBorder(sc, ph, h-nh-ph, pw, w-nw-pw, cv2.BORDER_REFLECT)
        augmented.append(sc)

    # Save to disk and database
    for img in augmented:
        path = os.path.join(FACE_DATA_DIR, f"{user_id}_{uuid.uuid4().hex[:8]}.png")
        cv2.imwrite(path, img)
        db.add_face(user_id, img)

    return len(augmented)


# Legacy compatibility
class SimpleRecognizer:
    def __init__(self):
        self._loaded = False

    def predict(self, face_img):
        return get_face_db().recognize(face_img)

    def update(self, faces, ids):
        db = get_face_db()
        for img, uid in zip(faces, ids):
            db.add_face(uid, img)
        self._loaded = True
        return True

    def save(self):
        get_face_db().save()
        self._loaded = True


_recognizer = None

def get_recognizer():
    global _recognizer
    if _recognizer is None:
        _recognizer = SimpleRecognizer()
        _recognizer._loaded = True
    return _recognizer


def retrain_model():
    global _face_db
    _face_db = FaceDatabase()
    faces, user_ids = load_all_face_data()
    for img, uid in zip(faces, user_ids):
        _face_db.add_face(uid, img)
    return True
