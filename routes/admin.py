from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from models import db, User, Doctor, DoctorSchedule, Appointment, Token, Notification
from werkzeug.security import generate_password_hash
from datetime import date, time, datetime, timedelta

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Access denied. Admin account required.', 'error')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    today = date.today()
    total_appointments_today = Appointment.query.filter_by(appointment_date=today).count()
    total_doctors = Doctor.query.count()
    total_patients = User.query.filter_by(role='patient').count()
    waiting_tokens = Token.query.join(Appointment).filter(
        Appointment.appointment_date == today,
        Token.status == 'waiting'
    ).count()
    in_progress = Token.query.join(Appointment).filter(
        Appointment.appointment_date == today,
        Token.status == 'in_progress'
    ).count()
    completed_today = Token.query.join(Appointment).filter(
        Appointment.appointment_date == today,
        Token.status == 'completed'
    ).count()

    recent_appointments = Appointment.query.filter_by(
        appointment_date=today
    ).order_by(Appointment.appointment_time).limit(10).all()

    return render_template('admin/dashboard.html',
                           total_appointments=total_appointments_today,
                           total_doctors=total_doctors,
                           total_patients=total_patients,
                           waiting=waiting_tokens,
                           in_progress=in_progress,
                           completed=completed_today,
                           recent=recent_appointments,
                           today=today)


@admin_bp.route('/queue')
@login_required
@admin_required
def queue():
    today = date.today()
    doctor_id = request.args.get('doctor_id', type=int)

    query = Token.query.join(Appointment).filter(Appointment.appointment_date == today)
    if doctor_id:
        query = query.filter(Appointment.doctor_id == doctor_id)

    waiting = query.filter(Token.status == 'waiting').order_by(Token.queue_position).all()
    in_progress_token = query.filter(Token.status == 'in_progress').first()
    completed = query.filter(Token.status == 'completed').order_by(Token.completed_at.desc()).all()

    doctors = Doctor.query.all()

    return render_template('admin/queue.html',
                           waiting=waiting, current=in_progress_token,
                           completed=completed, doctors=doctors,
                           selected_doctor=doctor_id)


@admin_bp.route('/queue/call-next', methods=['POST'])
@login_required
@admin_required
def call_next():
    doctor_id = request.form.get('doctor_id', type=int)
    today = date.today()

    # Complete current in-progress token for this doctor
    if doctor_id:
        current = Token.query.join(Appointment).filter(
            Appointment.appointment_date == today,
            Appointment.doctor_id == doctor_id,
            Token.status == 'in_progress'
        ).first()
    else:
        current = Token.query.join(Appointment).filter(
            Appointment.appointment_date == today,
            Token.status == 'in_progress'
        ).first()

    if current:
        current.status = 'completed'
        current.completed_at = datetime.utcnow()
        current.appointment.status = 'completed'

    # Get next waiting token
    if doctor_id:
        next_token = Token.query.join(Appointment).filter(
            Appointment.appointment_date == today,
            Appointment.doctor_id == doctor_id,
            Token.status == 'waiting'
        ).order_by(Token.queue_position).first()
    else:
        next_token = Token.query.join(Appointment).filter(
            Appointment.appointment_date == today,
            Token.status == 'waiting'
        ).order_by(Token.queue_position).first()

    if next_token:
        next_token.status = 'in_progress'
        next_token.called_at = datetime.utcnow()
        flash(f'Token {next_token.token_number} called!', 'success')
    else:
        flash('No more patients in the queue.', 'info')

    db.session.commit()
    return redirect(url_for('admin.queue', doctor_id=doctor_id))


@admin_bp.route('/queue/skip/<int:token_id>', methods=['POST'])
@login_required
@admin_required
def skip_token(token_id):
    token = Token.query.get_or_404(token_id)
    token.status = 'no_show'
    token.appointment.status = 'no_show'
    db.session.commit()
    flash(f'Token {token.token_number} marked as no-show.', 'warning')
    return redirect(url_for('admin.queue'))


@admin_bp.route('/walkin', methods=['GET', 'POST'])
@login_required
@admin_required
def walkin():
    if request.method == 'POST':
        patient_name = request.form.get('patient_name', '').strip()
        patient_phone = request.form.get('patient_phone', '').strip()
        doctor_id = request.form.get('doctor_id', type=int)
        reason = request.form.get('reason', '')

        if not patient_name or not doctor_id:
            flash('Patient name and doctor are required.', 'error')
            return redirect(url_for('admin.walkin'))

        # Create or find walk-in patient user
        walkin_user = User.query.filter_by(phone=patient_phone).first() if patient_phone else None
        if not walkin_user:
            username = f'walkin_{datetime.now().strftime("%Y%m%d%H%M%S")}'
            walkin_user = User(
                username=username,
                email=f'{username}@walkin.hospital.com',
                password_hash=generate_password_hash('walkin123'),
                full_name=patient_name,
                phone=patient_phone or '',
                role='patient'
            )
            db.session.add(walkin_user)
            db.session.flush()

        today = date.today()
        now = datetime.now().time()

        appt = Appointment(
            patient_id=walkin_user.id, doctor_id=doctor_id,
            appointment_date=today, appointment_time=now,
            status='confirmed', reason=reason, is_walkin=True
        )
        db.session.add(appt)
        db.session.flush()

        day_count = Appointment.query.filter_by(
            doctor_id=doctor_id, appointment_date=today
        ).count()
        token = Token(
            appointment_id=appt.id,
            token_number=f'W{today.strftime("%y%m%d")}-{str(day_count).zfill(3)}',
            queue_position=day_count, status='waiting'
        )
        db.session.add(token)
        db.session.commit()

        flash(f'Walk-in registered! Token: {token.token_number}', 'success')
        return redirect(url_for('admin.queue'))

    doctors = Doctor.query.all()
    return render_template('admin/walkin.html', doctors=doctors)


@admin_bp.route('/doctors')
@login_required
@admin_required
def doctors():
    all_doctors = Doctor.query.all()
    return render_template('admin/doctors.html', doctors=all_doctors)


@admin_bp.route('/doctors/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_doctor():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        full_name = request.form.get('full_name', '').strip()
        phone = request.form.get('phone', '').strip()
        specialty = request.form.get('specialty', '').strip()
        department = request.form.get('department', '').strip()
        qualification = request.form.get('qualification', '').strip()
        bio = request.form.get('bio', '').strip()
        fee = request.form.get('consultation_fee', type=float, default=500.0)

        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return redirect(url_for('admin.add_doctor'))

        user = User(
            username=username, email=email,
            password_hash=generate_password_hash('doctor123'),
            full_name=full_name, phone=phone, role='doctor'
        )
        db.session.add(user)
        db.session.flush()

        colors = ['#6C63FF', '#FF6B6B', '#4ECDC4', '#FF8C42', '#A78BFA', '#F472B6']
        import random
        doctor = Doctor(
            user_id=user.id, specialty=specialty, department=department,
            qualification=qualification, bio=bio,
            consultation_fee=fee, avatar_color=random.choice(colors)
        )
        db.session.add(doctor)
        db.session.commit()

        flash(f'Dr. {full_name} added successfully! Default password: doctor123', 'success')
        return redirect(url_for('admin.doctors'))

    return render_template('admin/add_doctor.html')
