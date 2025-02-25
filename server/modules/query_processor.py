from typing import List, Dict, Any
from model.api import CVData
import logging
import re
from modules.chat_manager import ChatManager


class QueryProcessor:
    def __init__(self):
        self.chat_manager = ChatManager()

    def process_query(self, query: str, cvs: List[CVData]) -> Dict[str, Any]:
        """Process a natural language query about CVs"""
        try:
            # Create a new chat context with the CVs
            context_id, context = self.chat_manager.get_or_create_context()

            # Add CVs to context
            for cv in cvs:
                self.chat_manager.add_cv_to_context(context_id, cv)

            # Process the query
            context_id, response = self.chat_manager.process_message(query, context_id)

            return {
                "response": response,
                "context_id": context_id,
                "cv_count": len(cvs),
            }

        except Exception as e:
            logging.error(f"Error processing query: {e}")
            return {
                "error": str(e),
                "response": "Failed to process your query. Please try again.",
            }

    def search_by_skills(
        self, skills: List[str], cvs: List[CVData]
    ) -> List[Dict[str, Any]]:
        """Search CVs by skills and return matches with scores"""
        results = []

        for cv in cvs:
            score = 0
            matched_skills = []

            # Flatten all skills from the CV
            all_cv_skills = []
            for category, skill_list in cv.skills.__dict__.items():
                all_cv_skills.extend(skill_list)

            # Calculate match score
            for skill in skills:
                skill_pattern = re.compile(rf"\b{re.escape(skill)}\b", re.IGNORECASE)

                for cv_skill in all_cv_skills:
                    if skill_pattern.search(cv_skill):
                        score += 1
                        matched_skills.append(cv_skill)
                        break

            # Calculate percentage match
            match_percentage = (score / len(skills)) * 100 if skills else 0

            # Get candidate name
            name = (
                ", ".join(cv.personal_info.names)
                if cv.personal_info.names
                else "Unknown"
            )

            results.append(
                {
                    "name": name,
                    "email": cv.personal_info.email,
                    "match_percentage": match_percentage,
                    "matched_skills": matched_skills,
                    "missing_skills": [
                        s
                        for s in skills
                        if not any(skill_pattern.search(cs) for cs in all_cv_skills)
                    ],
                }
            )

        # Sort by match percentage (descending)
        results.sort(key=lambda x: x["match_percentage"], reverse=True)
        return results

    def compare_candidates(
        self, cv_ids: List[str], cvs: List[CVData]
    ) -> Dict[str, Any]:
        """Compare multiple candidates based on their CVs"""
        if len(cvs) < 2:
            return {"error": "Need at least 2 CVs to compare"}

        comparison = {
            "candidates": [],
            "skill_comparison": {},
            "experience_comparison": {},
            "education_comparison": {},
        }

        # Extract candidate info
        for cv in cvs:
            name = (
                ", ".join(cv.personal_info.names)
                if cv.personal_info.names
                else "Unknown"
            )

            # Calculate total years of experience
            total_experience = 0
            for exp in cv.work_experience:
                if exp.period:
                    years = self._calculate_experience_years(exp.period)
                    total_experience += years

            # Get highest education level
            highest_education = self._determine_highest_education(cv.education)

            # Add to candidates list
            comparison["candidates"].append(
                {
                    "name": name,
                    "email": cv.personal_info.email,
                    "total_experience": total_experience,
                    "highest_education": highest_education,
                    "skill_count": sum(
                        len(skills) for skills in cv.skills.__dict__.values()
                    ),
                }
            )

        # Compare skills across candidates
        all_skills = set()
        for cv in cvs:
            for category, skills in cv.skills.__dict__.items():
                all_skills.update(skills)

        for skill in all_skills:
            comparison["skill_comparison"][skill] = []
            for cv in cvs:
                has_skill = any(
                    skill in skills for skills in cv.skills.__dict__.values()
                )
                name = (
                    ", ".join(cv.personal_info.names)
                    if cv.personal_info.names
                    else "Unknown"
                )
                if has_skill:
                    comparison["skill_comparison"][skill].append(name)

        return comparison

    def match_job_requirements(
        self, requirements: Dict[str, Any], cvs: List[CVData]
    ) -> List[Dict[str, Any]]:
        """Match CVs against job requirements"""
        results = []

        required_skills = requirements.get("required_skills", [])
        preferred_skills = requirements.get("preferred_skills", [])
        min_experience = requirements.get("min_experience", 0)
        education_level = requirements.get("education_level", "")

        for cv in cvs:
            # Calculate match scores
            required_match = 0
            preferred_match = 0

            # Flatten all skills from the CV
            all_cv_skills = []
            for category, skill_list in cv.skills.__dict__.items():
                all_cv_skills.extend(skill_list)

            # Check required skills
            matched_required = []
            for skill in required_skills:
                skill_pattern = re.compile(rf"\b{re.escape(skill)}\b", re.IGNORECASE)
                if any(skill_pattern.search(cv_skill) for cv_skill in all_cv_skills):
                    required_match += 1
                    matched_required.append(skill)

            # Check preferred skills
            matched_preferred = []
            for skill in preferred_skills:
                skill_pattern = re.compile(rf"\b{re.escape(skill)}\b", re.IGNORECASE)
                if any(skill_pattern.search(cv_skill) for cv_skill in all_cv_skills):
                    preferred_match += 1
                    matched_preferred.append(skill)

            # Calculate total experience
            total_experience = 0
            for exp in cv.work_experience:
                if exp.period:
                    years = self._calculate_experience_years(exp.period)
                    total_experience += years

            # Check education
            education_match = False
            if education_level:
                education_match = any(
                    self._check_education_match(edu.degree, education_level)
                    for edu in cv.education
                )

            # Calculate overall match percentage
            required_weight = 0.6
            preferred_weight = 0.2
            experience_weight = 0.1
            education_weight = 0.1

            required_score = (
                (required_match / len(required_skills)) if required_skills else 1
            )
            preferred_score = (
                (preferred_match / len(preferred_skills)) if preferred_skills else 1
            )
            experience_score = (
                1
                if total_experience >= min_experience
                else total_experience / min_experience if min_experience > 0 else 1
            )
            education_score = 1 if education_match or not education_level else 0

            overall_match = (
                required_score * required_weight
                + preferred_score * preferred_weight
                + experience_score * experience_weight
                + education_score * education_weight
            ) * 100

            # Get candidate name
            name = (
                ", ".join(cv.personal_info.names)
                if cv.personal_info.names
                else "Unknown"
            )

            results.append(
                {
                    "name": name,
                    "email": cv.personal_info.email,
                    "overall_match": overall_match,
                    "required_skills_match": (
                        required_match / len(required_skills) * 100
                        if required_skills
                        else 100
                    ),
                    "preferred_skills_match": (
                        preferred_match / len(preferred_skills) * 100
                        if preferred_skills
                        else 100
                    ),
                    "experience_years": total_experience,
                    "education_match": education_match,
                    "matched_required_skills": matched_required,
                    "matched_preferred_skills": matched_preferred,
                    "missing_required_skills": [
                        s for s in required_skills if s not in matched_required
                    ],
                }
            )

        # Sort by overall match (descending)
        results.sort(key=lambda x: x["overall_match"], reverse=True)
        return results

    def _calculate_experience_years(self, period: str) -> float:
        """Calculate years of experience from a period string"""
        try:
            parts = period.split("-")
            if len(parts) != 2:
                return 0

            start = parts[0].strip()
            end = parts[1].strip()

            # Handle 'Present'
            if end.lower() == "present":
                import datetime

                end_year = datetime.datetime.now().year
            else:
                end_year = int(end.split()[0])

            start_year = int(start.split()[0])

            return end_year - start_year
        except Exception:
            return 0

    def _determine_highest_education(self, education: List[Dict[str, Any]]) -> str:
        """Determine highest education level from education entries"""
        education_levels = {
            "phd": 5,
            "doctorate": 5,
            "ph.d": 5,
            "master": 4,
            "mba": 4,
            "m.s.": 4,
            "m.a.": 4,
            "bachelor": 3,
            "b.s.": 3,
            "b.a.": 3,
            "associate": 2,
            "diploma": 1,
            "certificate": 0,
        }

        highest_level = ""
        highest_score = -1

        for edu in education:
            degree = edu.degree.lower()
            for level, score in education_levels.items():
                if level in degree and score > highest_score:
                    highest_score = score
                    highest_level = edu.degree

        return highest_level

    def _check_education_match(self, degree: str, required_level: str) -> bool:
        """Check if a degree matches or exceeds the required education level"""
        education_levels = {
            "phd": 5,
            "doctorate": 5,
            "ph.d": 5,
            "master": 4,
            "mba": 4,
            "m.s.": 4,
            "m.a.": 4,
            "bachelor": 3,
            "b.s.": 3,
            "b.a.": 3,
            "associate": 2,
            "diploma": 1,
            "certificate": 0,
        }

        degree_score = -1
        for level, score in education_levels.items():
            if level in degree.lower():
                degree_score = max(degree_score, score)

        required_score = -1
        for level, score in education_levels.items():
            if level in required_level.lower():
                required_score = max(required_score, score)

        return degree_score >= required_score
