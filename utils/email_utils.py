# =============================================================================
# FILE: utils/email_utils.py
# =============================================================================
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