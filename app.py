from flask import Flask, render_template, redirect, url_for, flash
from flask_login import LoginManager, current_user
from models import db, User
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'hospital-queue-management-secret-key-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hospital.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message_category = 'info'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Register blueprints
from routes.auth import auth_bp
from routes.patient import patient_bp
from routes.admin import admin_bp
from routes.doctor import doctor_bp
from routes.display import display_bp

app.register_blueprint(auth_bp)
app.register_blueprint(patient_bp, url_prefix='/patient')
app.register_blueprint(admin_bp, url_prefix='/admin')
app.register_blueprint(doctor_bp, url_prefix='/doctor')
app.register_blueprint(display_bp, url_prefix='/display')


@app.route('/')
def index():
    from models import Doctor
    doctors = Doctor.query.limit(6).all()
    return render_template('index.html', doctors=doctors)


@app.route('/dashboard')
def dashboard():
    if not current_user.is_authenticated:
        return redirect(url_for('auth.login'))
    if current_user.role == 'admin':
        return redirect(url_for('admin.dashboard'))
    elif current_user.role == 'doctor':
        return redirect(url_for('doctor.dashboard'))
    else:
        return redirect(url_for('patient.dashboard'))


with app.app_context():
    db.create_all()


if __name__ == '__main__':
    app.run(debug=True, port=5000)
