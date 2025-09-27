# =============================================================================
# FILE: utils/file_handler.py
# =============================================================================
import os
from werkzeug.utils import secure_filename
from config import Config
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

def save_uploaded_file(file, upload_type, student_id):
    """Save uploaded file and return file path"""
    try:
        if file and allowed_file(file.filename):
            # Create secure filename
            filename = secure_filename(file.filename)
            
            # Create student-specific directory
            student_dir = os.path.join(Config.UPLOAD_FOLDER, str(student_id))
            os.makedirs(student_dir, exist_ok=True)
            
            # Add upload type prefix to filename
            filename = f"{upload_type}_{filename}"
            file_path = os.path.join(student_dir, filename)
            
            # Save file
            file.save(file_path)
            logger.info(f"File saved: {file_path}")
            
            return file_path
        
        return None
    
    except Exception as e:
        logger.error(f"Error saving file: {e}")
        return None

def delete_file(file_path):
    """Delete file from filesystem"""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"File deleted: {file_path}")
            return True
        return False
    
    except Exception as e:
        logger.error(f"Error deleting file: {e}")
        return False

def get_file_size(file_path):
    """Get file size in bytes"""
    try:
        return os.path.getsize(file_path)
    except Exception:
        return 0

def validate_file_size(file):
    """Validate file size before upload"""
    file.seek(0, 2)  # Seek to end of file
    size = file.tell()
    file.seek(0)  # Reset file pointer
    
    max_size = Config.MAX_CONTENT_LENGTH
    return size <= max_size
