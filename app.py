"""Flask Backend - Face Recognition System (with frontend serving)"""
import os
import sys
import uuid
import webbrowser
import threading
from datetime import datetime, timedelta
from pathlib import Path
from functools import wraps

base_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, base_dir)
sys.path.insert(0, os.path.join(base_dir, 'backend'))

from flask import Flask, request, jsonify, session, send_from_directory, render_template
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from config import SECRET_KEY, UPLOAD_FOLDER, ALLOWED_EXTENSIONS, FACE_DATA_DIR
from models import (
    init_db, create_user, get_user_by_id, get_user_by_username,
    get_all_users, update_user, delete_user,
    add_recognition_record, get_recognition_records, get_recognition_count,
    get_recognition_stats, get_daily_stats, get_user_recognition_summary
)
from face_utils import (
    detect_face, extract_face_from_file, get_recognizer,
    load_all_face_data, retrain_model, FACE_SIZE,
    save_face_with_augmentation, get_face_db
)
import cv2
import numpy as np

app = Flask(__name__,
    static_folder=os.path.join(base_dir, 'frontend', 'static'),
    template_folder=os.path.join(base_dir, 'frontend', 'templates')
)
app.secret_key = SECRET_KEY
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.permanent_session_lifetime = timedelta(days=7)
CORS(app, supports_credentials=True)

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(FACE_DATA_DIR, exist_ok=True)


def save_face_with_augmentation(user_id, face_img):
    """Save face image with multiple augmented versions for better training"""
    import random

    # Save original
    face_data_path = os.path.join(FACE_DATA_DIR, f"{user_id}_{uuid.uuid4().hex[:8]}.png")
    cv2.imwrite(face_data_path, face_img)

    # Generate augmented versions
    h, w = face_img.shape[:2]
    augmentations = []

    # Slight brightness variations
    for beta in [-20, -10, 10, 20]:
        adjusted = cv2.convertScaleAbs(face_img, alpha=1.0, beta=beta)
        augmentations.append(adjusted)

    # Slight rotations
    for angle in [-5, -3, 3, 5]:
        M = cv2.getRotationMatrix2D((w/2, h/2), angle, 1.0)
        rotated = cv2.warpAffine(face_img, M, (w, h))
        augmentations.append(rotated)

    # Horizontal flip
    flipped = cv2.flip(face_img, 1)
    augmentations.append(flipped)

    # Slight scale variations
    for scale in [0.95, 1.05]:
        new_w, new_h = int(w * scale), int(h * scale)
        scaled = cv2.resize(face_img, (new_w, new_h))
        # Crop or pad to original size
        if scale > 1:
            start = (new_w - w) // 2
            scaled = scaled[start:start+h, start:start+w]
        else:
            pad_h = (h - new_h) // 2
            pad_w = (w - new_w) // 2
            scaled = cv2.copyMakeBorder(scaled, pad_h, h-new_h-pad_h, pad_w, w-new_w-pad_w, cv2.BORDER_REFLECT)
        augmentations.append(scaled)

    # Save all augmentations
    for aug_img in augmentations:
        aug_path = os.path.join(FACE_DATA_DIR, f"{user_id}_{uuid.uuid4().hex[:8]}.png")
        cv2.imwrite(aug_path, aug_img)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': '未登录'}), 401
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if session.get('role') != 'admin':
            return jsonify({'error': '需要管理员权限'}), 403
        return f(*args, **kwargs)
    return decorated


# ===================== Frontend Routes =====================

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory(
        os.path.join(base_dir, 'frontend', 'static'),
        filename
    )


# ===================== Auth Routes =====================

