"""Seed the database with demo data."""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from app import app, db
from models import User, Doctor, DoctorSchedule, Appointment, Token
from werkzeug.security import generate_password_hash
from datetime import date, time, datetime, timedelta
import random


def seed():
    with app.app_context():
        # Clear existing data
        db.drop_all()
        db.create_all()

        # --- Admin User ---
        admin = User(
            username='admin',
            email='admin@hospital.com',
            password_hash=generate_password_hash('admin123'),
            full_name='Hospital Admin',
            phone='9800000001',
            role='admin'
        )
        db.session.add(admin)

        # --- Doctor Users & Profiles ---
        doctors_data = [
            {
                'username': 'dr.sharma', 'email': 'sharma@hospital.com',
                'full_name': 'Dr. Ramesh Sharma', 'phone': '9800000010',
                'specialty': 'General Medicine', 'department': 'Medicine',
                'qualification': 'MBBS, MD', 'bio': 'Experienced general physician with 15 years of practice.',
                'fee': 500, 'color': '#6C63FF'
            },
            {
                'username': 'dr.thapa', 'email': 'thapa@hospital.com',
                'full_name': 'Dr. Sita Thapa', 'phone': '9800000011',
                'specialty': 'Pediatrics', 'department': 'Pediatrics',
                'qualification': 'MBBS, DCH', 'bio': 'Child specialist dedicated to the health and well-being of children.',
                'fee': 600, 'color': '#FF6B6B'
            },
            {
                'username': 'dr.gurung', 'email': 'gurung@hospital.com',
                'full_name': 'Dr. Bikash Gurung', 'phone': '9800000012',
                'specialty': 'Orthopedics', 'department': 'Orthopedics',
                'qualification': 'MBBS, MS Ortho', 'bio': 'Specialist in bone and joint care with modern techniques.',
                'fee': 800, 'color': '#4ECDC4'
            },
            {
                'username': 'dr.rai', 'email': 'rai@hospital.com',
                'full_name': 'Dr. Anita Rai', 'phone': '9800000013',
                'specialty': 'Cardiology', 'department': 'Cardiology',
                'qualification': 'MBBS, DM Cardiology', 'bio': 'Heart specialist with expertise in modern cardiovascular treatments.',
                'fee': 1000, 'color': '#FF8C42'
            },
            {
                'username': 'dr.kc', 'email': 'kc@hospital.com',
                'full_name': 'Dr. Suresh KC', 'phone': '9800000014',
                'specialty': 'ENT', 'department': 'ENT',
                'qualification': 'MBBS, MS ENT', 'bio': 'Ear, Nose, and Throat specialist providing comprehensive care.',
                'fee': 600, 'color': '#A78BFA'
            },
            {
                'username': 'dr.poudel', 'email': 'poudel@hospital.com',
                'full_name': 'Dr. Maya Poudel', 'phone': '9800000015',
                'specialty': 'Dermatology', 'department': 'Dermatology',
                'qualification': 'MBBS, MD Dermatology', 'bio': 'Skin care specialist with expertise in cosmetic and clinical dermatology.',
                'fee': 700, 'color': '#F472B6'
            },
        ]

        for d in doctors_data:
            user = User(
                username=d['username'], email=d['email'],
                password_hash=generate_password_hash('doctor123'),
                full_name=d['full_name'], phone=d['phone'], role='doctor'
            )
            db.session.add(user)
            db.session.flush()

            doctor = Doctor(
                user_id=user.id, specialty=d['specialty'], department=d['department'],
                qualification=d['qualification'], bio=d['bio'],
                consultation_fee=d['fee'], avatar_color=d['color']
            )
            db.session.add(doctor)

            # Add schedules (Sun-Fri, Nepal work week)
            for day in range(0, 6):  # Sun(0) to Fri(5)
                schedule = DoctorSchedule(
                    doctor=doctor, day_of_week=day,
                    start_time=time(10, 0), end_time=time(16, 0),
                    slot_duration=15, is_active=True
                )
                db.session.add(schedule)

        # --- Patient Users ---
        patients_data = [
            {'username': 'patient1', 'email': 'patient1@example.com', 'full_name': 'Hari Bahadur', 'phone': '9841000001'},
            {'username': 'patient2', 'email': 'patient2@example.com', 'full_name': 'Sushma Adhikari', 'phone': '9841000002'},
            {'username': 'patient3', 'email': 'patient3@example.com', 'full_name': 'Ram Kumar Tamang', 'phone': '9841000003'},
        ]

        for p in patients_data:
            user = User(
                username=p['username'], email=p['email'],
                password_hash=generate_password_hash('patient123'),
                full_name=p['full_name'], phone=p['phone'], role='patient'
            )
            db.session.add(user)

        db.session.commit()

        # --- Create some appointments for today ---
        today = date.today()
        patients = User.query.filter_by(role='patient').all()
        doctors_list = Doctor.query.all()

        if patients and doctors_list:
            times_list = [time(10, 0), time(10, 15), time(10, 30)]
            for i, patient in enumerate(patients):
                doc = doctors_list[0]  # All with first doctor
                appt = Appointment(
                    patient_id=patient.id, doctor_id=doc.id,
                    appointment_date=today, appointment_time=times_list[i],
                    status='confirmed', reason='General checkup'
                )
                db.session.add(appt)
                db.session.flush()

                token = Token(
                    appointment_id=appt.id,
                    token_number=f'T{today.strftime("%y%m%d")}-{str(i+1).zfill(3)}',
                    queue_position=i + 1, status='waiting'
                )
                db.session.add(token)

        db.session.commit()
        print("✅ Database seeded successfully!")
        print("   Admin: admin / admin123")
        print("   Doctors: dr.sharma, dr.thapa, etc. / doctor123")
        print("   Patients: patient1, patient2, patient3 / patient123")


if __name__ == '__main__':
    seed()
