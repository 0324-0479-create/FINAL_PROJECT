# models.py
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date, datetime

# Define the db object here to avoid circular imports
db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(50))
    last_name = db.Column(db.String(50))
    role = db.Column(db.String(20), default='employee')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship to Attendance
    attendance_records = db.relationship('Attendance', backref='user', lazy=True, cascade='all, delete-orphan')

    def __init__(self, username, email, password, first_name, last_name, role='employee'):
        self.username = username
        self.email = email
        self.first_name = first_name
        self.last_name = last_name
        # Secure the password using hashing
        self.password = generate_password_hash(password, method='pbkdf2:sha256')
        self.role = role

    def check_password(self, password):
        # Compares hashed password with user input
        return check_password_hash(self.password, password)

# Add this to your models.py
class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    record_date = db.Column(db.Date, nullable=False, default=date.today)
    time_in = db.Column(db.Time)
    time_out = db.Column(db.Time)
    status = db.Column(db.String(20)) # ON-TIME, LATE, ABSENT, ANOMALY

class BackupLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    backup_time = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # 'Success' or 'Failed'
    backup_file = db.Column(db.String(255))
    error_message = db.Column(db.Text)
    
    def __repr__(self):
        return f'<BackupLog {self.backup_time} - {self.status}>'