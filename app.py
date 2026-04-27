# app.py
from flask import Flask, render_template, redirect, url_for, request, flash, session
import pymysql
from models import db, User, Attendance, BackupLog
from datetime import date, datetime, timedelta
from sqlalchemy import text
from apscheduler.schedulers.background import BackgroundScheduler
from backup import perform_backup, get_latest_backup
from performance_evaluation import AttendanceMetrics
import atexit

pymysql.install_as_MySQLdb()

import os
current_dir = os.path.dirname(os.path.abspath(__file__))
template_dir = os.path.join(current_dir, 'templates')

app = Flask(__name__, template_folder=template_dir)
app.secret_key = 'ata_final_project_key_2026'

# Database Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql://root@localhost/ata_system'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Initialize Background Scheduler for automatic backups
scheduler = BackgroundScheduler()

def start_scheduler():
    """Start the background scheduler if not already running"""
    if not scheduler.running:
        # Run backup every 6 hours (at 00:00, 06:00, 12:00, 18:00)
        scheduler.add_job(
            func=perform_backup,
            trigger="cron",
            hour="0,6,12,18",
            minute=0,
            id='backup_job',
            name='Automatic Database Backup',
            replace_existing=True
        )
        scheduler.start()
        print("✓ Backup scheduler started - Running backups every 6 hours")

def shutdown_scheduler():
    """Shutdown scheduler gracefully"""
    if scheduler.running:
        scheduler.shutdown()
        print("✓ Backup scheduler shutdown")

# Register shutdown function
atexit.register(shutdown_scheduler)

# Start scheduler when app starts
with app.app_context():
    start_scheduler()

# Helper to get the logged-in user object
def get_current_user():
    if 'user_id' not in session:
        return None
    return User.query.get(session['user_id'])

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('identifier')
        password = request.form.get('password')
        try:
            user = User.query.filter((User.email == identifier) | (User.username == identifier)).first()
            if user and user.check_password(password):
                session['user_id'] = user.id
                session['role'] = user.role
                
                # Redirect based on role
                if user.role == 'admin':
                    return redirect(url_for('admin_dashboard'))
                else:
                    return redirect(url_for('employee_dashboard'))
                    
            flash('Invalid credentials.', 'error')
        except Exception as e:
            flash('Database connection error.', 'error')
            print(f"Error: {e}")
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        email = request.form.get('email')
        password = request.form.get('password')
        username = (first_name.lower() + last_name.lower()).replace(' ', '') if first_name and last_name else email.split('@')[0]
        new_user = User(username=username, email=email, password=password, first_name=first_name, last_name=last_name, role='employee')
        try:
            db.session.add(new_user)
            db.session.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash('Registration failed. Email or Username might already exist.', 'error')
    return render_template('register.html')

# --- ADMIN ROUTES ---

@app.route('/admin/dashboard')
def admin_dashboard():
    user = get_current_user()
    if not user or user.role != 'admin':
        return redirect(url_for('login'))
    
    # Get actual employee count (only employees, not admins)
    total_employees = User.query.filter_by(role='employee').count()
    
    # Get today's attendance records
    today = date.today()
    today_records = Attendance.query.filter_by(record_date=today).all()
    
    # Calculate stats based on actual records
    present = len([r for r in today_records if r.time_in])
    late = len([r for r in today_records if r.status == 'LATE'])
    absent = total_employees - present
    
    # Get latest backup information
    latest_backup = get_latest_backup()
    backup_info = {}
    if latest_backup:
        backup_info = {
            'last_backup': latest_backup.backup_time.strftime('%B %d, %Y – %I:%M %p'),
            'status': latest_backup.status,
            'file': latest_backup.backup_file
        }
    else:
        backup_info = {
            'last_backup': 'Never',
            'status': 'Pending',
            'file': None
        }
    
    stats = {
        'total_employees': total_employees, 
        'present': present, 
        'late': late, 
        'absent': absent,
        'today_records': today_records,
        'backup_info': backup_info
    }
    return render_template('admin_dash.html', stats=stats)

@app.route('/admin/employees')
def admin_employees():
    user = get_current_user()
    if not user or user.role != 'admin':
        return redirect(url_for('login'))
    all_employees = User.query.order_by(User.id.desc()).all()
    return render_template('admin_employees.html', employees=all_employees)

@app.route('/admin/employee/add', methods=['GET', 'POST'])
def add_employee():
    user = get_current_user()
    if not user or user.role != 'admin':
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'employee')
        username = (first_name.lower() + last_name.lower()).replace(' ', '') if first_name and last_name else email.split('@')[0]
        
        try:
            new_user = User(username=username, email=email, password=password, first_name=first_name, last_name=last_name, role=role)
            db.session.add(new_user)
            db.session.commit()
            flash(f'Employee {first_name} {last_name} added successfully!', 'success')
            return redirect(url_for('admin_employees'))
        except Exception as e:
            db.session.rollback()
            flash('Error adding employee. Email may already exist.', 'error')
    
    return render_template('admin_employees.html', employees=User.query.order_by(User.id.desc()).all(), action='add')

