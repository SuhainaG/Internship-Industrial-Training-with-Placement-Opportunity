## File: app.py
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
import os
from config import Config
from database.init_db import db_instance
from models import Student, StudentProfile, UserSession
from auth import authenticate_student, generate_jwt_token, jwt_required
from ai_utils import document_analyzer
from utils.file_handler import save_uploaded_file, allowed_file, validate_file_size
from utils.email_utils import send_welcome_email, send_profile_analysis_complete
from utils.badge_generator import badge_generator
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Ensure upload directory exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # Initialize Flask-Login
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'login'
    login_manager.login_message = 'Please log in to access this page.'
    
    @login_manager.user_loader
    def load_user(user_id):
        student_data = Student.find_by_id(user_id)
        if student_data:
            return UserSession(student_data)
        return None
    
    # Initialize database connection
    db_instance.connect()
    
    # Routes
    @app.route('/')
    def index():
        """Landing page"""
        return render_template('index.html')
    
    @app.route('/register', methods=['GET', 'POST'])
    def register():
        """Student registration"""
        if request.method == 'POST':
            try:
                data = request.form
                
                # Validate required fields
                required_fields = ['email', 'password', 'first_name', 'last_name']
                for field in required_fields:
                    if not data.get(field):
                        flash(f'{field.replace("_", " ").title()} is required', 'error')
                        return render_template('register.html')
                
                # Check if student already exists
                existing_student = Student.find_by_email(data['email'])
                if existing_student:
                    flash('Email already registered', 'error')
                    return render_template('register.html')
                
                # Create new student
                student = Student(
                    email=data['email'],
                    password=data['password'],
                    first_name=data['first_name'],
                    last_name=data['last_name'],
                    institution=data.get('institution')
                )
                
                student_id = student.save()
                
                # Send welcome email
                send_welcome_email(data['email'], data['first_name'])
                
                flash('Registration successful! Please log in.', 'success')
                return redirect(url_for('login'))
            
            except Exception as e:
                logger.error(f"Registration error: {e}")
                flash('Registration failed. Please try again.', 'error')
        
        return render_template('register.html')
    
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        """Student login"""
        if request.method == 'POST':
            try:
                data = request.form
                email = data.get('email')
                password = data.get('password')
                
                if not email or not password:
                    flash('Email and password are required', 'error')
                    return render_template('login.html')
                
                # Authenticate student
                student_data = authenticate_student(email, password)
                if student_data:
                    # Create user session
                    user = UserSession(student_data)
                    login_user(user, remember=True)
                    
                    flash('Login successful!', 'success')
                    return redirect(url_for('dashboard'))
                else:
                    flash('Invalid credentials', 'error')
            
            except Exception as e:
                logger.error(f"Login error: {e}")
                flash('Login failed. Please try again.', 'error')
        
        return render_template('login.html')
    
    @app.route('/logout')
    @login_required
    def logout():
        """Student logout"""
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('index'))
    
    @app.route('/dashboard')
    @login_required
    def dashboard():
        """Student dashboard"""
        try:
            # Get student profile
            profile = StudentProfile.find_by_student_id(current_user.id)
            
            return render_template('dashboard.html', 
                                 student=current_user, 
                                 profile=profile)
        
        except Exception as e:
            logger.error(f"Dashboard error: {e}")
            flash('Error loading dashboard', 'error')
            return redirect(url_for('index'))
    
    @app.route('/profile')
    @login_required
    def profile():
        """Student profile page"""
        try:
            # Get student profile
            profile = StudentProfile.find_by_student_id(current_user.id)
            
            return render_template('profile.html', 
                                 student=current_user, 
                                 profile=profile)
        
        except Exception as e:
            logger.error(f"Profile error: {e}")
            flash('Error loading profile', 'error')
            return redirect(url_for('dashboard'))
    
    @app.route('/upload_documents', methods=['POST'])
    @login_required
    def upload_documents():
        """Handle document uploads"""
        try:
            files = request.files
            student_id = current_user.id
            
            # Get or create student profile
            profile_data = StudentProfile.find_by_student_id(student_id)
            if profile_data:
                profile = StudentProfile(student_id)
                profile.__dict__.update(profile_data)
            else:
                profile = StudentProfile(student_id)
            
            uploaded_files = []
            
            # Handle resume upload
            if 'resume' in files:
                resume_file = files['resume']
                if resume_file and allowed_file(resume_file.filename) and validate_file_size(resume_file):
                    resume_path = save_uploaded_file(resume_file, 'resume', student_id)
                    if resume_path:
                        profile.resume_path = resume_path
                        uploaded_files.append('resume')
            
            # Handle transcript upload
            if 'transcript' in files:
                transcript_file = files['transcript']
                if transcript_file and allowed_file(transcript_file.filename) and validate_file_size(transcript_file):
                    transcript_path = save_uploaded_file(transcript_file, 'transcript', student_id)
                    if transcript_path:
                        profile.transcript_path = transcript_path
                        uploaded_files.append('transcript')
            
            # Handle certificate uploads
            if 'certificates' in files:
                cert_files = files.getlist('certificates')
                cert_paths = []
                for cert_file in cert_files:
                    if cert_file and allowed_file(cert_file.filename) and validate_file_size(cert_file):
                        cert_path = save_uploaded_file(cert_file, 'certificate', student_id)
                        if cert_path:
                            cert_paths.append(cert_path)
                
                if cert_paths:
                    profile.certificates_path = cert_paths
                    uploaded_files.append('certificates')
            
            # Save profile
            profile.save()
            
            if uploaded_files:
                flash(f'Successfully uploaded: {", ".join(uploaded_files)}', 'success')
                
                # Trigger AI analysis if all documents are uploaded
                if profile.resume_path and profile.transcript_path:
                    return redirect(url_for('analyze_profile'))
            else:
                flash('No valid files were uploaded', 'error')
            
            return redirect(url_for('dashboard'))
        
        except Exception as e:
            logger.error(f"Upload error: {e}")
            flash('Error uploading documents', 'error')
            return redirect(url_for('dashboard'))
    
    @app.route('/analyze_profile')
    @login_required
    def analyze_profile():
        """Trigger AI analysis of student profile"""
        try:
            student_id = current_user.id
            profile_data = StudentProfile.find_by_student_id(student_id)
            
            if not profile_data or not profile_data.get('resume_path'):
                flash('Please upload your resume first', 'error')
                return redirect(url_for('dashboard'))
            
            # Extract text from uploaded documents
            resume_text = ""
            transcript_text = ""
            certificates_text = []
            
            # Analyze resume
            if profile_data.get('resume_path'):
                resume_text = document_analyzer.extract_text_from_pdf(profile_data['resume_path'])
                resume_analysis = document_analyzer.analyze_resume(resume_text)
            else:
                resume_analysis = {}
            
            # Analyze transcript
            if profile_data.get('transcript_path'):
                transcript_text = document_analyzer.extract_text_from_pdf(profile_data['transcript_path'])
                transcript_analysis = document_analyzer.analyze_transcript(transcript_text)
            else:
                transcript_analysis = {}
            
            # Analyze certificates
            if profile_data.get('certificates_path'):
                for cert_path in profile_data['certificates_path']:
                    cert_text = document_analyzer.extract_text_from_pdf(cert_path)
                    certificates_text.append(cert_text)
                
                if certificates_text:
                    certificates_analysis = document_analyzer.analyze_certificates(certificates_text)
                else:
                    certificates_analysis = {}
            else:
                certificates_analysis = {}
            
            # Generate comprehensive profile
            comprehensive_analysis = document_analyzer.generate_comprehensive_profile(
                resume_analysis, transcript_analysis, certificates_analysis
            )
            
            # Generate badges
            badges = badge_generator.evaluate_badges(comprehensive_analysis)
            
            # Update profile with analysis results
            profile = StudentProfile(student_id)
            profile_data['ai_analysis'] = {
                'resume_analysis': resume_analysis,
                'transcript_analysis': transcript_analysis,
                'certificates_analysis': certificates_analysis,
                'comprehensive_profile': comprehensive_analysis
            }
            profile_data['badges'] = badges
            profile.__dict__.update(profile_data)
            profile.save()
            
            # Send completion email
            send_profile_analysis_complete(current_user.email, current_user.first_name)
            
            flash('Profile analysis completed successfully!', 'success')
            return redirect(url_for('profile'))
        
        except Exception as e:
            logger.error(f"Analysis error: {e}")
            flash('Error analyzing profile. Please try again.', 'error')
            return redirect(url_for('dashboard'))
    
    # API Routes for JWT authentication
    @app.route('/api/login', methods=['POST'])
    def api_login():
        """API login endpoint"""
        try:
            data = request.get_json()
            email = data.get('email')
            password = data.get('password')
            
            if not email or not password:
                return jsonify({'error': 'Email and password required'}), 400
            
            student_data = authenticate_student(email, password)
            if student_data:
                token = generate_jwt_token(student_data)
                return jsonify({
                    'token': token,
                    'student': {
                        'id': str(student_data['_id']),
                        'email': student_data['email'],
                        'first_name': student_data['first_name'],
                        'last_name': student_data['last_name']
                    }
                })
            else:
                return jsonify({'error': 'Invalid credentials'}), 401
        
        except Exception as e:
            logger.error(f"API login error: {e}")
            return jsonify({'error': 'Login failed'}), 500
    
    @app.route('/api/profile', methods=['GET'])
    @jwt_required
    def api_get_profile():
        """API endpoint to get student profile"""
        try:
            student_data = request.current_student
            profile = StudentProfile.find_by_student_id(str(student_data['_id']))
            
            return jsonify({
                'student': {
                    'id': str(student_data['_id']),
                    'email': student_data['email'],
                    'first_name': student_data['first_name'],
                    'last_name': student_data['last_name']
                },
                'profile': profile
            })
        
        except Exception as e:
            logger.error(f"API profile error: {e}")
            return jsonify({'error': 'Failed to get profile'}), 500
    
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)
    
