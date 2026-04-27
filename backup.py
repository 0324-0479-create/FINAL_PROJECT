"""
Automatic Backup System for ATA
Handles database backups and logs backup status
"""

import os
import subprocess
from datetime import datetime
from models import db, BackupLog

# Backup configuration
BACKUP_DIR = os.path.join(os.path.dirname(__file__), 'backups')
DB_NAME = 'ata_system'
DB_USER = 'root'
DB_PASSWORD = ''  # No password for root in dev
DB_HOST = 'localhost'

def ensure_backup_dir():
    """Create backup directory if it doesn't exist"""
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)
        print(f"Created backup directory: {BACKUP_DIR}")

def perform_backup():
    """
    Perform a database backup and log the result
    This runs in the background automatically
    """
    try:
        ensure_backup_dir()
        
        # Generate backup filename with timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_filename = f'ata_backup_{timestamp}.sql'
        backup_path = os.path.join(BACKUP_DIR, backup_filename)
        
        # Use mysqldump to backup the database
        # For Windows, we assume mysqldump is in PATH
        dump_cmd = [
            'mysqldump',
            f'-u{DB_USER}',
            f'-h{DB_HOST}',
            '--single-transaction',
            '--quick',
            '--lock-tables=false',
            DB_NAME
        ]
        
        # If password is set, add it
        if DB_PASSWORD:
            dump_cmd.insert(1, f'-p{DB_PASSWORD}')
        
        # Execute mysqldump and write to file
        with open(backup_path, 'w', encoding='utf-8') as backup_file:
            result = subprocess.run(
                dump_cmd,
                stdout=backup_file,
                stderr=subprocess.PIPE,
                text=True,
                timeout=300  # 5 minute timeout
            )
        
        if result.returncode == 0:
            file_size = os.path.getsize(backup_path)
            log_backup_success(backup_filename, file_size)
            print(f"✓ Backup successful: {backup_filename} ({file_size} bytes)")
            return True
        else:
            error_msg = result.stderr if result.stderr else "Unknown error"
            log_backup_failure(error_msg)
            print(f"✗ Backup failed: {error_msg}")
            return False
            
    except FileNotFoundError:
        error_msg = "mysqldump not found. Make sure MySQL is installed and in PATH."
        log_backup_failure(error_msg)
        print(f"✗ Backup error: {error_msg}")
        return False
    except subprocess.TimeoutExpired:
        error_msg = "Backup timed out after 5 minutes"
        log_backup_failure(error_msg)
        print(f"✗ Backup error: {error_msg}")
        return False
    except Exception as e:
        error_msg = str(e)
        log_backup_failure(error_msg)
        print(f"✗ Backup error: {error_msg}")
        return False

def log_backup_success(filename, file_size):
    """Log successful backup to database"""
    try:
        backup_log = BackupLog(
            backup_time=datetime.now(),
            status='Success',
            backup_file=f"{filename} ({file_size} bytes)"
        )
        db.session.add(backup_log)
        db.session.commit()
    except Exception as e:
        print(f"Failed to log backup success: {e}")

def log_backup_failure(error_message):
    """Log failed backup to database"""
    try:
        backup_log = BackupLog(
            backup_time=datetime.now(),
            status='Failed',
            error_message=error_message
        )
        db.session.add(backup_log)
        db.session.commit()
    except Exception as e:
        print(f"Failed to log backup failure: {e}")

def get_latest_backup():
    """Get the most recent backup log"""
    try:
        latest = BackupLog.query.order_by(BackupLog.backup_time.desc()).first()
        return latest
    except Exception as e:
        print(f"Error retrieving backup logs: {e}")
        return None

def cleanup_old_backups(days=7):
    """
    Clean up backup files older than specified days
    Keeps the database log for history
    """
    try:
        ensure_backup_dir()
        from datetime import timedelta
        
        cutoff_time = datetime.now() - timedelta(days=days)
        deleted_count = 0
        
        for filename in os.listdir(BACKUP_DIR):
            filepath = os.path.join(BACKUP_DIR, filename)
            if os.path.isfile(filepath):
                file_time = datetime.fromtimestamp(os.path.getmtime(filepath))
                if file_time < cutoff_time:
                    os.remove(filepath)
                    deleted_count += 1
                    print(f"Deleted old backup: {filename}")
        
        if deleted_count > 0:
            print(f"Cleanup complete: Removed {deleted_count} old backup files")
    except Exception as e:
        print(f"Error during backup cleanup: {e}")
