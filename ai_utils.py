# =============================================================================
# FILE: ai_utils.py
# =============================================================================
import openai
from config import Config
import PyPDF2
import io
import logging
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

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
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are an expert resume analyzer. Extract structured information from resumes and return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=2000
            )
            
            analysis_result = response.choices[0].message.content
            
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
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are an expert academic transcript analyzer. Extract structured information and return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1500
            )
            
            analysis_result = response.choices[0].message.content
            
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
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are an expert certificate analyzer. Extract structured information and return valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1500
            )
            
            analysis_result = response.choices[0].message.content
            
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
                        "soft_skills": [
                            {{
                                "skill": "skill name",
                                "evidence": "where mentioned"
                            }}
                        ],
                        "domain_knowledge": [
                            {{
                                "skill": "domain area",
                                "depth": "beginner/intermediate/advanced"
                            }}
                        ]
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
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are an expert career counselor and skills assessor. Create comprehensive student profiles with accurate skill verification."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.4,
                max_tokens=2500
            )
            
            analysis_result = response.choices[0].message.content
            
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