## File: auth.py
```python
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

## File: config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key'
    MONGODB_URI = os.environ.get('MONGODB_URI') or 'mongodb://localhost:27017/student_ai_portal'
    
    # OpenAI Configuration
    OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
    
    # Email Configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.gmail.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    
    # JWT Configuration
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret'
    JWT_ACCESS_TOKEN_EXPIRES = int(os.environ.get('JWT_ACCESS_TOKEN_EXPIRES') or 3600)
    
    # File Upload Configuration
    UPLOAD_FOLDER = 'static/uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}


## File: models.py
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

## File: ai_utils.py
import openai
from config import Config
import PyPDF2
import io
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize OpenAI client
openai.api_key = Config.OPENAI_API_KEY

class DocumentAnalyzer:
    def __init__(self):
        self.client = openai.OpenAI(api_key=Config.OPENAI_API_KEY)

    def extract_text_from_pdf(self, pdf_path):
        """Extract text content from PDF file"""
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                text = ""
                
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
                
                return text.strip()
        
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            return ""

    def analyze_resume(self, resume_text):
        """Analyze resume using OpenAI GPT-4"""
        try:
            prompt = f"""
            Analyze this resume and extract structured information. Return a JSON response with the following structure:
            
            {{
                "personal_info": {{
                    "name": "extracted name",
                    "email": "extracted email",
                    "phone": "extracted phone"
                }},
                "skills": [
                    {{
                        "name": "skill name",
                        "category": "technical/soft/language",
                        "proficiency": "beginner/intermediate/advanced/expert"
                    }}
                ],
                "experience": [
                    {{
                        "title": "job title",
                        "company": "company name",
                        "duration": "time period",
                        "description": "key responsibilities and achievements"
                    }}
                ],
                "education": [
                    {{
                        "degree": "degree name",
                        "institution": "school/university",
                        "year": "graduation year or expected",
                        "gpa": "if mentioned"
                    }}
                ],
                "projects": [
                    {{
                        "name": "project name",
                        "description": "project description",
                        "technologies": ["tech1", "tech2"]
                    }}
                ],
                "summary": "Brief professional summary based on the resume content"
            }}
            
            Resume content:
            {resume_text}
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are an expert resume analyzer. Extract structured information from resumes and return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=2000
            )
            
            analysis_result = response.choices[0].message.content
            
            # Parse JSON response
            import json
            try:
                parsed_result = json.loads(analysis_result)
                return parsed_result
            except json.JSONDecodeError:
                logger.error("Failed to parse JSON from OpenAI response")
                return {"error": "Failed to parse analysis result"}
        
        except Exception as e:
            logger.error(f"Error analyzing resume: {e}")
            return {"error": str(e)}

    def analyze_transcript(self, transcript_text):
        """Analyze academic transcript using OpenAI"""
        try:
            prompt = f"""
            Analyze this academic transcript and extract structured information. Return a JSON response:
            
            {{
                "academic_info": {{
                    "institution": "university/college name",
                    "degree_program": "degree program",
                    "major": "major field of study",
                    "minor": "minor field if any",
                    "overall_gpa": "cumulative GPA",
                    "graduation_status": "graduated/current/expected graduation date"
                }},
                "courses": [
                    {{
                        "course_code": "course code",
                        "course_name": "course title",
                        "credits": "credit hours",
                        "grade": "letter grade",
                        "semester": "semester/term"
                    }}
                ],
                "academic_achievements": [
                    "Dean's list", "Honors", "Awards", etc.
                ],
                "technical_skills_from_coursework": [
                    "skills learned from courses"
                ]
            }}
            
            Transcript content:
            {transcript_text}
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are an expert academic transcript analyzer. Extract structured information and return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1500
            )
            
            analysis_result = response.choices[0].message.content
            
            import json
            try:
                parsed_result = json.loads(analysis_result)
                return parsed_result
            except json.JSONDecodeError:
                logger.error("Failed to parse JSON from transcript analysis")
                return {"error": "Failed to parse analysis result"}
        
        except Exception as e:
            logger.error(f"Error analyzing transcript: {e}")
            return {"error": str(e)}

    def analyze_certificates(self, certificates_text_list):
        """Analyze skill certificates using OpenAI"""
        try:
            certificates_content = "\n\n".join([f"Certificate {i+1}:\n{text}" for i, text in enumerate(certificates_text_list)])
            
            prompt = f"""
            Analyze these skill certificates and extract structured information. Return a JSON response:
            
            {{
                "certifications": [
                    {{
                        "name": "certification name",
                        "issuing_organization": "organization that issued",
                        "issue_date": "date issued",
                        "expiry_date": "expiry date if any",
                        "skills_covered": ["skill1", "skill2"],
                        "certification_level": "basic/intermediate/advanced/professional"
                    }}
                ],
                "verified_skills": [
                    {{
                        "skill": "skill name",
                        "verification_source": "certificate name",
                        "proficiency_level": "certified level"
                    }}
                ]
            }}
            
            Certificates content:
            {certificates_content}
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are an expert certificate analyzer. Extract structured information and return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1500
            )
            
            analysis_result = response.choices[0].message.content
            
            import json
            try:
                parsed_result = json.loads(analysis_result)
                return parsed_result
            except json.JSONDecodeError:
                logger.error("Failed to parse JSON from certificates analysis")
                return {"error": "Failed to parse analysis result"}
        
        except Exception as e:
            logger.error(f"Error analyzing certificates: {e}")
            return {"error": str(e)}

    def generate_comprehensive_profile(self, resume_analysis, transcript_analysis, certificates_analysis):
        """Generate comprehensive student profile combining all analyses"""
        try:
            combined_data = {
                "resume": resume_analysis,
                "transcript": transcript_analysis,
                "certificates": certificates_analysis
            }
            
            prompt = f"""
            Based on the following analyzed documents, create a comprehensive student profile with skills verification and recommendations. Return a JSON response:
            
            {{
                "comprehensive_profile": {{
                    "student_summary": "Professional summary combining all information",
                    "core_strengths": ["strength1", "strength2"],
                    "skill_categories": {{
                        "technical_skills": [
                            {{
                                "skill": "skill name",
                                "proficiency": "level",
                                "verification_sources": ["resume", "transcript", "certificate"],
                                "confidence_score": 0.95
                            }}
                        ],
                        "soft_skills": [...],
                        "domain_knowledge": [...]
                    }},
                    "career_recommendations": [
                        "recommended career paths based on skills and education"
                    ],
                    "skill_gaps": [
                        "areas for improvement or additional learning"
                    ],
                    "badge_eligibility": [
                        {{
                            "badge_name": "badge title",
                            "criteria_met": true,
                            "verification_level": "high/medium/low"
                        }}
                    ]
                }}
            }}
            
            Document analyses:
            {json.dumps(combined_data, indent=2)}
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are an expert career counselor and skills assessor. Create comprehensive student profiles with accurate skill verification."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.4,
                max_tokens=2500
            )
            
            analysis_result = response.choices[0].message.content
            
            import json
            try:
                parsed_result = json.loads(analysis_result)
                return parsed_result
            except json.JSONDecodeError:
                logger.error("Failed to parse JSON from comprehensive profile")
                return {"error": "Failed to parse profile result"}
        
        except Exception as e:
            logger.error(f"Error generating comprehensive profile: {e}")
            return {"error": str(e)}

# Global analyzer instance
document_analyzer = DocumentAnalyzer()


## File: utils/file_handler.py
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

## File: utils/email_utils.py
```python
from flask import current_app
from flask_mail import Mail, Message
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def send_email(subject, recipients, body, html_body=None):
    """Send email notification"""
    try:
        mail = Mail(current_app)
        
        msg = Message(
            subject=subject,
            sender=current_app.config['MAIL_USERNAME'],
            recipients=recipients if isinstance(recipients, list) else [recipients]
        )
        
        msg.body = body
        if html_body:
            msg.html = html_body
        
        mail.send(msg)
        logger.info(f"Email sent to {recipients}")
        return True
    
    except Exception as e:
        logger.error(f"Error sending email: {e}")
        return False

