from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import func
from ..models import Student, Prediction, SHAPAnalysis, User
from .. import db
from ..utils import role_required


students_bp = Blueprint('students', __name__)

RISK_STATUS_ORDER = {'Beresiko': 0, 'Aman': 1, 'Sangat Aman': 2, None: -1}

"""
Students API Routes.
Handles fetching list of students and detailed profiles for Admin and Guru roles.
"""

def _latest_prediction_subquery():
    return (
        db.session.query(
            Prediction.student_id,
            func.max(Prediction.created_at).label('max_created_at'),
        )
        .group_by(Prediction.student_id)
        .subquery()
    )


@students_bp.route('', methods=['GET'])
@students_bp.route('/', methods=['GET'])
@jwt_required()
@role_required(['admin', 'guru', 'orang_tua'])
def get_students():
    """
    Retrieve a paginated list of students with optional search, filtering, and sorting.
    """
    search = request.args.get('search')
    risk_filter = request.args.get('risk_status')

    sort_by = request.args.get('sort_by')  # nama, nisn, predicted_score, risk_status
    sort_dir = request.args.get('sort_dir', 'asc')  # asc or desc
    try:
        page = max(int(request.args.get('page') or 1), 1)
    except Exception:
        page = 1
    try:
        page_size = int(request.args.get('page_size') or 30)
    except Exception:
        page_size = 30
    page_size = min(max(page_size, 1), 500)

    is_desc = sort_dir.lower() == 'desc'

    # Apply risk_status filter & predicted_score sorting at SQL level so pagination & total are accurate
    if risk_filter or sort_by in ('predicted_score', 'risk_status'):
        latest_subq = _latest_prediction_subquery()
        latest_pred = (
            db.session.query(
                Prediction.student_id,
                Prediction.predicted_exam_score,
                Prediction.risk_status,
                Prediction.created_at,
            )
            .join(
                latest_subq,
                (Prediction.student_id == latest_subq.c.student_id)
                & (Prediction.created_at == latest_subq.c.max_created_at),
            )
            .subquery()
        )

        query = db.session.query(Student, latest_pred).outerjoin(
            latest_pred, Student.id == latest_pred.c.student_id
        )
        if search:
            query = query.filter(
                Student.nama_siswa.ilike(f'%{search}%') | Student.nisn.ilike(f'%{search}%')
            )
        if risk_filter:
            query = query.filter(latest_pred.c.risk_status == risk_filter)

        total = query.count()

        if sort_by == 'nama':
            query = query.order_by(Student.nama_siswa.desc() if is_desc else Student.nama_siswa.asc())
        elif sort_by == 'nisn':
            query = query.order_by(Student.nisn.desc() if is_desc else Student.nisn.asc())
        elif sort_by == 'predicted_score':
            score_col = latest_pred.c.predicted_exam_score
            query = query.order_by(
                score_col.is_(None),
                score_col.desc() if is_desc else score_col.asc(),
            )
        elif sort_by == 'risk_status':
            risk_case = db.case(
                (latest_pred.c.risk_status == 'Beresiko', 0),
                (latest_pred.c.risk_status == 'Aman', 1),
                (latest_pred.c.risk_status == 'Sangat Aman', 2),
                else_=-1,
            )
            query = query.order_by(risk_case.desc() if is_desc else risk_case.asc())
        else:
            query = query.order_by(Student.created_at.desc())

        start = (page - 1) * page_size
        rows = query.offset(start).limit(page_size).all()

        result = []
        for s, _sid, pred_score, pred_risk, pred_created in rows:
            has_pred = pred_score is not None or pred_risk is not None
            result.append({
                'id': s.id,
                'nama': s.nama_siswa,
                'nisn': s.nisn,
                'predicted_score': pred_score if has_pred else None,
                'predicted_nilai_raport': pred_score if has_pred else None,
                'risk_status': pred_risk if has_pred else None,
                'latest_prediction': {
                    'predicted_score': pred_score,
                    'predicted_nilai_raport': pred_score,
                    'risk_status': pred_risk,
                    'created_at': pred_created.isoformat() if pred_created else None,
                } if has_pred else None,
            })

        return jsonify({
            'items': result,
            'total': total,
            'page': page,
            'page_size': page_size,
        }), 200

    # Standard fast path without risk filter
    query = Student.query
    if search:
        query = query.filter(
            Student.nama_siswa.ilike(f'%{search}%') | Student.nisn.ilike(f'%{search}%')
        )

    total = query.count()

    if sort_by == 'nama':
        query = query.order_by(Student.nama_siswa.desc() if is_desc else Student.nama_siswa.asc())
    elif sort_by == 'nisn':
        query = query.order_by(Student.nisn.desc() if is_desc else Student.nisn.asc())
    else:
        query = query.order_by(Student.created_at.desc())

    start = (page - 1) * page_size
    students = query.offset(start).limit(page_size).all()

    student_ids = [s.id for s in students]
    latest_preds = {}
    if student_ids:
        preds_q = (
            Prediction.query
            .filter(Prediction.student_id.in_(student_ids))
            .order_by(Prediction.student_id, Prediction.created_at.desc())
            .all()
        )
        for p in preds_q:
            if p.student_id not in latest_preds:
                latest_preds[p.student_id] = p

    result = []
    for s in students:
        pred = latest_preds.get(s.id)
        mapped_risk = pred.risk_status if pred else None
        result.append({
            'id': s.id,
            'nama': s.nama_siswa,
            'nisn': s.nisn,
            'predicted_score': pred.predicted_exam_score if pred else None,
            'predicted_nilai_raport': pred.predicted_exam_score if pred else None,
            'risk_status': mapped_risk,
            'latest_prediction': {
                'predicted_score': pred.predicted_exam_score if pred else None,
                'predicted_nilai_raport': pred.predicted_exam_score if pred else None,
                'risk_status': mapped_risk,
                'created_at': pred.created_at.isoformat() if pred and pred.created_at else None,
            } if pred else None,
        })

    return jsonify({
        'items': result,
        'total': total,
        'page': page,
        'page_size': page_size,
    }), 200


