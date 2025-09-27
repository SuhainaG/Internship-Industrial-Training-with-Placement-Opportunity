# FILE: models.py
# =============================================================================
from datetime import datetime
from bson import ObjectId
from werkzeug.security import generate_password_hash, check_password_hash
from database.init_db import db_instance

class Student:
    def __init__(self, email, password, first_name, last_name, institution=None):
        self.email = email
        self.password_hash = generate_password_hash(password)
        self.first_name = first_name
        self.last_name = last_name
        self.institution = institution
        self.created_at = datetime.utcnow()
        self.is_active = True
        self.profile_completed = False

    def save(self):
        """Save student to MongoDB"""
        db = db_instance.get_database()
        student_data = {
            'email': self.email,
            'password_hash': self.password_hash,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'institution': self.institution,
            'created_at': self.created_at,
            'is_active': self.is_active,
            'profile_completed': self.profile_completed
        }
        result = db.students.insert_one(student_data)
        return str(result.inserted_id)

    @staticmethod
    def find_by_email(email):
        """Find student by email"""
        db = db_instance.get_database()
        return db.students.find_one({'email': email})

    @staticmethod
    def find_by_id(student_id):
        """Find student by ID"""
        db = db_instance.get_database()
        return db.students.find_one({'_id': ObjectId(student_id)})

    @staticmethod
    def verify_password(student_data, password):
        """Verify student password"""
        return check_password_hash(student_data['password_hash'], password)

class StudentProfile:
    def __init__(self, student_id):
        self.student_id = student_id
        self.resume_path = None
        self.transcript_path = None
        self.certificates_path = []
        self.ai_analysis = {}
        self.skills = []
        self.experience = []
        self.badges = []
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()

    def save(self):
        """Save profile to MongoDB"""
        db = db_instance.get_database()
        profile_data = {
            'student_id': self.student_id,
            'resume_path': self.resume_path,
            'transcript_path': self.transcript_path,
            'certificates_path': self.certificates_path,
            'ai_analysis': self.ai_analysis,
            'skills': self.skills,
            'experience': self.experience,
            'badges': self.badges,
            'created_at': self.created_at,
            'updated_at': self.updated_at
        }
        
        # Update existing profile or create new one
        result = db.profiles.update_one(
            {'student_id': self.student_id},
            {'$set': profile_data},
            upsert=True
        )
        return result

    @staticmethod
    def find_by_student_id(student_id):
        """Find profile by student ID"""
        db = db_instance.get_database()
        return db.profiles.find_one({'student_id': student_id})

    def update_ai_analysis(self, analysis_data):
        """Update AI analysis results"""
        self.ai_analysis = analysis_data
        self.updated_at = datetime.utcnow()
        
        # Extract skills and experience from AI analysis
        if 'skills' in analysis_data:
            self.skills = analysis_data['skills']
        if 'experience' in analysis_data:
            self.experience = analysis_data['experience']
        
        self.save()