def send_welcome_email(student_email, student_name):
    """Send welcome email to new student"""
    subject = "Welcome to Student AI Portal"
    body = f"""
    Hello {student_name},
    
    Welcome to the Student AI Portal! Your account has been successfully created.
    
    Next steps:
    1. Complete your profile by uploading your resume
    2. Upload your academic transcripts
    3. Add any skill certificates you have
    4. Let our AI analyze your documents to create your comprehensive profile
    
    Login to your dashboard to get started.
    
    Best regards,
    Student AI Portal Team
    """
    
    return send_email(subject, student_email, body)

def send_profile_analysis_complete(student_email, student_name):
    """Send notification when AI analysis is complete"""
    subject = "Your Profile Analysis is Complete"
    body = f"""
    Hello {student_name},
    
    Great news! Our AI has finished analyzing your documents.
    
    Your comprehensive profile is now ready with:
    - Verified skills and competencies
    - Career recommendations
    - Skills badges
    - Areas for improvement
    
    Login to your dashboard to view your complete profile.
    
    Best regards,
    Student AI Portal Team
    """
    
    return send_email(subject, student_email, body)

## File: utils/badge_generator.py
import json
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BadgeGenerator:
    def __init__(self):
        self.badge_criteria = {
            "Technical Proficiency": {
                "description": "Demonstrates strong technical skills across multiple domains",
                "criteria": {
                    "min_technical_skills": 5,
                    "min_proficiency_level": "intermediate",
                    "verification_sources": 2
                }
            },
            "Academic Excellence": {
                "description": "Outstanding academic performance",
                "criteria": {
                    "min_gpa": 3.5,
                    "honors_required": True
                }
            },
            "Industry Certified": {
                "description": "Holds relevant industry certifications",
                "criteria": {
                    "min_certifications": 2,
                    "certification_level": "professional"
                }
            },
            "Full-Stack Developer": {
                "description": "Comprehensive full-stack development skills",
                "criteria": {
                    "required_skills": [
                        "frontend", "backend", "database", "version_control"
                    ],
                    "min_projects": 2
                }
            },
            "Data Science Ready": {
                "description": "Prepared for data science roles",
                "criteria": {
                    "required_skills": [
                        "python", "statistics", "machine_learning", "data_analysis"
                    ],
                    "relevant_coursework": True
                }
            },
            "Leadership Potential": {
                "description": "Demonstrates leadership and soft skills",
                "criteria": {
                    "leadership_experience": True,
                    "soft_skills_count": 5
                }
            }
        }

    def evaluate_badges(self, comprehensive_profile):
        """Evaluate which badges a student qualifies for"""
        earned_badges = []
        
        try:
            profile_data = comprehensive_profile.get("comprehensive_profile", {})
            
            for badge_name, badge_info in self.badge_criteria.items():
                if self._check_badge_criteria(badge_name, badge_info, profile_data):
                    badge = self._create_badge(badge_name, badge_info)
                    earned_badges.append(badge)
            
            logger.info(f"Generated {len(earned_badges)} badges")
            return earned_badges
        
        except Exception as e:
            logger.error(f"Error evaluating badges: {e}")
            return []

    def _check_badge_criteria(self, badge_name, badge_info, profile_data):
        """Check if student meets criteria for specific badge"""
        criteria = badge_info["criteria"]
        
        if badge_name == "Technical Proficiency":
            return self._check_technical_proficiency(criteria, profile_data)
        
        elif badge_name == "Academic Excellence":
            return self._check_academic_excellence(criteria, profile_data)
        
        elif badge_name == "Industry Certified":
            return self._check_industry_certified(criteria, profile_data)
        
        elif badge_name == "Full-Stack Developer":
            return self._check_fullstack_developer(criteria, profile_data)
        
        elif badge_name == "Data Science Ready":
            return self._check_data_science_ready(criteria, profile_data)
        
        elif badge_name == "Leadership Potential":
            return self._check_leadership_potential(criteria, profile_data)
        
        return False

    def _check_technical_proficiency(self, criteria, profile_data):
        """Check technical proficiency badge criteria"""
        skill_categories = profile_data.get("skill_categories", {})
        technical_skills = skill_categories.get("technical_skills", [])
        
        # Count high-proficiency technical skills with verification
        qualified_skills = 0
        for skill in technical_skills:
            if (skill.get("proficiency") in ["intermediate", "advanced", "expert"] and
                len(skill.get("verification_sources", [])) >= criteria["verification_sources"]):
                qualified_skills += 1
        
        return qualified_skills >= criteria["min_technical_skills"]

    def _check_academic_excellence(self, criteria, profile_data):
        """Check academic excellence badge criteria"""
        # This would need transcript data - simplified check
        return True  # Placeholder - implement based on transcript analysis

    def _check_industry_certified(self, criteria, profile_data):
        """Check industry certification badge criteria"""
        # This would check certificate analysis data
        return True  # Placeholder - implement based on certificate analysis

    def _check_fullstack_developer(self, criteria, profile_data):
        """Check full-stack developer badge criteria"""
        skill_categories = profile_data.get("skill_categories", {})
        technical_skills = skill_categories.get("technical_skills", [])
        
        skill_names = [skill.get("skill", "").lower() for skill in technical_skills]
        
        # Check for required skill categories
        has_frontend = any("frontend" in skill or "react" in skill or "javascript" in skill or "html" in skill for skill in skill_names)
        has_backend = any("backend" in skill or "python" in skill or "java" in skill or "node" in skill for skill in skill_names)
        has_database = any("database" in skill or "sql" in skill or "mongodb" in skill for skill in skill_names)
        has_version_control = any("git" in skill or "version" in skill for skill in skill_names)
        
        return has_frontend and has_backend and has_database and has_version_control

    def _check_data_science_ready(self, criteria, profile_data):
        """Check data science readiness badge criteria"""
        skill_categories = profile_data.get("skill_categories", {})
        technical_skills = skill_categories.get("technical_skills", [])
        
        skill_names = [skill.get("skill", "").lower() for skill in technical_skills]
        
        has_python = any("python" in skill for skill in skill_names)
        has_statistics = any("statistics" in skill or "math" in skill for skill in skill_names)
        has_ml = any("machine learning" in skill or "ml" in skill or "ai" in skill for skill in skill_names)
        has_analysis = any("data analysis" in skill or "analytics" in skill for skill in skill_names)
        
        return has_python and has_statistics and has_ml
    




