from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from .. import db
from ..models import Student, Prediction, User
from ..utils import role_required
from ..services.ml_service import get_ml_service


dashboard_bp = Blueprint('dashboard', __name__)

"""
Dashboard API Routes.
Provides aggregated statistics and metrics for the admin and teacher dashboards.
"""

def _latest_predictions_subquery():
    return (
        db.session.query(
            Prediction.student_id,
            func.max(Prediction.created_at).label('max_created_at'),
        )
        .group_by(Prediction.student_id)
        .subquery()
    )


@dashboard_bp.route('/stats', methods=['GET'])
@jwt_required()
@role_required(['admin', 'guru', 'orang_tua'])
def stats():
    """
    Get global statistics including total students, average predicted scores,
    risk distributions, top risky students, and global feature importances.
    """
    student_agg = db.session.query(
        func.count(Student.id),
        func.avg(Student.nilai_rata_rata_raport),
        func.count(Student.nilai_rata_rata_raport),
    ).one()

    total_students = int(student_agg[0] or 0)
    rata_rata_nilai_raport = float(student_agg[1] or 0.0)
    jumlah_siswa_dinilai = int(student_agg[2] or 0)

    latest_subq = _latest_predictions_subquery()
    latest_preds_q = (
        db.session.query(Prediction)
        .join(
            latest_subq,
            (Prediction.student_id == latest_subq.c.student_id)
            & (Prediction.created_at == latest_subq.c.max_created_at),
        )
    )

    # Deduplicate in case two predictions share the exact same timestamp
    latest_preds = {}
    for prediction in latest_preds_q.all():
        latest_preds[prediction.student_id] = prediction

    avg_score = 0.0
    scored_students = 0
    risk_counts = {'Beresiko': 0, 'Aman': 0, 'Sangat Aman': 0}
    top_risky_students = []

    if latest_preds:
        scores = [p.predicted_exam_score for p in latest_preds.values() if p.predicted_exam_score is not None]
        if scores:
            avg_score = sum(scores) / len(scores)
            scored_students = len(scores)

        ordered_predictions = sorted(
            latest_preds.values(),
            key=lambda item: item.predicted_exam_score if item.predicted_exam_score is not None else 10**9,
        )[:5]

        top_ids = [p.student_id for p in ordered_predictions]
        students_map = {
            s.id: s for s in Student.query.filter(Student.id.in_(top_ids)).all()
        } if top_ids else {}
        user_ids = {s.user_id for s in students_map.values() if s.user_id}
        users_map = {
            u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()
        } if user_ids else {}

        for prediction in ordered_predictions:
            student = students_map.get(prediction.student_id)
            user = users_map.get(student.user_id) if student and student.user_id else None
            top_risky_students.append({
                'student_id': prediction.student_id,
                'nama': student.nama_siswa if student else '-',
                'nisn': student.nisn if student else '-',
                'role': user.role if user else 'siswa',
                'predicted_score': round(prediction.predicted_exam_score, 2) if prediction.predicted_exam_score is not None else None,
                'risk_status': prediction.risk_status,
            })

        for prediction in latest_preds.values():
            if prediction.risk_status in risk_counts:
                risk_counts[prediction.risk_status] += 1

    global_shap = []
    try:
        ml = get_ml_service()
        if hasattr(ml.classifier, 'feature_importances_'):
            importances = ml.classifier.feature_importances_
            features = ml.train_columns if ml.train_columns is not None else ml.feature_names
            if features is not None and len(features) == len(importances):
                name_map = {
                    'presentase_kehadiran': 'Presentase Kehadiran',
                    'presentase_kehadiran_efektif': 'Libur Tanpa Keterangan',
                    'skor_time_management': 'Skor Time Management',
                    'industry_readiness': 'Kesiapan Industri',
                    'jam_belajar_per_hari': 'Jam Belajar per Hari',
                    'screen_time': 'Screen Time',
                    'motivasi_akademik': 'Motivasi Akademik',
                    'jam_tidur': 'Jam Tidur',
                }
                for f, imp in zip(features, importances):
                    clean_name = name_map.get(f, f.replace('_', ' ').title())
                    global_shap.append({
                        'feature': clean_name,
                        'importance': round(float(imp) * 100, 2)
                    })

                global_shap.sort(key=lambda x: x['importance'], reverse=True)
                global_shap = global_shap[:6]
    except Exception as e:
        print("Error fetching global SHAP:", e)

    return jsonify({
        'total_siswa': total_students,
        'rata_rata_prediksi': round(avg_score, 2),
        'jumlah_siswa_berprediksi': scored_students,
        'rata_rata_nilai_raport': round(rata_rata_nilai_raport, 2),
        'jumlah_siswa_dinilai': jumlah_siswa_dinilai,
        'beresiko': risk_counts.get('Beresiko', 0),
        'aman': risk_counts.get('Aman', 0),
        'sangat_aman': risk_counts.get('Sangat Aman', 0),
        'top_risky_students': top_risky_students,
        'global_shap': global_shap,
    }), 200