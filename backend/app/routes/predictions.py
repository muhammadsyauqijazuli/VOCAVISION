import uuid

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..models import Student, Prediction, SHAPAnalysis, User
from ..services.ml_service import get_ml_service
from .. import db

"""
Predictions API Routes.
Handles execution of machine learning models and SHAP insight generation.
"""

predictions_bp = Blueprint('predictions', __name__)

# Explicit allowlist to prevent mass assignment on Student records
ALLOWED_STUDENT_UPDATE_FIELDS = frozenset({
    'nama_siswa',
    'jam_belajar_per_hari',
    'presentase_kehadiran',
    'presentase_kehadiran_efektif',
    'nilai_rata_rata_raport',
    'skor_time_management',
    'jam_tidur',
    'screen_time',
    'motivasi_akademik',
    'skor_skill_level',
    'gender',
    'rata_rata_pemasukan_keluarga',
    'pendidikan_terakhir_orang_tua',
    'kerja_sampingan',
    'study_environment',
    'kompetensi_skill_level',
    'industry_readiness',
    'stress_level',
    'jurusan',
})

@predictions_bp.route('/single', methods=['POST'])
@jwt_required()
def predict_single():
    """
    Execute a single prediction for a student based on input features.
    Creates or updates the student record if necessary, then saves the prediction results.
    """
    current_user_id = get_jwt_identity()
    current_user = db.session.get(User, current_user_id)
    if not current_user:
        return jsonify({'message': 'User tidak ditemukan'}), 404

    if current_user.role == 'orang_tua':
        return jsonify({'message': 'Akses ditolak'}), 403

    data = request.get_json(silent=True) or {}
    student_id = data.pop('student_id', None)
    user_id = data.pop('user_id', None)
    nisn = data.pop('nisn', None)
    nama = data.pop('nama_siswa', None)

    # Students may only predict/update their own record
    if current_user.role == 'siswa':
        user_id = current_user_id
        if student_id:
            target = db.session.get(Student, student_id)
            if not target:
                return jsonify({'message': 'Siswa tidak ditemukan'}), 404
            if target.user_id != current_user_id:
                return jsonify({'message': 'Akses ditolak'}), 403
            student = target
        else:
            student = Student.query.filter_by(user_id=current_user_id).first()
            if not student:
                student = Student(
                    user_id=current_user_id,
                    nisn=nisn or f'AUTO{str(uuid.uuid4())[:8]}',
                    nama_siswa=nama or current_user.nama or 'Tanpa Nama',
                    nilai_rata_rata_raport=float(data.get('nilai_rata_rata_raport') or 0),
                )
                db.session.add(student)
                db.session.flush()
    else:
        student = None
        if student_id:
            student = db.session.get(Student, student_id)
        elif user_id:
            student = Student.query.filter_by(user_id=user_id).first()
            if not student:
                student = Student(
                    user_id=user_id,
                    nisn=nisn or f'AUTO{str(uuid.uuid4())[:8]}',
                    nama_siswa=nama or 'Tanpa Nama',
                    nilai_rata_rata_raport=float(data.get('nilai_rata_rata_raport') or 0),
                )
                db.session.add(student)
                db.session.flush()
        else:
            if not nisn:
                nisn = f'AUTO{str(uuid.uuid4())[:8]}'
            student = Student.query.filter_by(nisn=nisn).first()
            if not student:
                student = Student(
                    nisn=nisn,
                    nama_siswa=nama or 'Tanpa Nama',
                    nilai_rata_rata_raport=float(data.get('nilai_rata_rata_raport') or 0),
                )
                db.session.add(student)
                db.session.flush()

    if not student:
        return jsonify({'message': 'Siswa tidak ditemukan'}), 404

    if nama is not None:
        student.nama_siswa = nama

    # Update only allowlisted student fields (prevent mass assignment)
    for key, value in data.items():
        if key in ALLOWED_STUDENT_UPDATE_FIELDS and hasattr(student, key):
            setattr(student, key, value)
    if current_user.role in ('admin', 'guru') and user_id and not student.user_id:
        student.user_id = user_id
    db.session.commit()

    # Build prediction feature dict from updated student record
    features = {
        'gender': student.gender,
        'rata_rata_pemasukan_keluarga': student.rata_rata_pemasukan_keluarga,
        'kerja_sampingan': student.kerja_sampingan,
        'pendidikan_terakhir_orang_tua': student.pendidikan_terakhir_orang_tua,
        'jam_belajar_per_hari': student.jam_belajar_per_hari,
        'jam_tidur': student.jam_tidur,
        'screen_time': student.screen_time,
        'presentase_kehadiran': student.presentase_kehadiran,
        'presentase_kehadiran_efektif': student.presentase_kehadiran_efektif,
        'industry_readiness': student.industry_readiness,
        'kompetensi_skill_level': student.kompetensi_skill_level,
        'study_environment': student.study_environment,
        'skor_time_management': student.skor_time_management,
        'motivasi_akademik': student.motivasi_akademik,
        'stress_level': student.stress_level,
        'skor_skill_level': student.skor_skill_level,
    }

    # Execute ML prediction using shared singleton
    result = get_ml_service().predict(features)

    # Save prediction and SHAP analysis to database
    pred = Prediction(
        student_id=student.id,
        predicted_exam_score=result['predicted_exam_score'],
        risk_status=result['risk_status'],
        model_version=result.get('model_version', '3.0.0')
    )
    db.session.add(pred)
    db.session.flush()

    for shap_item in result['shap_analysis']:
        db.session.add(SHAPAnalysis(
            prediction_id=pred.id,
            feature_name=shap_item['feature_name'],
            impact_value=shap_item['impact_value'],
            suggestion_text=shap_item['suggestion_text']
        ))
    db.session.commit()

    return jsonify({
        'student_id': student.id,
        'predicted_nilai_raport': result['predicted_exam_score'],
        'risk_status': result['risk_status'],
        'shap_analysis': result['shap_analysis']
    }), 201


@predictions_bp.route('/insight/<student_id>', methods=['GET'])
@jwt_required()
def get_insight(student_id):
    """
    Retrieve SHAP insights and recommendation factors for a specific student's latest prediction.
    """
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'message': 'User tidak ditemukan'}), 404

    # Resolve student ID (handles both primary key and user_id fallback)
    student = db.session.get(Student, student_id)
    if not student:
        student = Student.query.filter_by(user_id=student_id).first()

    if not student:
        return jsonify({'message': 'Siswa tidak ditemukan'}), 404

    if user.role == 'siswa' and student.user_id != user_id:
        return jsonify({'message': 'Akses ditolak'}), 403

    prediction = Prediction.query.filter_by(student_id=student.id).order_by(Prediction.created_at.desc()).first()
    if not prediction:
        return jsonify({'message': 'Prediksi tidak ditemukan'}), 404

    shap_rows = SHAPAnalysis.query.filter_by(prediction_id=prediction.id).all()
    return jsonify({
        'student_id': student.id,
        'student_name': student.nama_siswa,
        'predicted_nilai_raport': prediction.predicted_exam_score,
        'risk_status': prediction.risk_status,
        'shap_analysis': [
            {
                'feature_name': row.feature_name,
                'impact_value': row.impact_value,
                'suggestion_text': row.suggestion_text,
            }
            for row in shap_rows
        ]
    }), 200