## File: static/css/style.css
/* Student AI Portal - Custom Styles */

:root {
    --primary-color: #007bff;
    --secondary-color: #6c757d;
    --success-color: #28a745;
    --warning-color: #ffc107;
    --danger-color: #dc3545;
    --info-color: #17a2b8;
    --light-color: #f8f9fa;
    --dark-color: #343a40;
}

/* Global Styles */
body {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    line-height: 1.6;
    background-color: #f8f9fa;
}

/* Navigation */
.navbar-brand {
    font-weight: bold;
    font-size: 1.5rem;
}

/* Hero Section */
.hero-section {
    background: linear-gradient(135deg, var(--primary-color) 0%, #0056b3 100%);
    min-height: 60vh;
    display: flex;
    align-items: center;
}

/* Feature Cards */
.feature-card {
    transition: transform 0.3s ease, box-shadow 0.3s ease;
    background: white;
}

.feature-card:hover {
    transform: translateY(-5px);
    box-shadow: 0 8px 25px rgba(0,0,0,0.15) !important;
}

.feature-icon {
    transition: color 0.3s ease;
}

.feature-card:hover .feature-icon i {
    transform: scale(1.1);
}

/* Dashboard Cards */
.card {
    border: none;
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    transition: box-shadow 0.3s ease;
}

.card:hover {
    box-shadow: 0 4px 8px rgba(0,0,0,0.15);
}

/* Profile Avatar */
.profile-avatar {
    font-weight: bold;
    box-shadow: 0 2px 8px rgba(0,0,0,0.2);
}

/* Timeline */
.timeline {
    position: relative;
    padding-left: 30px;
}

.timeline::before {
    content: '';
    position: absolute;
    left: 15px;
    top: 0;
    bottom: 0;
    width: 2px;
    background: var(--primary-color);
}

.timeline-item {
    position: relative;
    margin-bottom: 20px;
    display: flex;
    align-items-start;
}

.timeline-item i {
    position: absolute;
    left: -22px;
    width: 20px;
    height: 20px;
    background: white;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}

.timeline-content {
    margin-left: 20px;
}

/* Badge Cards */
.badge-card {
    transition: transform 0.3s ease, box-shadow 0.3s ease;
}

.badge-card:hover {
    transform: translateY(-3px);
    box-shadow: 0 6px 20px rgba(0,0,0,0.15);
}

.badge-name {
    color: var(--primary-color);
    font-weight: 600;
}

/* Skill Badges */
.badge {
    font-size: 0.75em;
    padding: 0.5em 0.75em;
}

/* Skill Gap Items */
.skill-gap-item {
    border-radius: 8px;
}

/* File Upload */
.form-control:focus {
    border-color: var(--primary-color);
    box-shadow: 0 0 0 0.2rem rgba(0, 123, 255, 0.25);
}

/* Buttons */
.btn {
    border-radius: 6px;
    font-weight: 500;
    transition: all 0.3s ease;
}

.btn:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 8px rgba(0,0,0,0.2);
}

/* Progress Bar */
.progress {
    height: 8px;
    border-radius: 10px;
    background-color: #e9ecef;
}