@app.route('/api/auth/register', methods=['POST'])
def register():
    username = request.form.get('username')
    password = request.form.get('password')
    student_id = request.form.get('student_id')
    id_card = request.form.get('id_card')

    if not all([username, password, student_id, id_card]):
        return jsonify({'error': '请填写所有必填字段'}), 400

    if len(password) < 6:
        return jsonify({'error': '密码长度至少6位'}), 400

    if get_user_by_username(username):
        return jsonify({'error': '用户名已存在'}), 400

    # Handle face photo
    face_image_path = None
    face_img = None

    if 'face_image' in request.files:
        file = request.files['face_image']
        if file.filename != '' and allowed_file(file.filename):
            filename = f"{uuid.uuid4()}_{secure_filename(file.filename)}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            # Detect face in uploaded image
            face_img, box = extract_face_from_file(filepath)
            if face_img is not None:
                face_data_filename = f"temp_{uuid.uuid4()}.png"
                face_data_path = os.path.join(app.config['UPLOAD_FOLDER'], face_data_filename)
                cv2.imwrite(face_data_path, face_img)
                face_image_path = face_data_path
                os.remove(filepath)  # Clean up original
            else:
                face_image_path = filepath

    if face_image_path is None:
        return jsonify({'error': '请上传包含人脸的清晰照片'}), 400

    password_hash = generate_password_hash(password)
    try:
        user_id = create_user(username, password_hash, student_id, id_card, face_image_path)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    # Save face to training data with augmentation
    if face_img is not None:
        save_face_with_augmentation(user_id, face_img)
        retrain_model()
    else:
        img = cv2.imread(face_image_path, cv2.IMREAD_GRAYSCALE)
        if img is not None:
            img_resized = cv2.resize(img, FACE_SIZE)
            save_face_with_augmentation(user_id, img_resized)
            retrain_model()

    return jsonify({'message': '注册成功', 'user_id': user_id}), 201


@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'error': '请输入用户名和密码'}), 400

    user = get_user_by_username(username)
    if not user or not check_password_hash(user['password_hash'], password):
        return jsonify({'error': '用户名或密码错误'}), 401

    if not user['is_active']:
        return jsonify({'error': '账户已被禁用'}), 403

    session['user_id'] = user['id']
    session['username'] = user['username']
    session['role'] = user['role']
    session.permanent = True

    return jsonify({
        'message': '登录成功',
        'user': {
            'id': user['id'],
            'username': user['username'],
            'role': user['role']
        }
    })


@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': '已退出登录'})


@app.route('/api/auth/check', methods=['GET'])
def check_auth():
    if 'user_id' in session:
        user = get_user_by_id(session['user_id'])
        if user:
            return jsonify({
                'authenticated': True,
                'user': {
                    'id': user['id'],
                    'username': user['username'],
                    'role': user['role']
                }
            })
    return jsonify({'authenticated': False})


# ===================== Face Recognition Routes =====================

@app.route('/api/recognition/recognize', methods=['POST'])
@login_required
def recognize_face():
    if 'face_image' not in request.files:
        return jsonify({'error': '请上传人脸图片'}), 400

    file = request.files['face_image']
    if file.filename == '':
        return jsonify({'error': '请选择图片文件'}), 400

    filename = f"capture_{uuid.uuid4()}.png"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    # Detect face
    face_img, box = extract_face_from_file(filepath)
    if face_img is None:
        return jsonify({'error': '未检测到人脸，请调整角度或光线'}), 400

    # Use face database for recognition
    db = get_face_db()
    user_id, confidence = db.recognize(face_img, threshold=0.01)

    if user_id:
        user = get_user_by_id(user_id)
        if user:
            add_recognition_record(user_id, confidence, filepath)
            return jsonify({
                'recognized': True,
                'user': {
                    'id': user['id'],
                    'username': user['username'],
                    'student_id': user['student_id']
                },
                'confidence': float(confidence)
            })

    # Not recognized - log attempt for current user
    add_recognition_record(session['user_id'], 999, filepath)
    return jsonify({'recognized': False, 'error': '未识别到匹配的人脸，请确保面部清晰、光线充足'})


# ===================== User Routes =====================

@app.route('/api/user/profile', methods=['GET'])
@login_required
def get_profile():
    user = get_user_by_id(session['user_id'])
    if not user:
        return jsonify({'error': '用户不存在'}), 404
    return jsonify({
        'id': user['id'],
        'username': user['username'],
        'student_id': user['student_id'],
        'role': user['role'],
        'created_at': user['created_at']
    })


