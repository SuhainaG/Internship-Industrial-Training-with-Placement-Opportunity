import os
import csv
import json
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_cors import CORS
from pymongo import MongoClient
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import re
from bson import ObjectId
import io

try:
    import PyPDF2
except ImportError:
    print("PyPDF2 not found, installing...")
    import subprocess
    subprocess.check_call(["pip", "install", "PyPDF2==3.0.1"])
    import PyPDF2

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-here')
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Enable CORS
CORS(app)

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# MongoDB Configuration
try:
    client = MongoClient(os.getenv('MONGODB_URI', 'mongodb://localhost:27017/'))
    db = client[os.getenv('DB_NAME', 'student_management')]
    students_collection = db.students
    # Test connection
    client.server_info()
    DB_AVAILABLE = True
    print("MongoDB connected successfully")
except Exception as e:
    print(f"MongoDB connection failed: {e}")
    DB_AVAILABLE = False

# CSV fallback configuration
CSV_FILE = 'students_data.csv'
CSV_HEADERS = ['id', 'first_name', 'last_name', 'email', 'password_hash', 'institution', 
               'phone', 'registration_date', 'profile_data', 'skills', 'documents']

def init_csv():
    """Initialize CSV file if it doesn't exist"""
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, 'w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=CSV_HEADERS)
            writer.writeheader()

def save_to_csv(student_data):
    """Save student data to CSV"""
    init_csv()
    with open(CSV_FILE, 'a', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=CSV_HEADERS)
        writer.writerow(student_data)

def read_from_csv():
    """Read all students from CSV"""
    init_csv()
    students = []
    try:
        with open(CSV_FILE, 'r') as file:
            reader = csv.DictReader(file)
            for row in reader:
                students.append(row)
    except FileNotFoundError:
        pass
    return students

def extract_text_from_pdf(file_path):
    """Extract text from PDF file"""
    try:
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            text = ""
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
            return text.strip()
    except Exception as e:
        print(f"Error extracting text from PDF: {e}")
        return ""

def analyze_document_with_ai(document_text, document_type):
    """Analyze document using OpenAI API"""
    try:
        prompt = f"""
        Analyze the following {document_type} document and extract relevant information:
        
        Document Type: {document_type}
        Document Content: {document_text}
        
        Please extract and structure the following information in JSON format:
        
        For Resume:
        - Skills (technical and soft skills)
        - Experience (work experience, internships)
        - Education details
        - Certifications
        - Projects
        
        For Academic Transcript:
        - Degree/Program
        - Institution
        - GPA/Grades
        - Relevant coursework
        - Academic achievements
        
        For Skills Certificate:
        - Certificate name
        - Issuing organization
        - Date of completion
        - Skills covered
        - Certification level
        
        Return only valid JSON format.
        """
        
        response = openai.ChatCompletion.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": "You are an expert document analyzer. Extract information accurately and return only valid JSON."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=2000,
            temperature=0.3
        )
        
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        print(f"AI Analysis Error: {e}")
        return {"error": "Failed to analyze document", "raw_text": document_text[:500]}

def generate_skills_badge_sheet(analyzed_data):
    """Generate comprehensive skills badge sheet from analyzed documents"""
    try:
        all_skills = []
        experience_data = []
        certifications = []
        
        for doc_type, data in analyzed_data.items():
            if isinstance(data, dict) and 'skills' in data:
                all_skills.extend(data.get('skills', []))
            if isinstance(data, dict) and 'experience' in data:
                experience_data.extend(data.get('experience', []))
            if isinstance(data, dict) and 'certifications' in data:
                certifications.extend(data.get('certifications', []))
        
        # Remove duplicates and categorize skills
        unique_skills = list(set(all_skills))
        
        skills_badge_sheet = {
            "technical_skills": [skill for skill in unique_skills if any(tech in skill.lower() for tech in ['python', 'java', 'javascript', 'html', 'css', 'react', 'angular', 'node', 'sql', 'mongodb', 'aws', 'docker', 'kubernetes'])],
            "soft_skills": [skill for skill in unique_skills if any(soft in skill.lower() for soft in ['communication', 'leadership', 'teamwork', 'problem solving', 'time management', 'critical thinking'])],
            "other_skills": [skill for skill in unique_skills if skill not in [s for s in unique_skills if any(tech in skill.lower() for tech in ['python', 'java', 'javascript', 'html', 'css', 'react', 'angular', 'node', 'sql', 'mongodb', 'aws', 'docker', 'kubernetes'])] and skill not in [s for s in unique_skills if any(soft in skill.lower() for soft in ['communication', 'leadership', 'teamwork', 'problem solving', 'time management', 'critical thinking'])]],
            "experience_summary": experience_data,
            "certifications": certifications,
            "generated_date": datetime.now().isoformat()
        }
        
        return skills_badge_sheet
    except Exception as e:
        print(f"Error generating skills badge sheet: {e}")
        return {"error": "Failed to generate skills badge sheet"}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            # Get form data
            first_name = request.form.get('first_name')
            last_name = request.form.get('last_name')
            email = request.form.get('email')
            password = request.form.get('password')
            institution = request.form.get('institution')
            phone = request.form.get('phone')
            
            # Validate institutional email
            if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.(edu|ac\.in|ac\.uk)$', email):
                return jsonify({'error': 'Please use institutional email (.edu, .ac.in, .ac.uk)'}), 400
            
            # Hash password
            password_hash = generate_password_hash(password)
            
            # Create student data
            student_data = {
                'first_name': first_name,
                'last_name': last_name,
                'email': email,
                'password_hash': password_hash,
                'institution': institution,
                'phone': phone,
                'registration_date': datetime.now().isoformat(),
                'profile_data': {},
                'skills': [],
                'documents': []
            }
            
            # Save to database or CSV
            if DB_AVAILABLE:
                try:
                    result = students_collection.insert_one(student_data)
                    student_id = str(result.inserted_id)
                except Exception as e:
                    print(f"MongoDB insert failed: {e}")
                    student_data['id'] = str(datetime.now().timestamp()).replace('.', '')
                    save_to_csv(student_data)
                    student_id = student_data['id']
            else:
                student_data['id'] = str(datetime.now().timestamp()).replace('.', '')
                student_data['profile_data'] = json.dumps(student_data['profile_data'])
                student_data['skills'] = json.dumps(student_data['skills'])
                student_data['documents'] = json.dumps(student_data['documents'])
                save_to_csv(student_data)
                student_id = student_data['id']
            
            return jsonify({'message': 'Registration successful', 'student_id': student_id}), 201
            
        except Exception as e:
            return jsonify({'error': f'Registration failed: {str(e)}'}), 500
    
    return render_template('register.html')