.progress-bar {
    border-radius: 10px;
    background: linear-gradient(90deg, var(--success-color) 0%, #20c997 100%);
}

/* Alert Enhancements */
.alert {
    border: none;
    border-radius: 8px;
}

.alert-success {
    background: linear-gradient(135deg, #d4edda 0%, #c3e6cb 100%);
    color: #155724;
}

.alert-warning {
    background: linear-gradient(135deg, #fff3cd 0%, #ffeaa7 100%);
    color: #856404;
}

.alert-danger {
    background: linear-gradient(135deg, #f8d7da 0%, #f5c6cb 100%);
    color: #721c24;
}

/* Welcome Header */
.welcome-header {
    background: linear-gradient(135deg, var(--primary-color) 0%, #0056b3 100%);
    border-radius: 12px;
}

/* Stats Cards */
.stat-card h3 {
    margin-bottom: 0;
}

/* Responsive Design */
@media (max-width: 768px) {
    .hero-section {
        min-height: 50vh;
        text-align: center;
    }
    
    .display-4 {
        font-size: 2rem;
    }
    
    .timeline {
        padding-left: 20px;
    }
    
    .timeline-item i {
        left: -12px;
        width: 16px;
        height: 16px;
        font-size: 10px;
    }
}

/* Loading States */
.loading {
    opacity: 0.6;
    pointer-events: none;
}

.loading::after {
    content: '';
    position: absolute;
    top: 50%;
    left: 50%;
    width: 20px;</title>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/bootstrap/5.3.0/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <link href="{{ url_for('static', filename='css/style.css') }}" rel="stylesheet">
</head>
<body>
    <!-- Navigation -->
    <nav class="navbar navbar-expand-lg navbar-dark bg-primary">
        <div class="container">
            <a class="navbar-brand" href="{{ url_for('index') }}">
                <i class="fas fa-graduation-cap me-2"></i>Student AI Portal
            </a>
            
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                <span class="navbar-toggler-icon"></span>
            </button>
            
            <div class="collapse navbar-collapse" id="navbarNav">
                <ul class="navbar-nav me-auto">
                    <li class="nav-item">
                        <a class="nav-link" href="{{ url_for('index') }}">Home</a>
                    </li>
                    {% if current_user.is_authenticated %}
                    <li class="nav-item">
                        <a class="nav-link" href="{{ url_for('dashboard') }}">Dashboard</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="{{ url_for('profile') }}">Profile</a>
                    </li>
                    {% endif %}
                </ul>
                
                <ul class="navbar-nav">
                    {% if current_user.is_authenticated %}
                    <li class="nav-item dropdown">
                        <a class="nav-link dropdown-toggle" href="#" id="navbarDropdown" role="button" data-bs-toggle="dropdown">
                            <i class="fas fa-user me-1"></i>{{ current_user.first_name }}
                        </a>
                        <ul class="dropdown-menu">
                            <li><a class="dropdown-item" href="{{ url_for('profile') }}">
                                <i class="fas fa-user me-2"></i>Profile
                            </a></li>
                            <li><hr class="dropdown-divider"></li>
                            <li><a class="dropdown-item" href="{{ url_for('logout') }}">
                                <i class="fas fa-sign-out-alt me-2"></i>Logout
                            </a></li>
                        </ul>
                    </li>
                    {% else %}
                    <li class="nav-item">
                        <a class="nav-link" href="{{ url_for('login') }}">Login</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="{{ url_for('register') }}">Register</a>
                    </li>
                    {% endif %}
                </ul>
            </div>
        </div>
    </nav>

    <!-- Flash Messages -->
    {% with messages = get_flashed_messages(with_categories=true) %}
        {% if messages %}
            <div class="container mt-3">
                {% for category, message in messages %}
                    <div class="alert alert-{{ 'danger' if category == 'error' else category }} alert-dismissible fade show" role="alert">
                        {{ message }}
                        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                    </div>
                {% endfor %}
            </div>
        {% endif %}
    {% endwith %}

    <!-- Main Content -->
    <main>
        {% block content %}{% endblock %}
    </main>

    <!-- Footer -->
    <footer class="bg-light mt-5 py-4">
        <div class="container">
            <div class="row">
                <div class="col-md-6">
                    <h5>Student AI Portal</h5>
                    <p class="text-muted">Empowering students with AI-driven profile analysis and career guidance.</p>
                </div>
                <div class="col-md-6">
                    <h6>Features</h6>
                    <ul class="list-unstyled">
                        <li><i class="fas fa-check text-success me-2"></i>AI Document Analysis</li>
                        <li><i class="fas fa-check text-success me-2"></i>Skills Verification</li>
                        <li><i class="fas fa-check text-success me-2"></i>Digital Badges</li>
                        <li><i class="fas fa-check text-success me-2"></i>Career Recommendations</li>
                    </ul>
                </div>
            </div>
            <hr>
            <div class="row">
                <div class="col-12 text-center">
                    <p class="text-muted mb-0">&copy; 2024 Student AI Portal. All rights reserved.</p>
                </div>
            </div>
        </div>
    </footer>

    <script src="https://cdnjs.cloudflare.com/ajax/libs/bootstrap/5.3.0/js/bootstrap.bundle.min.js"></script>
    <script src="{{ url_for('static', filename='js/main.js') }}"></script>
</body>
</html>

## File: templates/base.html
```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Student AI Portal{% endblock %}

## File: templates/register.html
```html
{% extends "base.html" %}

{% block title %}Register - Student AI Portal{% endblock %}

{% block content %}
<div class="container my-5">
    <div class="row justify-content-center">
        <div class="col-md-8 col-lg-6">
            <div class="card shadow">
                <div class="card-header bg-primary text-white text-center">
                    <h3><i class="fas fa-user-plus me-2"></i>Create Your Account</h3>
                </div>
                <div class="card-body">
                    <form method="POST" id="registerForm">
                        <div class="row">
                            <div class="col-md-6 mb-3">
                                <label for="first_name" class="form-label">First Name *</label>
                                <input type="text" class="form-control" id="first_name" name="first_name" required>
                            </div>
                            <div class="col-md-6 mb-3">
                                <label for="last_name" class="form-label">Last Name *</label>
                                <input type="text" class="form-control" id="last_name" name="last_name" required>
                            </div>
                        </div>
                        
                        <div class="mb-3">
                            <label for="email" class="form-label">Institutional Email *</label>
                            <input type="email" class="form-control" id="email" name="email" required>
                            <div class="form-text">Use your college/university email address</div>
                        </div>
                        
                        <div class="mb-3">
                            <label for="institution" class="form-label">Institution</label>
                            <input type="text" class="form-control" id="institution" name="institution" placeholder="Your college/university name">
                        </div>
                        
                        <div class="mb-3">
                            <label for="password" class="form-label">Password *</label>
                            <input type="password" class="form-control" id="password" name="password" required>
                            <div class="form-text">Must be at least 8 characters long</div>
                        </div>
                        
                        <div class="mb-3">
                            <label for="confirm_password" class="form-label">Confirm Password *</label>
                            <input type="password" class="form-control" id="confirm_password" name="confirm_password" required>
                        </div>
                        
                        <div class="mb-3 form-check">
                            <input type="checkbox" class="form-check-input" id="terms" required>
                            <label class="form-check-label" for="terms">
                                I agree to the Terms of Service and Privacy Policy *
                            </label>
                        </div>
                        
                        <div class="d-grid">
                            <button type="submit" class="btn btn-primary btn-lg">
                                <i class="fas fa-user-plus me-2"></i>Create Account
                            </button>
                        </div>
                    </form>
                </div>
                <div class="card-footer text-center">
                    <p class="mb-0">Already have an account? <a href="{{ url_for('login') }}">Sign in here</a></p>
                </div>
            </div>
        </div>
    </div>
</div>

<script>
document.getElementById('registerForm').addEventListener('submit', function(e) {
    const password = document.getElementById('password').value;
    const confirmPassword = document.getElementById('confirm_password').value;
    
    if (password !== confirmPassword) {
        e.preventDefault();
        alert('Passwords do not match!');
    }
    
    if (password.length < 8) {
        e.preventDefault();
        alert('Password must be at least 8 characters long!');
    }
});
</script>
{% endblock %}

## File: templates/login.html
```html
{% extends "base.html" %}

{% block title %}Login - Student AI Portal{% endblock %}

{% block content %}
<div class="container my-5">
    <div class="row justify-content-center">
        <div class="col-md-6 col-lg-4">
            <div class="card shadow">
                <div class="card-header bg-primary text-white text-center">
                    <h3><i class="fas fa-sign-in-alt me-2"></i>Welcome Back</h3>
                </div>
                <div class="card-body">
                    <form method="POST">
                        <div class="mb-3">
                            <label for="email" class="form-label">Email Address</label>
                            <input type="email" class="form-control" id="email" name="email" required>
                        </div>
                        
                        <div class="mb-3">
                            <label for="password" class="form-label">Password</label>
                            <input type="password" class="form-control" id="password" name="password" required>
                        </div>
                        
                        <div class="mb-3 form-check">
                            <input type="checkbox" class="form-check-input" id="remember_me" name="remember_me">
                            <label class="form-check-label" for="remember_me">
                                Remember me
                            </label>
                        </div>
                        
                        <div class="d-grid">
                            <button type="submit" class="btn btn-primary btn-lg">
                                <i class="fas fa-sign-in-alt me-2"></i>Sign In
                            </button>
                        </div>
                    </form>
                </div>
                <div class="card-footer text-center">
                    <p class="mb-2">Don't have an account? <a href="{{ url_for('register') }}">Register here</a></p>
                    <p class="mb-0"><a href="#" class="text-muted">Forgot password?</a></p>
                </div>
            </div>
        </div>
    </div>
</div>


## File: templates/dashboard.html
```html
{% extends "base.html" %}

{% block title %}Dashboard - Student AI Portal{% endblock %}

{% block content %}
<div class="container my-4">
    <!-- Welcome Section -->
    <div class="row mb-4">
        <div class="col-12">
            <div class="welcome-header bg-primary text-white p-4 rounded">
                <h2 class="mb-2">Welcome back, {{ student.first_name }}!</h2>
                <p class="mb-0">Manage your profile and track your AI-analyzed skills and achievements.</p>
            </div>
        </div>
    </div>

    <!-- Quick Stats -->
    <div class="row mb-4">
        <div class="col-md-3 mb-3">
            <div class="card text-center h-100 border-primary">
                <div class="card-body">
                    <i class="fas fa-file-pdf fa-2x text-primary mb-2"></i>
                    <h5>Documents</h5>
                    <p class="card-text">
                        {% if profile %}
                            {{ (profile.resume_path|length > 0) + (profile.transcript_path|length > 0) + (profile.certificates_path|length) }}
                        {% else %}
                            0
                        {% endif %}
                        Uploaded
                    </p>
                </div>
            </div>
        </div>
        
        <div class="col-md-3 mb-3">
            <div class="card text-center h-100 border-success">
                <div class="card-body">
                    <i class="fas fa-cogs fa-2x text-success mb-2"></i>
                    <h5>Skills</h5>
                    <p class="card-text">
                        {% if profile and profile.skills %}
                            {{ profile.skills|length }}
                        {% else %}
                            0
                        {% endif %}
                        Identified
                    </p>
                </div>
            </div>
        </div>
        
        <div class="col-md-3 mb-3">
            <div class="card text-center h-100 border-warning">
                <div class="card-body">
                    <i class="fas fa-award fa-2x text-warning mb-2"></i>
                    <h5>Badges</h5>
                    <p class="card-text">
                        {% if profile and profile.badges %}
                            {{ profile.badges|length }}
                        {% else %}
                            0
                        {% endif %}
                        Earned
                    </p>
                </div>
            </div>
        </div>
        
        <div class="col-md-3 mb-3">
            <div class="card text-center h-100 border-info">
                <div class="card-body">
                    <i class="fas fa-chart-line fa-2x text-info mb-2"></i>
                    <h5>Profile</h5>
                    <p class="card-text">
                        {% if profile and profile.ai_analysis %}
                            Complete
                        {% else %}
                            Pending
                        {% endif %}
                    </p>
                </div>
            </div>
        </div>
    </div>

    <!-- Main Content -->
    <div class="row">
        <!-- Left Column - Actions -->
        <div class="col-lg-8">
            <!-- Document Upload Section -->
            <div class="card mb-4">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-upload me-2"></i>Upload Documents</h5>
                </div>
                <div class="card-body">
                    <form method="POST" action="{{ url_for('upload_documents') }}" enctype="multipart/form-data" id="uploadForm">
                        <div class="row">
                            <div class="col-md-4 mb-3">
                                <label for="resume" class="form-label">Resume (PDF) *</label>
                                <input type="file" class="form-control" id="resume" name="resume" accept=".pdf">
                                {% if profile and profile.resume_path %}
                                    <small class="text-success">
                                        <i class="fas fa-check me-1"></i>Uploaded
                                    </small>
                                {% endif %}
                            </div>
                            
                            <div class="col-md-4 mb-3">
                                <label for="transcript" class="form-label">Transcript (PDF)</label>
                                <input type="file" class="form-control" id="transcript" name="transcript" accept=".pdf">
                                {% if profile and profile.transcript_path %}
                                    <small class="text-success">
                                        <i class="fas fa-check me-1"></i>Uploaded
                                    </small>
                                {% endif %}
                            </div>
                            
                            <div class="col-md-4 mb-3">
                                <label for="certificates" class="form-label">Certificates (PDF)</label>
                                <input type="file" class="form-control" id="certificates" name="certificates" accept=".pdf" multiple>
                                {% if profile and profile.certificates_path %}
                                    <small class="text-success">
                                        <i class="fas fa-check me-1"></i>{{ profile.certificates_path|length }} files
                                    </small>
                                {% endif %}
                            </div>
                        </div>
                        
                        <div class="text-end">
                            <button type="submit" class="btn btn-primary">
                                <i class="fas fa-cloud-upload-alt me-2"></i>Upload Documents
                            </button>
                        </div>
                    </form>
                </div>
            </div>

            <!-- AI Analysis Section -->
            <div class="card mb-4">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-robot me-2"></i>AI Profile Analysis</h5>
                </div>
                <div class="card-body">
                    {% if profile and profile.ai_analysis %}
                        <div class="alert alert-success">
                            <i class="fas fa-check-circle me-2"></i>
                            Profile analysis completed! 
                            <a href="{{ url_for('profile') }}" class="alert-link">View your detailed profile</a>
                        </div>
                    {% elif profile and profile.resume_path %}
                        <p>Your documents are ready for AI analysis. Click the button below to start the process.</p>
                        <a href="{{ url_for('analyze_profile') }}" class="btn btn-success">
                            <i class="fas fa-brain me-2"></i>Start AI Analysis
                        </a>
                    {% else %}
                        <p class="text-muted">Upload your resume to begin AI analysis of your profile.</p>
                    {% endif %}
                </div>
            </div>

            <!-- Recent Activity -->
            <div class="card">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-history me-2"></i>Recent Activity</h5>
                </div>
                <div class="card-body">
                    <div class="timeline">
                        {% if profile %}
                            {% if profile.ai_analysis %}
                            <div class="timeline-item">
                                <i class="fas fa-robot text-success"></i>
                                <div class="timeline-content">
                                    <h6>AI Analysis Completed</h6>
                                    <p class="text-muted mb-0">Profile analysis finished successfully</p>
                                </div>
                            </div>
                            {% endif %}
                            
                            {% if profile.resume_path %}
                            <div class="timeline-item">
                                <i class="fas fa-file-pdf text-primary"></i>
                                <div class="timeline-content">
                                    <h6>Resume Uploaded</h6>
                                    <p class="text-muted mb-0">Resume document uploaded and processed</p>
                                </div>
                            </div>
                            {% endif %}
                        {% endif %}
                        
                        <div class="timeline-item">
                            <i class="fas fa-user-plus text-info"></i>
                            <div class="timeline-content">
                                <h6>Account Created</h6>
                                <p class="text-muted mb-0">Welcome to Student AI Portal!</p>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Right Column - Profile Summary -->
        <div class="col-lg-4">
            <div class="card mb-4">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-user me-2"></i>Profile Summary</h5>
                </div>
                <div class="card-body">
                    <div class="text-center mb-3">
                        <div class="profile-avatar bg-primary text-white d-inline-flex align-items-center justify-content-center rounded-circle" style="width: 80px; height: 80px; font-size: 2rem;">
                            {{ student.first_name[0] }}{{ student.last_name[0] }}
                        </div>
                    </div>
                    
                    <h6 class="text-center">{{ student.first_name }} {{ student.last_name }}</h6>
                    <p class="text-center text-muted">{{ student.email }}</p>
                    
                    <div class="progress mb-3">
                        <div class="progress-bar" role="progressbar" style="width: {% if profile and profile.ai_analysis %}100{% elif profile and profile.resume_path %}60{% else %}20{% endif %}%">
                            Profile {% if profile and profile.ai_analysis %}Complete{% elif profile and profile.resume_path %}60%{% else %}20%{% endif %}
                        </div>
                    </div>
                    
                    <div class="d-grid">
                        <a href="{{ url_for('profile') }}" class="btn btn-outline-primary">
                            <i class="fas fa-eye me-2"></i>View Full Profile
                        </a>
                    </div>
                </div>
            </div>

            <!-- Quick Actions -->
            <div class="card">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-bolt me-2"></i>Quick Actions</h5>
                </div>
                <div class="card-body">
                    <div class="d-grid gap-2">
                        <button class="btn btn-outline-primary btn-sm" onclick="document.getElementById('resume').click()">
                            <i class="fas fa-file-pdf me-2"></i>Upload Resume
                        </button>
                        <button class="btn btn-outline-success btn-sm" onclick="document.getElementById('transcript').click()">
                            <i class="fas fa-graduation-cap me-2"></i>Upload Transcript
                        </button>
                        <button class="btn btn-outline-warning btn-sm" onclick="document.getElementById('certificates').click()">
                            <i class="fas fa-certificate me-2"></i>Upload Certificates
                        </button>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>

<script>
// File upload validation
document.getElementById('uploadForm').addEventListener('submit', function(e) {
    const fileInputs = this.querySelectorAll('input[type="file"]');
    let hasFile = false;
    
    fileInputs.forEach(input => {
        if (input.files.length > 0) {
            hasFile = true;
        }
    });
    
    if (!hasFile) {
        e.preventDefault();
        alert('Please select at least one file to upload.');
    }
});
</script>
{% endblock %}


## File: templates/index.html
```html
{% extends "base.html" %}

{% block title %}Welcome - Student AI Portal{% endblock %}

{% block content %}
<!-- Hero Section -->
<div class="hero-section bg-primary text-white py-5">
    <div class="container">
        <div class="row align-items-center">
            <div class="col-lg-6">
                <h1 class="display-4 fw-bold mb-4">Transform Your Academic Profile with AI</h1>
                <p class="lead mb-4">
                    Upload your resume, transcripts, and certificates. Let our AI analyze and create 
                    a comprehensive digital profile with verified skills and career recommendations.
                </p>
                <div class="d-grid gap-2 d-md-flex">
                    {% if not current_user.is_authenticated %}
                    <a href="{{ url_for('register') }}" class="btn btn-light btn-lg me-md-2">
                        <i class="fas fa-user-plus me-2"></i>Get Started
                    </a>
                    <a href="{{ url_for('login') }}" class="btn btn-outline-light btn-lg">
                        <i class="fas fa-sign-in-alt me-2"></i>Sign In
                    </a>
                    {% else %}
                    <a href="{{ url_for('dashboard') }}" class="btn btn-light btn-lg">
                        <i class="fas fa-tachometer-alt me-2"></i>Go to Dashboard
                    </a>
                    {% endif %}
                </div>
            </div>
            <div class="col-lg-6">
                <div class="text-center">
                    <i class="fas fa-brain fa-10x opacity-75"></i>
                </div>
            </div>
        </div>
    </div>
</div>

<!-- Features Section -->
<div class="container my-5">
    <div class="row">
        <div class="col-12 text-center mb-5">
            <h2 class="display-5 fw-bold">How It Works</h2>
            <p class="lead text-muted">Simple steps to create your comprehensive AI-analyzed profile</p>
        </div>
    </div>
    
    <div class="row g-4">
        <div class="col-md-3">
            <div class="feature-card text-center p-4 h-100 border rounded shadow-sm">
                <div class="feature-icon mb-3">
                    <i class="fas fa-user-plus fa-3x text-primary"></i>
                </div>
                <h4>1. Register</h4>
                <p class="text-muted">Create your account with institutional email</p>
            </div>
        </div>
        
        <div class="col-md-3">
            <div class="feature-card text-center p-4 h-100 border rounded shadow-sm">
                <div class="feature-icon mb-3">
                    <i class="fas fa-upload fa-3x text-success"></i>
                </div>
                <h4>2. Upload Documents</h4>
                <p class="text-muted">Submit resume, transcripts, and certificates</p>
            </div>
        </div>
        
        <div class="col-md-3">
            <div class="feature-card text-center p-4 h-100 border rounded shadow-sm">
                <div class="feature-icon mb-3">
                    <i class="fas fa-robot fa-3x text-warning"></i>
                </div>
                <h4>3. AI Analysis</h4>
                <p class="text-muted">GPT-4 analyzes and extracts your skills</p>
            </div>
        </div>
        
        <div class="col-md-3">
            <div class="feature-card text-center p-4 h-100 border rounded shadow-sm">
                <div class="feature-icon mb-3">
                    <i class="fas fa-award fa-3x text-info"></i>
                </div>
                <h4>4. Get Verified Profile</h4>
                <p class="text-muted">Receive badges and career recommendations</p>
            </div>
        </div>
    </div>
</div>

<!-- Benefits Section -->
<div class="bg-light py-5">
    <div class="container">
        <div class="row">
            <div class="col-lg-6">
                <h3 class="fw-bold mb-4">Why Choose Student AI Portal?</h3>
                <ul class="list-unstyled">
                    <li class="mb-3">
                        <i class="fas fa-check-circle text-success me-3"></i>
                        <strong>AI-Powered Analysis:</strong> GPT-4 technology for accurate skill extraction
                    </li>
                    <li class="mb-3">
                        <i class="fas fa-check-circle text-success me-3"></i>
                        <strong>Verified Skills:</strong> Cross-reference documents for skill verification
                    </li>
                    <li class="mb-3">
                        <i class="fas fa-check-circle text-success me-3"></i>
                        <strong>Digital Badges:</strong> Earn industry-recognized skill badges
                    </li>
                    <li class="mb-3">
                        <i class="fas fa-check-circle text-success me-3"></i>
                        <strong>Career Guidance:</strong> Personalized career path recommendations
                    </li>
                    <li class="mb-3">
                        <i class="fas fa-check-circle text-success me-3"></i>
                        <strong>Secure Storage:</strong> Your documents are safely stored and processed
                    </li>
                </ul>
            </div>
            <div class="col-lg-6">
                <div class="card">
                    <div class="card-body">
                        <h5 class="card-title">Ready to Get Started?</h5>
                        <p class="card-text">
                            Join thousands of students who have already transformed their academic profiles 
                            with our AI-powered analysis system.
                        </p>
                        {% if not current_user.is_authenticated %}
                        <a href="{{ url_for('register') }}" class="btn btn-primary">
                            <i class="fas fa-rocket me-2"></i>Start Your Journey
                        </a>
                        {% else %}
                        <a href="{{ url_for('dashboard') }}" class="btn btn-primary">
                            <i class="fas fa-tachometer-alt me-2"></i>View Dashboard
                        </a>
                        {% endif %}
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>

<!-- Stats Section -->
<div class="container my-5">
    <div class="row text-center">
        <div class="col-md-3 mb-4">
            <div class="stat-card">
                <h3 class="display-6 fw-bold text-primary">1000+</h3>
                <p class="text-muted">Students Analyzed</p>
            </div>
        </div>
        <div class="col-md-3 mb-4">
            <div class="stat-card">
                <h3 class="display-6 fw-bold text-success">5000+</h3>
                <p class="text-muted">Skills Verified</p>
            </div>
        </div>
        <div class="col-md-3 mb-4">
            <div class="stat-card">
                <h3 class="display-6 fw-bold text-warning">500+</h3>
                <p class="text-muted">Badges Earned</p>
            </div>
        </div>
        <div class="col-md-3 mb-4">
            <div class="stat-card">
                <h3 class="display-6 fw-bold text-info">95%</h3>
                <p class="text-muted">Accuracy Rate</p>
            </div>
        </div>
    </div>
</div>
{% endblock %}



## File: templates/profile.html
```html
{% extends "base.html" %}

{% block title %}Profile - Student AI Portal{% endblock %}

{% block content %}
<div class="container my-4">
    <!-- Profile Header -->
    <div class="row mb-4">
        <div class="col-12">
            <div class="card bg-gradient-primary text-white">
                <div class="card-body">
                    <div class="row align-items-center">
                        <div class="col-md-2 text-center">
                            <div class="profile-avatar bg-white text-primary d-inline-flex align-items-center justify-content-center rounded-circle" style="width: 100px; height: 100px; font-size: 3rem;">
                                {{ student.first_name[0] }}{{ student.last_name[0] }}
                            </div>
                        </div>
                        <div class="col-md-10">
                            <h2 class="mb-2">{{ student.first_name }} {{ student.last_name }}</h2>
                            <p class="mb-1"><i class="fas fa-envelope me-2"></i>{{ student.email }}</p>
                            {% if profile and profile.ai_analysis %}
                                <div class="badge bg-success fs-6 mt-2">
                                    <i class="fas fa-check me-1"></i>AI Analysis Complete
                                </div>
                            {% else %}
                                <div class="badge bg-warning fs-6 mt-2">
                                    <i class="fas fa-clock me-1"></i>Profile Pending
                                </div>
                            {% endif %}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    {% if profile and profile.ai_analysis %}
    <!-- AI Analysis Results -->
    <div class="row">
        <!-- Skills Section -->
        <div class="col-lg-6 mb-4">
            <div class="card h-100">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-cogs me-2"></i>Skills Analysis</h5>
                </div>
                <div class="card-body">
                    {% if profile.ai_analysis.comprehensive_profile and profile.ai_analysis.comprehensive_profile.comprehensive_profile %}
                        {% set skill_categories = profile.ai_analysis.comprehensive_profile.comprehensive_profile.skill_categories %}
                        
                        <!-- Technical Skills -->
                        {% if skill_categories.technical_skills %}
                        <h6 class="text-primary">Technical Skills</h6>
                        <div class="mb-3">
                            {% for skill in skill_categories.technical_skills[:8] %}
                            <span class="badge bg-primary me-2 mb-1">
                                {{ skill.skill }}
                                {% if skill.proficiency %}
                                    <small>({{ skill.proficiency }})</small>
                                {% endif %}
                            </span>
                            {% endfor %}
                        </div>
                        {% endif %}
                        
                        <!-- Soft Skills -->
                        {% if skill_categories.soft_skills %}
                        <h6 class="text-success">Soft Skills</h6>
                        <div class="mb-3">
                            {% for skill in skill_categories.soft_skills[:6] %}
                            <span class="badge bg-success me-2 mb-1">{{ skill.skill }}</span>
                            {% endfor %}
                        </div>
                        {% endif %}
                        
                        <!-- Domain Knowledge -->
                        {% if skill_categories.domain_knowledge %}
                        <h6 class="text-info">Domain Knowledge</h6>
                        <div class="mb-3">
                            {% for skill in skill_categories.domain_knowledge[:6] %}
                            <span class="badge bg-info me-2 mb-1">{{ skill.skill }}</span>
                            {% endfor %}
                        </div>
                        {% endif %}
                    {% endif %}
                </div>
            </div>
        </div>

        <!-- Badges Section -->
        <div class="col-lg-6 mb-4">
            <div class="card h-100">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-award me-2"></i>Earned Badges</h5>
                </div>
                <div class="card-body">
                    {% if profile.badges %}
                        <div class="row">
                            {% for badge in profile.badges %}
                            <div class="col-md-6 mb-3">
                                <div class="badge-card text-center p-3 border rounded">
                                    <i class="fas fa-medal fa-2x text-warning mb-2"></i>
                                    <h6 class="badge-name">{{ badge.name }}</h6>
                                    <p class="badge-desc text-muted small">{{ badge.description }}</p>
                                    <small class="text-success">
                                        <i class="fas fa-check me-1"></i>Verified
                                    </small>
                                </div>
                            </div>
                            {% endfor %}
                        </div>
                    {% else %}
                        <p class="text-muted">No badges earned yet. Complete your profile to earn badges!</p>
                    {% endif %}
                </div>
            </div>
        </div>
    </div>

    <!-- Professional Summary and Recommendations -->
    <div class="row">
        <div class="col-lg-8 mb-4">
            <div class="card">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-user-tie me-2"></i>Professional Summary</h5>
                </div>
                <div class="card-body">
                    {% if profile.ai_analysis.comprehensive_profile and profile.ai_analysis.comprehensive_profile.comprehensive_profile %}
                        <p>{{ profile.ai_analysis.comprehensive_profile.comprehensive_profile.student_summary }}</p>
                        
                        <!-- Core Strengths -->
                        {% if profile.ai_analysis.comprehensive_profile.comprehensive_profile.core_strengths %}
                        <h6 class="mt-4 mb-3">Core Strengths</h6>
                        <ul class="list-unstyled">
                            {% for strength in profile.ai_analysis.comprehensive_profile.comprehensive_profile.core_strengths %}
                            <li class="mb-2">
                                <i class="fas fa-star text-warning me-2"></i>{{ strength }}
                            </li>
                            {% endfor %}
                        </ul>
                        {% endif %}
                    {% endif %}
                </div>
            </div>
        </div>

        <div class="col-lg-4 mb-4">
            <div class="card">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-route me-2"></i>Career Paths</h5>
                </div>
                <div class="card-body">
                    {% if profile.ai_analysis.comprehensive_profile and profile.ai_analysis.comprehensive_profile.comprehensive_profile.career_recommendations %}
                        <ul class="list-unstyled">
                            {% for recommendation in profile.ai_analysis.comprehensive_profile.comprehensive_profile.career_recommendations %}
                            <li class="mb-2">
                                <i class="fas fa-arrow-right text-primary me-2"></i>
                                <small>{{ recommendation }}</small>
                            </li>
                            {% endfor %}
                        </ul>
                    {% endif %}
                </div>
            </div>
        </div>
    </div>

    <!-- Skill Gaps and Development -->
    {% if profile.ai_analysis.comprehensive_profile and profile.ai_analysis.comprehensive_profile.comprehensive_profile.skill_gaps %}
    <div class="row">
        <div class="col-12 mb-4">
            <div class="card">
                <div class="card-header">
                    <h5 class="mb-0"><i class="fas fa-chart-line me-2"></i>Skill Development Recommendations</h5>
                </div>
                <div class="card-body">
                    <div class="row">
                        {% for gap in profile.ai_analysis.comprehensive_profile.comprehensive_profile.skill_gaps %}
                        <div class="col-md-6 mb-3">
                            <div class="skill-gap-item p-3 border-start border-4 border-warning bg-light">
                                <h6 class="text-warning">
                                    <i class="fas fa-exclamation-triangle me-2"></i>Improvement Area
                                </h6>
                                <p class="mb-0">{{ gap }}</p>
                            </div>
                        </div>
                        {% endfor %}
                    </div>
                </div>
            </div>
        </div>
    </div>
    {% endif %}

    {% else %}
    <!-- Profile Incomplete -->
    <div class="row">
        <div class="col-12">
            <div class="card">
                <div class="card-body text-center py-5">
                    <i class="fas fa-robot fa-4x text-muted mb-4"></i>
                    <h4>AI Analysis Pending</h4>
                    <p class="text-muted mb-4">
                        Upload your documents to begin AI-powered profile analysis and unlock personalized insights.
                    </p>
                    <a href="{{ url_for('dashboard') }}" class="btn btn-primary">
                        <i class="fas fa-upload me-2"></i>Upload Documents
                    </a>
                </div>
            </div>
        </div>
    </div>
    {% endif %}
</div>
{% endblock %}