@app.route('/admin/employee/edit/<int:emp_id>', methods=['GET', 'POST'])
def edit_employee(emp_id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return redirect(url_for('login'))
    
    employee = User.query.get(emp_id)
    if not employee:
        flash('Employee not found.', 'error')
        return redirect(url_for('admin_employees'))
    
    if request.method == 'POST':
        employee.first_name = request.form.get('first_name')
        employee.last_name = request.form.get('last_name')
        employee.email = request.form.get('email')
        employee.role = request.form.get('role', 'employee')
        
        try:
            db.session.commit()
            flash(f'Employee {employee.first_name} {employee.last_name} updated successfully!', 'success')
            return redirect(url_for('admin_employees'))
        except Exception as e:
            db.session.rollback()
            flash('Error updating employee.', 'error')
    
    return render_template('admin_employees.html', employees=User.query.order_by(User.id.desc()).all(), action='edit', edit_employee=employee)

@app.route('/admin/employee/delete/<int:emp_id>', methods=['POST'])
def delete_employee(emp_id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return redirect(url_for('login'))
    
    employee = User.query.get(emp_id)
    if not employee:
        flash('Employee not found.', 'error')
        return redirect(url_for('admin_employees'))
    
    try:
        db.session.delete(employee)
        db.session.commit()
        flash(f'Employee {employee.first_name} {employee.last_name} deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error deleting employee.', 'error')
    
    return redirect(url_for('admin_employees'))

@app.route('/admin/attendance')
def admin_attendance():
    user = get_current_user()
    if not user or user.role != 'admin':
        return redirect(url_for('login'))
    selected_date_str = request.args.get('date')
    if selected_date_str:
        try:
            display_date = datetime.strptime(selected_date_str, '%Y-%m-%d').date()
        except ValueError:
            display_date = date.today()
    else:
        display_date = date.today()

    records = Attendance.query.filter_by(record_date=display_date).all() 
    return render_template('admin_attendance.html', 
                           records=records, 
                           table_title=display_date.strftime('%b %d, %Y'),
                           current_input_date=display_date.strftime('%Y-%m-%d'))

@app.route('/admin/performance-evaluation')
def admin_performance_evaluation():
    user = get_current_user()
    if not user or user.role != 'admin':
        return redirect(url_for('login'))
    
    # Generate monthly performance report
    report = AttendanceMetrics.generate_monthly_report()
    
    return render_template('admin_performance_eval.html', report=report)

# --- EMPLOYEE ROUTES ---

@app.route('/employee/dashboard')
def employee_dashboard():
    user = get_current_user()
    if not user:
        return redirect(url_for('login'))

    # Get work day start time from settings
    result = db.session.execute(text("SELECT setting_value FROM system_settings WHERE setting_key = 'work_day_start'")).first()
    start_str = result[0] if result else "09:00"
    window_start = start_str
    
    today = date.today()
    date_data = {'weekday': today.strftime('%A'), 'month_day': today.strftime('%B %d')}
    
    # Get today's record if it exists
    today_rec = Attendance.query.filter_by(user_id=user.id, record_date=today).first()
    
    today_info = {
        'time_in': today_rec.time_in.strftime('%H:%M') if today_rec and today_rec.time_in else '--:--',
        'time_out': today_rec.time_out.strftime('%H:%M') if today_rec and today_rec.time_out else '--:--',
        'status': today_rec.status if today_rec else 'PENDING',
        'can_time_in': not today_rec or not today_rec.time_in,
        'can_time_out': today_rec and today_rec.time_in and not today_rec.time_out
    }
    
    # Days Present = Only ON-TIME records (not LATE)
    # Times Late = Records marked as LATE
    metrics = {
        'days_present': Attendance.query.filter_by(user_id=user.id, status='ON-TIME').count(),
        'times_late': Attendance.query.filter_by(user_id=user.id, status='LATE').count(),
        'recent_history': Attendance.query.filter_by(user_id=user.id).order_by(Attendance.id.desc()).limit(5).all()
    }
    
    return render_template('employee_dash.html', user=user, date_data=date_data, today_info=today_info, metrics=metrics, window_start=window_start)

@app.route('/employee/attendance')
def employee_attendance():
    user = get_current_user()
    if not user or user.role != 'employee':
        flash('Unauthorized access.', 'error')
        return redirect(url_for('login'))

    attendance_records = Attendance.query.filter_by(user_id=user.id).order_by(Attendance.record_date.desc()).all() 
    return render_template('employee_attendance.html', user=user, attendance_records=attendance_records)

@app.route('/employee/time-in', methods=['POST'])
def time_in():
    user = get_current_user()
    if not user: return redirect(url_for('login'))
    
    today = date.today()
    
    # Check if employee already clocked in today
    existing_record = Attendance.query.filter_by(user_id=user.id, record_date=today).first()
    if existing_record and existing_record.time_in:
        flash('You have already clocked in today!', 'error')
        return redirect(url_for('employee_dashboard'))
    
    # Logic to determine status based on Work Day Start settings with 15-minute grace period
    result = db.session.execute(text("SELECT setting_value FROM system_settings WHERE setting_key = 'work_day_start'")).first()
    start_str = result[0] if result else "09:00"
    work_start = datetime.strptime(start_str, "%H:%M").time()
    grace_period = timedelta(minutes=15)
    grace_end_datetime = datetime.combine(today, work_start) + grace_period
    grace_end_time = grace_end_datetime.time()
    
    now = datetime.now().time()
    # ON-TIME if within grace period (work_start to work_start + 15 minutes)
    status = "ON-TIME" if now <= grace_end_time else "LATE"

    if existing_record:
        # Update existing record with time_in
        existing_record.time_in = datetime.now().time()
        existing_record.status = status
    else:
        # Create new record
        existing_record = Attendance(user_id=user.id, record_date=today, time_in=datetime.now().time(), status=status)
        db.session.add(existing_record)
    
    db.session.commit()
    
    flash(f'Timed in successfully! Status: {status}', 'success')
    return redirect(url_for('employee_dashboard'))

@app.route('/employee/time-out', methods=['POST'])
def time_out():
    user = get_current_user()
    if not user: return redirect(url_for('login'))
    
    today = date.today()
    record = Attendance.query.filter_by(user_id=user.id, record_date=today).first()
    
    if not record:
        flash('You need to clock in first!', 'error')
        return redirect(url_for('employee_dashboard'))
    
    if not record.time_in:
        flash('You need to clock in first!', 'error')
        return redirect(url_for('employee_dashboard'))
    
    if record.time_out:
        flash('You have already clocked out today!', 'error')
        return redirect(url_for('employee_dashboard'))
    
    record.time_out = datetime.now().time()
    db.session.commit()
    flash('Timed out successfully!', 'success')
    return redirect(url_for('employee_dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

@app.route('/about')
def about():
    user = get_current_user()
    if not user:
        return redirect(url_for('login'))
    
    about_data = {
        'project': {
            'name': 'Advanced Technology Agency (ATA) Employee Attendance Tracking System',
            'description': 'A comprehensive attendance management system designed to streamline employee time tracking, performance evaluation, and automated backup management. Built with modern web technologies and advanced analytics.',
            'version': '1.0.0',
            'year': 2026
        },
        'features': [
            'Real-time employee attendance tracking',
            'Grace period implementation for punctuality',
            'Monthly performance evaluation and analytics',
            'Automatic database backup system',
            'Role-based access control (Admin/Employee)',
            'Comprehensive attendance reports'
        ],
        'developers': [
            {
                'name': 'Ada Lovelace',
                'role': 'Lead Developer',
                'expertise': 'Full-Stack Development, Database Design'
            },
            {
                'name': 'Grace Hopper',
                'role': 'Backend Developer',
                'expertise': 'API Development, System Architecture'
            },
            {
                'name': 'Margaret Hamilton',
                'role': 'Frontend Developer',
                'expertise': 'UI/UX Design, Client-Side Development'
            }
        ],
        'contact': {
            'email': 'support@ata.agency',
            'phone': '+1 (555) 123-4567',
            'address': '123 Technology Way, San Francisco, CA 94102',
            'website': 'https://www.ata-agency.org'
        },
        'technologies': [
            'Python & Flask',
            'MySQL Database',
            'SQLAlchemy ORM',
            'APScheduler',
            'HTML5 & CSS3',
            'JavaScript'
        ]
    }
    
    return render_template('about.html', data=about_data, user=user)

# --- SETTINGS ROUTES ---

@app.route('/admin/settings')
def admin_settings():
    user = get_current_user()
    if not user or user.role != 'admin':
        return redirect(url_for('login'))
    try:
        result = db.session.execute(text("SELECT setting_key, setting_value FROM system_settings"))
        current_settings = {row[0]: row[1] for row in result}
        if not current_settings:
            current_settings = {'work_day_start': '09:00', 'work_day_end': '17:00'}
    except Exception as e:
        current_settings = {'work_day_start': '09:00', 'work_day_end': '17:00'}
    return render_template('admin_settings.html', current_settings=current_settings)

@app.route('/admin/settings/save', methods=['POST'])
def save_settings():
    user = get_current_user()
    if not user or user.role != 'admin':
        return redirect(url_for('login'))
    start_time = request.form.get('work_day_start')
    end_time = request.form.get('work_day_end')
    try:
        db.session.execute(text("UPDATE system_settings SET setting_value = :val WHERE setting_key = 'work_day_start'"), {'val': start_time})
        db.session.execute(text("UPDATE system_settings SET setting_value = :val WHERE setting_key = 'work_day_end'"), {'val': end_time})
        db.session.commit()
        flash('Settings updated successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to save settings.', 'error')
    return redirect(url_for('admin_settings'))

if __name__ == '__main__':
    with app.app_context():
        try:
            db.create_all()
            admin_exists = User.query.filter_by(role='admin').first()
            if not admin_exists:
                new_admin = User(username='admin', email='admin@ata-agency.com', password='Admin123!', first_name='ATA', last_name='Admin', role='admin')
                db.session.add(new_admin)
                db.session.commit()
        except Exception as e:
            print(f"Database Error: {e}")

    app.run(debug=True, port=5000)