@students_bp.route('/<student_id>', methods=['GET'])
@jwt_required()
def get_student_detail(student_id):
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'message': 'User tidak ditemukan'}), 404

    student = db.session.get(Student, student_id)
    if not student:
        student = Student.query.filter_by(user_id=student_id).first()

    if not student:
        return jsonify({'message': 'Siswa tidak ditemukan'}), 404

    if user.role == 'siswa' and student.user_id != user_id:
        return jsonify({'message': 'Akses ditolak'}), 403

    pred = Prediction.query.filter_by(student_id=student.id).order_by(Prediction.created_at.desc()).first()

    return jsonify({
        'id': student.id,
        'user_id': student.user_id,
        'nama': student.nama_siswa,
        'nisn': student.nisn,
        'jam_belajar_per_hari': student.jam_belajar_per_hari,
        'presentase_kehadiran': student.presentase_kehadiran,
        'presentase_kehadiran_efektif': student.presentase_kehadiran_efektif,
        'nilai_rata_rata_raport': student.nilai_rata_rata_raport,
        'skor_time_management': student.skor_time_management,
        'jam_tidur': student.jam_tidur,
        'screen_time': student.screen_time,
        'motivasi_akademik': student.motivasi_akademik,
        'gender': student.gender,
        'rata_rata_pemasukan_keluarga': student.rata_rata_pemasukan_keluarga,
        'pendidikan_terakhir_orang_tua': student.pendidikan_terakhir_orang_tua,
        'kerja_sampingan': student.kerja_sampingan,
        'study_environment': student.study_environment,
        'kompetensi_skill_level': student.kompetensi_skill_level,
        'skor_skill_level': student.skor_skill_level,
        'industry_readiness': student.industry_readiness,
        'stress_level': student.stress_level,
        'jurusan': student.jurusan,
        'latest_prediction': {
            'predicted_score': pred.predicted_exam_score,
            'risk_status': pred.risk_status,
            'created_at': pred.created_at.isoformat() if pred.created_at else None,
        } if pred else None
    }), 200