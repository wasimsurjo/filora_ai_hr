from model.api import (
    CVData,
    PersonalInfo,
    EducationEntry,
    WorkExperienceEntry,
    SkillsData,
)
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
        self.rate_limit_queue = []  # Track API call timestamps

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
            self._check_rate_limit()
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": self._create_system_prompt()},
                    {"role": "user", "content": self._create_user_prompt(cv_text)},
                ],
                temperature=0.2,
                response_format={"type": "json_object"},
                timeout=30,
            )

            result = self.structure_response(response.choices[0].message.content)
            self.cache[cache_key] = (result, datetime.now())
            return result

        except Exception as e:
            logging.error("Unexpected error: %s", e)
            return None

    def _check_rate_limit(self):
        """Ensure we stay within API rate limits"""
        now = time.time()
        # Remove calls older than 1 minute
        self.rate_limit_queue = [t for t in self.rate_limit_queue if now - t < 60]
        if len(self.rate_limit_queue) >= 20:  # Max 20 calls per minute
            sleep_time = 60 - (now - self.rate_limit_queue[0])
            time.sleep(sleep_time)

    def _create_system_prompt(self) -> str:
        """Creates a detailed system prompt for CV analysis with improved work experience extraction."""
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

        3. Work Experience (CRITICAL - EXTRACT CAREFULLY):
           - Look for company names, job titles, and date ranges
           - Separate responsibilities from achievements
           - Identify key metrics and results
           - Standardize company names
           - Format locations consistently
           - DO NOT leave this section empty

        4. Skills:
           - Categorize technical skills by domain
           - Identify proficiency levels where mentioned
           - Separate frameworks from programming languages
           - Distinguish tools from technologies

        5. Projects (SEPARATE FROM WORK EXPERIENCE):
           - Identify personal or side projects
           - Extract GitHub repositories
           - Look for project names and descriptions
           - DO NOT include work experience items here

        6. Certifications:
           - Extract professional certifications
           - Include certification dates if available
           - Look for standardized certification names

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

        Maintain exact structure and validate all entries. ENSURE work_experience is not empty."""

    def _create_user_prompt(self, cv_text: str) -> str:
        """Creates a detailed user prompt with specific instructions for better work experience extraction."""
        return f"""Analyze this CV following these strict guidelines:

        1. Dates:
           - Use YYYY-MM format consistently
           - For current positions, use "Present"
           - Validate date ranges for logical consistency

        2. Experience (CRITICAL - PAY SPECIAL ATTENTION):
           - ALWAYS extract work experience entries
           - Look for company names, job titles, and date ranges
           - Quantify achievements where possible
           - Extract specific metrics and results
           - Identify key technologies used
           - Separate ongoing responsibilities from completed projects
           - DO NOT leave work_experience empty

        3. Skills:
           - Verify technical skill categorization
           - Cross-reference skills with experience
           - Identify skill levels where mentioned
           - Group related technologies

        4. Projects vs Work Experience:
           - Clearly distinguish between work experience and personal projects
           - Work experience should include company name and position
           - Projects should be personal or side projects, not job responsibilities

        5. Certifications:
           - Extract all professional certifications
           - Include certification dates if available
           - Look for standardized certification names

        6. Validation:
           - Ensure all required fields have values
           - Verify email and phone formats
           - Check for logical date sequences
           - Maintain consistent capitalization

        CV Text:
        {cv_text}

        Provide output in the exact JSON structure specified. ENSURE work_experience is not empty."""

    def structure_response(self, response_text: str) -> CVData:
        """Structures the LLM response into CVData model."""
        try:
            data = json.loads(response_text)
            return CVData(
                personal_info=PersonalInfo(**data["personal_info"]),
                education=[EducationEntry(**edu) for edu in data["education"]],
                work_experience=[
                    WorkExperienceEntry(**exp) for exp in data["work_experience"]
                ],
                skills=SkillsData(**data["skills"]),
                projects=data["projects"],
                certifications=data["certifications"],
            )
        except Exception as e:
            logging.error(f"Error structuring response: {e}")
            return None

    def analyze_cv_with_retry(self, cv_text: str) -> Optional[CVData]:
        """Analyzes CV text with enhanced retry logic and validation."""
        for attempt in range(self.retries):
            try:
                result = self.analyze_cv_with_llm(cv_text)
                if result:
                    return result

                logging.warning(
                    "Retry attempt %d/%d - Invalid or empty response",
                    attempt + 1,
                    self.retries,
                )
                time.sleep(2**attempt)

            except Exception as e:
                logging.error(
                    "Error in attempt %d/%d: %s", attempt + 1, self.retries, str(e)
                )
                if attempt == self.retries - 1:
                    raise
                time.sleep(2**attempt)

        return None
