from flask import Blueprint, render_template, request, jsonify
from models import db, Token, Appointment, Doctor
from datetime import date

display_bp = Blueprint('display', __name__)


@display_bp.route('/')
def queue_display():
    today = date.today()
    doctor_id = request.args.get('doctor_id', type=int)

    doctors = Doctor.query.all()

    query_base = Token.query.join(Appointment).filter(Appointment.appointment_date == today)
    if doctor_id:
        query_base = query_base.filter(Appointment.doctor_id == doctor_id)

    current_tokens = query_base.filter(Token.status == 'in_progress').all()
    waiting_tokens = query_base.filter(Token.status == 'waiting').order_by(Token.queue_position).limit(10).all()
    completed_count = query_base.filter(Token.status == 'completed').count()

    return render_template('display/queue_display.html',
                           current_tokens=current_tokens,
                           waiting_tokens=waiting_tokens,
                           completed_count=completed_count,
                           doctors=doctors,
                           selected_doctor=doctor_id)


@display_bp.route('/api/queue')
def queue_api():
    """JSON API for real-time queue updates."""
    today = date.today()
    doctor_id = request.args.get('doctor_id', type=int)

    query_base = Token.query.join(Appointment).filter(Appointment.appointment_date == today)
    if doctor_id:
        query_base = query_base.filter(Appointment.doctor_id == doctor_id)

    current = query_base.filter(Token.status == 'in_progress').all()
    waiting = query_base.filter(Token.status == 'waiting').order_by(Token.queue_position).limit(10).all()
    completed = query_base.filter(Token.status == 'completed').count()

    return jsonify({
        'current': [{
            'token_number': t.token_number,
            'patient_name': t.appointment.patient.full_name,
            'doctor_name': t.appointment.doctor.user.full_name,
            'department': t.appointment.doctor.department
        } for t in current],
        'waiting': [{
            'token_number': t.token_number,
            'position': t.queue_position,
            'doctor_name': t.appointment.doctor.user.full_name
        } for t in waiting],
        'completed_count': completed
    })
