from model.api import CVData, PersonalInfo, EducationEntry, WorkExperienceEntry, SkillsData
import openai
from openai import OpenAI
import logging
import time
import json
from settings import settings
from typing import Optional
from datetime import datetime, timedelta
from functools import lru_cache
from ratelimit import limits, sleep_and_retry

class CVAnalyzer:
    def __init__(self):
        self.api_key = settings.openai_api_key
        self.retries = 3
        self.cache = {}
        self.cache_ttl = timedelta(hours=24)
        self.client = OpenAI(api_key=self.api_key)

    @sleep_and_retry
    @limits(calls=20, period=60)
    @lru_cache(maxsize=1000)
    def analyze_cv_with_llm(self, cv_text: str) -> Optional[CVData]:
        """Rate-limited and cached CV analysis."""
        cache_key = hash(cv_text)
        
        if cache_key in self.cache:
            cached_result, timestamp = self.cache[cache_key]
            if datetime.now() - timestamp < self.cache_ttl:
                return cached_result

        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": self._create_system_prompt()},
                    {"role": "user", "content": self._create_user_prompt(cv_text)}
                ],
                temperature=0.2,
                response_format={"type": "json_object"},
                timeout=30
            )
            
            result = self.structure_response(response.choices[0].message.content)
            self.cache[cache_key] = (result, datetime.now())
            return result
            
        except Exception as e:
            logging.error("Unexpected error: %s", e)
            return None

    def _create_system_prompt(self) -> str:
        """Creates a detailed system prompt for CV analysis."""
        return """You are an expert CV analyzer with deep knowledge of industry standards and recruitment practices. 
        Extract information in JSON format following these guidelines:

        1. Personal Information:
           - Validate email formats
           - Standardize phone number formats
           - Extract full names with proper capitalization

        2. Education:
           - Identify degree levels and specializations
           - Extract institution names completely
           - Format periods as YYYY-MM
           - Include GPA if available

        3. Work Experience:
           - Separate responsibilities from achievements
           - Identify key metrics and results
           - Standardize company names
           - Format locations consistently

        4. Skills:
           - Categorize technical skills by domain
           - Identify proficiency levels where mentioned
           - Separate frameworks from programming languages
           - Distinguish tools from technologies

        Output Structure:
        {
            "personal_info": {
                "email": "string",
                "phone": "string",
                "names": ["string"]
            },
            "education": [{
                "degree": "string",
                "institution": "string",
                "period": "YYYY-MM - YYYY-MM",
                "gpa": "string"
            }],
            "work_experience": [{
                "company": "string",
                "position": "string",
                "period": "YYYY-MM - YYYY-MM",
                "location": "string",
                "responsibilities": ["string"],
                "achievements": ["string"]
            }],
            "skills": {
                "technical": ["string"],
                "soft_skills": ["string"],
                "languages": ["string"],
                "tools": ["string"],
                "frameworks": ["string"],
                "databases": ["string"]
            },
            "projects": ["string"],
            "certifications": ["string"]
        }

        Maintain exact structure and validate all entries."""

    def _create_user_prompt(self, cv_text: str) -> str:
        """Creates a detailed user prompt with specific instructions."""
        return f"""Analyze this CV following these strict guidelines:

        1. Dates:
           - Use YYYY-MM format consistently
           - For current positions, use "Present"
           - Validate date ranges for logical consistency

        2. Experience:
           - Quantify achievements where possible
           - Extract specific metrics and results
           - Identify key technologies used
           - Separate ongoing responsibilities from completed projects

        3. Skills:
           - Verify technical skill categorization
           - Cross-reference skills with experience
           - Identify skill levels where mentioned
           - Group related technologies

        4. Validation:
           - Ensure all required fields have values
           - Verify email and phone formats
           - Check for logical date sequences
           - Maintain consistent capitalization

        CV Text:
        {cv_text}

        Provide output in the exact JSON structure specified."""

    def structure_response(self, response_text: str) -> CVData:
        """Structures the LLM response into CVData model."""
        try:
            data = json.loads(response_text)
            return CVData(
                personal_info=PersonalInfo(**data["personal_info"]),
                education=[EducationEntry(**edu) for edu in data["education"]],
                work_experience=[WorkExperienceEntry(**exp) for exp in data["work_experience"]],
                skills=SkillsData(**data["skills"]),
                projects=data["projects"],
                certifications=data["certifications"]
            )
        except Exception as e:
            logging.error(f"Error structuring response: {e}")

    def analyze_cv_with_retry(self, cv_text: str) -> Optional[CVData]:
        """Analyzes CV text with enhanced retry logic and validation."""
        for attempt in range(self.retries):
            try:
                result = self.analyze_cv_with_llm(cv_text)
                if result and self._validate_llm_response(result):
                    return result
                
                logging.warning(
                    "Retry attempt %d/%d - Invalid or empty response", 
                    attempt + 1, 
                    self.retries
                )
                time.sleep(2 ** attempt)
                
            except Exception as e:
                logging.error(
                    "Error in attempt %d/%d: %s", 
                    attempt + 1, 
                    self.retries, 
                    str(e)
                )
                if attempt == self.retries - 1:
                    raise
                time.sleep(2 ** attempt)
                
        return None

    def _validate_llm_response(self, response: CVData) -> bool:
        """Validates the LLM response for completeness and accuracy."""
        try:
            if not (response.personal_info.email or response.personal_info.phone):
                logging.warning("Missing contact information")
                return False

            for edu in response.education:
                if not (edu.degree and edu.institution):
                    logging.warning("Incomplete education entry")
                    return False

            for exp in response.work_experience:
                if not (exp.company and exp.position and exp.period):
                    logging.warning("Incomplete work experience entry")
                    return False

            if not any([
                response.skills.technical,
                response.skills.soft_skills,
                response.skills.languages
            ]):
                logging.warning("No skills extracted")
                return False

            return True

        except Exception as e:
            logging.error(f"Validation error: {e}")
            return False
