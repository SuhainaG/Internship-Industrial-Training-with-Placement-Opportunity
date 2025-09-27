# =============================================================================
# FILE: auth.py (CORRECTED VERSION)
# =============================================================================
from flask import current_app, request, jsonify
from flask_login import UserMixin
import jwt
from datetime import datetime, timedelta
from functools import wraps
from models import Student

class UserSession(UserMixin):
    def __init__(self, student_data):
        self.id = str(student_data['_id'])
        self.email = student_data['email']
        self.first_name = student_data['first_name']
        self.last_name = student_data['last_name']
        self.is_active = student_data.get('is_active', True)

    def get_id(self):
        return self.id

def generate_jwt_token(student_data):
    """Generate JWT token for student"""
    payload = {
        'student_id': str(student_data['_id']),
        'email': student_data['email'],
        'exp': datetime.utcnow() + timedelta(seconds=current_app.config['JWT_ACCESS_TOKEN_EXPIRES'])
    }
    
    token = jwt.encode(
        payload,
        current_app.config['JWT_SECRET_KEY'],
        algorithm='HS256'
    )
    
    # Handle different PyJWT versions
    if isinstance(token, bytes):
        return token.decode('utf-8')
    return token

def verify_jwt_token(token):
    """Verify JWT token"""
    try:
        payload = jwt.decode(
            token,
            current_app.config['JWT_SECRET_KEY'],
            algorithms=['HS256']
        )
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

def jwt_required(f):
    """JWT authentication decorator"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.headers.get('Authorization')
        
        if not token:
            return jsonify({'error': 'Token missing'}), 401
        
        if token.startswith('Bearer '):
            token = token[7:]
        
        payload = verify_jwt_token(token)
        if not payload:
            return jsonify({'error': 'Invalid or expired token'}), 401
        
        # Get current student data
        student_data = Student.find_by_id(payload['student_id'])
        if not student_data:
            return jsonify({'error': 'Student not found'}), 401
        
        request.current_student = student_data
        return f(*args, **kwargs)
    
    return decorated_function

def authenticate_student(email, password):
    """Authenticate student credentials"""
    student_data = Student.find_by_email(email)
    
    if student_data and Student.verify_password(student_data, password):
        return student_data
    
    return None