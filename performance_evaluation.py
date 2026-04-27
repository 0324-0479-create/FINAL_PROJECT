"""
Employee Attendance Performance Evaluation Module
Analyzes and evaluates employee attendance records for the current month
"""

from datetime import date, datetime, timedelta
from sqlalchemy import func, and_
from models import db, User, Attendance

class AttendanceMetrics:
    """Calculate attendance metrics for employees"""
    
    @staticmethod
    def get_current_month_dates():
        """Get first and last day of current month"""
        today = date.today()
        first_day = date(today.year, today.month, 1)
        
        # Last day of month
        if today.month == 12:
            last_day = date(today.year + 1, 1, 1) - timedelta(days=1)
        else:
            last_day = date(today.year, today.month + 1, 1) - timedelta(days=1)
        
        return first_day, last_day
    
    @staticmethod
    def count_work_days(start_date, end_date):
        """Count work days (Monday-Friday) in date range"""
        work_days = 0
        current = start_date
        while current <= end_date:
            # 0=Monday, 4=Friday
            if current.weekday() < 5:
                work_days += 1
            current += timedelta(days=1)
        return work_days
    
    @staticmethod
    def get_employee_monthly_metrics(user_id, month_start, month_end):
        """Calculate monthly metrics for a specific employee"""
        # Count total work days in month
        total_work_days = AttendanceMetrics.count_work_days(month_start, month_end)
        
        # Count on-time days
        on_time_count = Attendance.query.filter(
            and_(
                Attendance.user_id == user_id,
                Attendance.record_date >= month_start,
                Attendance.record_date <= month_end,
                Attendance.status == 'ON-TIME'
            )
        ).count()
        
        # Count late days
        late_count = Attendance.query.filter(
            and_(
                Attendance.user_id == user_id,
                Attendance.record_date >= month_start,
                Attendance.record_date <= month_end,
                Attendance.status == 'LATE'
            )
        ).count()
        
        # Count absent days
        attendance_days = on_time_count + late_count
        absent_count = total_work_days - attendance_days
        
        # Calculate attendance rate
        attendance_rate = (attendance_days / total_work_days * 100) if total_work_days > 0 else 0
        
        # Calculate punctuality rate (on-time / attended days)
        punctuality_rate = (on_time_count / attendance_days * 100) if attendance_days > 0 else 0
        
        # Performance score (weighted: attendance 60%, punctuality 40%)
        performance_score = (attendance_rate * 0.6) + (punctuality_rate * 0.4)
        
        return {
            'user_id': user_id,
            'total_work_days': total_work_days,
            'on_time_count': on_time_count,
            'late_count': late_count,
            'absent_count': absent_count,
            'attendance_days': attendance_days,
            'attendance_rate': round(attendance_rate, 2),
            'punctuality_rate': round(punctuality_rate, 2),
            'performance_score': round(performance_score, 2)
        }
    
    @staticmethod
    def get_all_employees_monthly_performance(month_start=None, month_end=None):
        """Get monthly performance metrics for all employees"""
        from datetime import timedelta
        
        if not month_start or not month_end:
            month_start, month_end = AttendanceMetrics.get_current_month_dates()
        
        # Get all employees (exclude admins)
        employees = User.query.filter_by(role='employee').all()
        
        performance_data = []
        
        for employee in employees:
            metrics = AttendanceMetrics.get_employee_monthly_metrics(
                employee.id, month_start, month_end
            )
            metrics['employee'] = employee
            metrics['name'] = f"{employee.first_name} {employee.last_name}"
            performance_data.append(metrics)
        
        return performance_data
    
    @staticmethod
    def identify_perfect_attendance(performance_data):
        """Identify employees with perfect attendance"""
        perfect_attendance = [
            emp for emp in performance_data
            if emp['absent_count'] == 0 and emp['late_count'] == 0 and emp['on_time_count'] > 0
        ]
        return sorted(perfect_attendance, key=lambda x: x['performance_score'], reverse=True)
    
    @staticmethod
    def get_top_performer(performance_data):
        """Get the top-performing employee for the month"""
        if not performance_data:
            return None
        
        return max(performance_data, key=lambda x: x['performance_score'])
    
    @staticmethod
    def generate_monthly_report(month_start=None, month_end=None):
        """Generate a comprehensive monthly performance report"""
        from datetime import timedelta
        
        if not month_start or not month_end:
            month_start, month_end = AttendanceMetrics.get_current_month_dates()
        
        all_performance = AttendanceMetrics.get_all_employees_monthly_performance(month_start, month_end)
        
        # Sort by performance score
        all_performance_sorted = sorted(all_performance, key=lambda x: x['performance_score'], reverse=True)
        
        # Get perfect attendance employees
        perfect_attendance = AttendanceMetrics.identify_perfect_attendance(all_performance)
        
        # Get top performer
        top_performer = AttendanceMetrics.get_top_performer(all_performance)
        
        # Calculate averages
        total_employees = len(all_performance)
        avg_attendance_rate = sum(e['attendance_rate'] for e in all_performance) / total_employees if total_employees > 0 else 0
        avg_punctuality_rate = sum(e['punctuality_rate'] for e in all_performance) / total_employees if total_employees > 0 else 0
        avg_performance_score = sum(e['performance_score'] for e in all_performance) / total_employees if total_employees > 0 else 0
        
        report = {
            'month': month_start.strftime('%B %Y'),
            'month_start': month_start,
            'month_end': month_end,
            'total_employees': total_employees,
            'top_performer': top_performer,
            'perfect_attendance_employees': perfect_attendance,
            'perfect_attendance_count': len(perfect_attendance),
            'all_employees_ranked': all_performance_sorted,
            'average_attendance_rate': round(avg_attendance_rate, 2),
            'average_punctuality_rate': round(avg_punctuality_rate, 2),
            'average_performance_score': round(avg_performance_score, 2),
            'generated_at': datetime.now()
        }
        
        return report
