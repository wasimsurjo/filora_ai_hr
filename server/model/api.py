from typing import List
from pydantic import BaseModel

class PersonalInfo(BaseModel):
    email: str = ""
    phone: str = ""
    names: List[str] = []

class EducationEntry(BaseModel):
    degree: str = ""
    institution: str = ""
    period: str = ""
    gpa: str = ""
    achievements: List[str] = []

class WorkExperienceEntry(BaseModel):
    company: str = ""
    position: str = ""
    period: str = ""
    location: str = ""
    responsibilities: List[str] = []
    achievements: List[str] = []

class SkillsData(BaseModel):
    technical: List[str] = []
    soft_skills: List[str] = []
    languages: List[str] = []
    tools: List[str] = []
    frameworks: List[str] = []
    databases: List[str] = []
    methodologies: List[str] = []

class CVData(BaseModel):
    personal_info: PersonalInfo
    education: List[EducationEntry]
    work_experience: List[WorkExperienceEntry]
    skills: SkillsData
    projects: List[str] = []
    certifications: List[str] = []

class WelcomeMessage(BaseModel):
    message: str

class ChatRequest(BaseModel):
    message: str
    context_id: str = None  # For maintaining conversation context

class ChatResponse(BaseModel):
    reply: str
    context_id: str = None  # Return context for next message
