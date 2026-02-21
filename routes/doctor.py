from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from models import db, Doctor, DoctorSchedule, Appointment, Token
from datetime import date, time, datetime

doctor_bp = Blueprint('doctor', __name__)


def doctor_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'doctor':
            flash('Access denied. Doctor account required.', 'error')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@doctor_bp.route('/dashboard')
@login_required
@doctor_required
def dashboard():
    today = date.today()
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    if not doctor:
        flash('Doctor profile not found.', 'error')
        return redirect(url_for('index'))

    today_appointments = Appointment.query.filter_by(
        doctor_id=doctor.id, appointment_date=today
    ).order_by(Appointment.appointment_time).all()

    current_token = Token.query.join(Appointment).filter(
        Appointment.doctor_id == doctor.id,
        Appointment.appointment_date == today,
        Token.status == 'in_progress'
    ).first()

    waiting_count = Token.query.join(Appointment).filter(
        Appointment.doctor_id == doctor.id,
        Appointment.appointment_date == today,
        Token.status == 'waiting'
    ).count()

    completed_count = Token.query.join(Appointment).filter(
        Appointment.doctor_id == doctor.id,
        Appointment.appointment_date == today,
        Token.status == 'completed'
    ).count()

    return render_template('doctor/dashboard.html',
                           doctor=doctor,
                           appointments=today_appointments,
                           current_token=current_token,
                           waiting=waiting_count,
                           completed=completed_count)


@doctor_bp.route('/complete/<int:token_id>', methods=['POST'])
@login_required
@doctor_required
def complete_patient(token_id):
    token = Token.query.get_or_404(token_id)
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()

    if token.appointment.doctor_id != doctor.id:
        flash('Access denied.', 'error')
        return redirect(url_for('doctor.dashboard'))

    notes = request.form.get('notes', '')
    token.status = 'completed'
    token.completed_at = datetime.utcnow()
    token.appointment.status = 'completed'
    token.appointment.notes = notes
    db.session.commit()

    flash(f'Patient {token.appointment.patient.full_name} consultation completed.', 'success')
    return redirect(url_for('doctor.dashboard'))


@doctor_bp.route('/call-next', methods=['POST'])
@login_required
@doctor_required
def call_next():
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    today = date.today()

    next_token = Token.query.join(Appointment).filter(
        Appointment.doctor_id == doctor.id,
        Appointment.appointment_date == today,
        Token.status == 'waiting'
    ).order_by(Token.queue_position).first()

    if next_token:
        next_token.status = 'in_progress'
        next_token.called_at = datetime.utcnow()
        db.session.commit()
        flash(f'Calling {next_token.appointment.patient.full_name} (Token: {next_token.token_number})', 'success')
    else:
        flash('No more patients waiting.', 'info')

    return redirect(url_for('doctor.dashboard'))


@doctor_bp.route('/schedule')
@login_required
@doctor_required
def schedule():
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    schedules = DoctorSchedule.query.filter_by(doctor_id=doctor.id).order_by(DoctorSchedule.day_of_week).all()
    return render_template('doctor/schedule.html', doctor=doctor, schedules=schedules)


@doctor_bp.route('/schedule/update', methods=['POST'])
@login_required
@doctor_required
def update_schedule():
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    schedule_id = request.form.get('schedule_id', type=int)

    schedule = DoctorSchedule.query.get_or_404(schedule_id)
    if schedule.doctor_id != doctor.id:
        flash('Access denied.', 'error')
        return redirect(url_for('doctor.schedule'))

    start = request.form.get('start_time')
    end = request.form.get('end_time')
    active = request.form.get('is_active') == 'on'

    if start:
        schedule.start_time = datetime.strptime(start, '%H:%M').time()
    if end:
        schedule.end_time = datetime.strptime(end, '%H:%M').time()
    schedule.is_active = active

    db.session.commit()
    flash('Schedule updated.', 'success')
    return redirect(url_for('doctor.schedule'))
