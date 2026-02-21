from flask import Blueprint, render_template, redirect, url_for, request, flash, send_file
from flask_login import login_required, current_user
from models import db, Doctor, DoctorSchedule, Appointment, Token, Notification
from datetime import date, time, datetime, timedelta
import qrcode
import io
import uuid

patient_bp = Blueprint('patient', __name__)


def patient_required(f):
    """Decorator to ensure only patients can access."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'patient':
            flash('Access denied. Patient account required.', 'error')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@patient_bp.route('/dashboard')
@login_required
@patient_required
def dashboard():
    today = date.today()
    upcoming = Appointment.query.filter(
        Appointment.patient_id == current_user.id,
        Appointment.appointment_date >= today,
        Appointment.status.in_(['scheduled', 'confirmed'])
    ).order_by(Appointment.appointment_date, Appointment.appointment_time).all()

    past = Appointment.query.filter(
        Appointment.patient_id == current_user.id,
        Appointment.status.in_(['completed', 'cancelled', 'no_show'])
    ).order_by(Appointment.appointment_date.desc()).limit(10).all()

    # Get active token for today
    active_token = None
    for appt in upcoming:
        if appt.appointment_date == today and appt.token:
            if appt.token.status in ['waiting', 'in_progress']:
                active_token = appt.token
                break

    return render_template('patient/dashboard.html',
                           upcoming=upcoming, past=past, active_token=active_token)


@patient_bp.route('/doctors')
@login_required
@patient_required
def doctors():
    specialty = request.args.get('specialty', '')
    search = request.args.get('search', '')

    query = Doctor.query
    if specialty:
        query = query.filter(Doctor.specialty == specialty)
    if search:
        query = query.join(Doctor.user).filter(
            db.or_(
                Doctor.user.has(full_name=search),
                Doctor.specialty.ilike(f'%{search}%'),
                Doctor.department.ilike(f'%{search}%')
            )
        )

    doctors_list = query.all()
    specialties = db.session.query(Doctor.specialty).distinct().all()
    specialties = [s[0] for s in specialties]

    return render_template('patient/doctors.html',
                           doctors=doctors_list, specialties=specialties,
                           selected_specialty=specialty, search=search)


@patient_bp.route('/book/<int:doctor_id>', methods=['GET', 'POST'])
@login_required
@patient_required
def book(doctor_id):
    doctor = Doctor.query.get_or_404(doctor_id)
    today = date.today()

    if request.method == 'POST':
        appt_date_str = request.form.get('appointment_date')
        appt_time_str = request.form.get('appointment_time')
        reason = request.form.get('reason', '')

        try:
            appt_date = datetime.strptime(appt_date_str, '%Y-%m-%d').date()
            appt_time = datetime.strptime(appt_time_str, '%H:%M').time()
        except (ValueError, TypeError):
            flash('Invalid date or time selected.', 'error')
            return redirect(url_for('patient.book', doctor_id=doctor_id))

        if appt_date < today:
            flash('Cannot book appointments in the past.', 'error')
            return redirect(url_for('patient.book', doctor_id=doctor_id))

        # Check if slot is already taken
        existing = Appointment.query.filter_by(
            doctor_id=doctor_id, appointment_date=appt_date,
            appointment_time=appt_time
        ).filter(Appointment.status.in_(['scheduled', 'confirmed'])).first()

        if existing:
            flash('This time slot is already booked. Please select another.', 'error')
            return redirect(url_for('patient.book', doctor_id=doctor_id))

        # Create appointment
        appt = Appointment(
            patient_id=current_user.id, doctor_id=doctor_id,
            appointment_date=appt_date, appointment_time=appt_time,
            status='confirmed', reason=reason
        )
        db.session.add(appt)
        db.session.flush()

        # Generate token
        day_count = Appointment.query.filter_by(
            doctor_id=doctor_id, appointment_date=appt_date
        ).count()
        token = Token(
            appointment_id=appt.id,
            token_number=f'T{appt_date.strftime("%y%m%d")}-{str(day_count).zfill(3)}',
            queue_position=day_count, status='waiting'
        )
        db.session.add(token)

        # Log notification
        notif = Notification(
            appointment_id=appt.id, notification_type='email',
            recipient=current_user.email,
            message=f'Appointment confirmed with {doctor.user.full_name} on {appt_date} at {appt_time.strftime("%I:%M %p")}. Token: {token.token_number}'
        )
        db.session.add(notif)

        db.session.commit()
        flash(f'Appointment booked! Your token number is {token.token_number}', 'success')
        return redirect(url_for('patient.token_view', token_id=token.id))

    # Get available slots for the next 7 days
    available_dates = []
    for i in range(7):
        d = today + timedelta(days=i)
        day_of_week = d.weekday()
        # Convert Python weekday (Mon=0) to our format (Sun=0)
        our_day = (day_of_week + 1) % 7
        schedule = DoctorSchedule.query.filter_by(
            doctor_id=doctor.id, day_of_week=our_day, is_active=True
        ).first()
        if schedule:
            slots = []
            current_time = datetime.combine(d, schedule.start_time)
            end = datetime.combine(d, schedule.end_time)
            while current_time < end:
                t = current_time.time()
                # Check if slot is taken
                taken = Appointment.query.filter_by(
                    doctor_id=doctor_id, appointment_date=d, appointment_time=t
                ).filter(Appointment.status.in_(['scheduled', 'confirmed'])).first()
                slots.append({'time': t, 'available': not taken})
                current_time += timedelta(minutes=schedule.slot_duration)
            available_dates.append({'date': d, 'slots': slots, 'schedule': schedule})

    return render_template('patient/book.html', doctor=doctor,
                           available_dates=available_dates, today=today)


@patient_bp.route('/token/<int:token_id>')
@login_required
@patient_required
def token_view(token_id):
    token = Token.query.get_or_404(token_id)
    if token.appointment.patient_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('patient.dashboard'))
    return render_template('patient/token.html', token=token)


@patient_bp.route('/token/<int:token_id>/qr')
@login_required
def token_qr(token_id):
    token = Token.query.get_or_404(token_id)
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(f'TOKEN:{token.token_uuid}|{token.token_number}')
    qr.make(fit=True)
    img = qr.make_image(fill_color='#1a1a2e', back_color='white')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return send_file(buf, mimetype='image/png')


@patient_bp.route('/queue-status')
@login_required
@patient_required
def queue_status():
    today = date.today()
    my_tokens = Token.query.join(Appointment).filter(
        Appointment.patient_id == current_user.id,
        Appointment.appointment_date == today,
        Token.status.in_(['waiting', 'in_progress'])
    ).all()

    return render_template('patient/queue_status.html', tokens=my_tokens)


@patient_bp.route('/appointments')
@login_required
@patient_required
def appointments():
    all_appointments = Appointment.query.filter_by(
        patient_id=current_user.id
    ).order_by(Appointment.appointment_date.desc()).all()
    return render_template('patient/appointments.html', appointments=all_appointments)