@app.route('/upload/<student_id>', methods=['GET', 'POST'])
def upload_documents(student_id):
    if request.method == 'POST':
        try:
            uploaded_files = []
            analyzed_data = {}
            
            # Handle file uploads
            for file_type in ['resume', 'transcript', 'certificate']:
                if file_type in request.files:
                    file = request.files[file_type]
                    if file.filename != '' and file.filename.lower().endswith('.pdf'):
                        filename = secure_filename(f"{student_id}_{file_type}_{file.filename}")
                        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                        file.save(file_path)
                        uploaded_files.append({
                            'type': file_type,
                            'filename': filename,
                            'path': file_path
                        })
                        
                        # Extract text and analyze with AI
                        document_text = extract_text_from_pdf(file_path)
                        if document_text:
                            analysis_result = analyze_document_with_ai(document_text, file_type)
                            analyzed_data[file_type] = analysis_result
            
            # Generate skills badge sheet
            skills_badge_sheet = generate_skills_badge_sheet(analyzed_data)
            
            # Update student record
            update_data = {
                'documents': uploaded_files,
                'profile_data': analyzed_data,
                'skills_badge_sheet': skills_badge_sheet,
                'last_updated': datetime.now().isoformat()
            }
            
            if DB_AVAILABLE:
                try:
                    students_collection.update_one(
                        {'_id': ObjectId(student_id)},
                        {'$set': update_data}
                    )
                except Exception as e:
                    print(f"MongoDB update failed: {e}")
                    # Fallback to CSV update (simplified)
                    pass
            else:
                # CSV update would require rewriting the entire file
                pass
            
            return jsonify({
                'message': 'Documents uploaded and analyzed successfully',
                'analyzed_data': analyzed_data,
                'skills_badge_sheet': skills_badge_sheet
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Upload failed: {str(e)}'}), 500
    
    return render_template('upload.html', student_id=student_id)

@app.route('/profile/<student_id>')
def view_profile(student_id):
    try:
        if DB_AVAILABLE:
            student = students_collection.find_one({'_id': ObjectId(student_id)})
            if student:
                student['_id'] = str(student['_id'])
        else:
            students = read_from_csv()
            student = next((s for s in students if s['id'] == student_id), None)
            if student:
                student['profile_data'] = json.loads(student.get('profile_data', '{}'))
                student['skills'] = json.loads(student.get('skills', '[]'))
                student['documents'] = json.loads(student.get('documents', '[]'))
        
        if not student:
            return jsonify({'error': 'Student not found'}), 404
            
        return render_template('profile.html', student=student)
        
    except Exception as e:
        return jsonify({'error': f'Failed to retrieve profile: {str(e)}'}), 500

@app.route('/api/students')
def list_students():
    try:
        if DB_AVAILABLE:
            students = list(students_collection.find({}, {'password_hash': 0}))
            for student in students:
                student['_id'] = str(student['_id'])
        else:
            students = read_from_csv()
            for student in students:
                student.pop('password_hash', None)
        
        return jsonify(students), 200
        
    except Exception as e:
        return jsonify({'error': f'Failed to retrieve students: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)