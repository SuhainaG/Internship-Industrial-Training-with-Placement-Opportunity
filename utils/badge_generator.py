# =============================================================================
# FILE: utils/badge_generator.py
# =============================================================================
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
        
        qualified_skills = 0
        for skill in technical_skills:
            if (skill.get("proficiency") in ["intermediate", "advanced", "expert"] and
                len(skill.get("verification_sources", [])) >= criteria["verification_sources"]):
                qualified_skills += 1
        
        return qualified_skills >= criteria["min_technical_skills"]

    def _check_academic_excellence(self, criteria, profile_data):
        """Check academic excellence badge criteria"""
        return True  # Placeholder - implement based on transcript analysis

    def _check_industry_certified(self, criteria, profile_data):
        """Check industry certification badge criteria"""
        return True  # Placeholder - implement based on certificate analysis

    def _check_fullstack_developer(self, criteria, profile_data):
        """Check full-stack developer badge criteria"""
        skill_categories = profile_data.get("skill_categories", {})
        technical_skills = skill_categories.get("technical_skills", [])
        
        skill_names = [skill.get("skill", "").lower() for skill in technical_skills]
        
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
        
        return has_python and has_statistics and has_ml and has_analysis

    def _check_leadership_potential(self, criteria, profile_data):
        """Check leadership potential badge criteria"""
        skill_categories = profile_data.get("skill_categories", {})
        soft_skills = skill_categories.get("soft_skills", [])
        
        return len(soft_skills) >= criteria["soft_skills_count"]

    def _create_badge(self, name, info):
        """Create badge object"""
        return {
            "name": name,
            "description": info["description"],
            "earned_date": datetime.utcnow().isoformat(),
            "verification_level": "high"
        }

# Global badge generator instance
badge_generator = BadgeGenerator()