@app.route('/api/user/records', methods=['GET'])
@login_required
def get_my_records():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    offset = (page - 1) * per_page

    records = get_recognition_records(
        user_id=session['user_id'],
        limit=per_page,
        offset=offset
    )
    total = get_recognition_count(user_id=session['user_id'])

    return jsonify({
        'records': records,
        'total': total,
        'page': page,
        'pages': max(1, (total + per_page - 1) // per_page)
    })


@app.route('/api/user/stats', methods=['GET'])
@login_required
def get_my_stats():
    stats = get_recognition_stats(user_id=session['user_id'])
    daily_stats = get_daily_stats(user_id=session['user_id'], days=30)
    return jsonify({
        'stats': stats,
        'daily': daily_stats
    })


# ===================== Admin Routes =====================

@app.route('/api/admin/users', methods=['GET'])
@admin_required
def admin_get_users():
    users = get_all_users()
    return jsonify({'users': users})


@app.route('/api/admin/users/<int:user_id>', methods=['DELETE'])
@admin_required
def admin_delete_user(user_id):
    if user_id == session['user_id']:
        return jsonify({'error': '不能删除自己'}), 400
    delete_user(user_id)
    return jsonify({'message': '用户已删除'})


@app.route('/api/admin/users/<int:user_id>/toggle', methods=['POST'])
@admin_required
def admin_toggle_user(user_id):
    user = get_user_by_id(user_id)
    if not user:
        return jsonify({'error': '用户不存在'}), 404
    new_status = 0 if user['is_active'] else 1
    update_user(user_id, is_active=new_status)
    return jsonify({'message': '状态已更新', 'is_active': bool(new_status)})


@app.route('/api/admin/records', methods=['GET'])
@admin_required
def admin_get_records():
    user_id = request.args.get('user_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 30, type=int)
    offset = (page - 1) * per_page

    records = get_recognition_records(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        limit=per_page,
        offset=offset
    )
    total = get_recognition_count(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date
    )

    return jsonify({
        'records': records,
        'total': total,
        'page': page,
        'pages': max(1, (total + per_page - 1) // per_page)
    })


@app.route('/api/admin/summary', methods=['GET'])
@admin_required
def admin_get_summary():
    summary = get_user_recognition_summary()
    return jsonify({'summary': summary})


@app.route('/api/admin/stats', methods=['GET'])
@admin_required
def admin_get_stats():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    stats = get_recognition_stats()
    daily_stats = get_daily_stats(days=90)

    if start_date and end_date:
        range_count = get_recognition_count(start_date=start_date, end_date=end_date)
        return jsonify({
            'stats': stats,
            'daily': daily_stats,
            'range_count': range_count,
            'start_date': start_date,
            'end_date': end_date
        })

    return jsonify({
        'stats': stats,
        'daily': daily_stats
    })


@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'time': datetime.now().isoformat()})


# ===================== Main =====================

if __name__ == '__main__':
    init_db()

    # Load face recognition model
    recognizer = get_recognizer()
    if not recognizer._loaded:
        print("[FaceRecognizer] No pre-trained model found. Loading existing face data...")
        faces, user_ids = load_all_face_data()
        if faces:
            recognizer.update(faces, user_ids)
            recognizer.save()
            print(f"[FaceRecognizer] Trained on {len(faces)} face images")
        else:
            print("[FaceRecognizer] No face data available. Register users to train.")

    print("=" * 60)
    print("  人脸识别考勤系统 - Face Recognition System")
    print("=" * 60)
    print(f"  访问地址: http://127.0.0.1:5000")
    print(f"  管理员账号: admin / admin123")
    print("=" * 60)

    # Auto-open browser after 1.5 seconds
    def open_browser():
        import time
        time.sleep(1.5)
        webbrowser.open('http://127.0.0.1:5000')
    threading.Thread(target=open_browser, daemon=True).start()

    app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)
