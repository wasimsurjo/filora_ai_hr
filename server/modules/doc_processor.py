from pprint import pprint
from model.exceptions import DocumentProcessingError
from pdfplumber import open as pdf_open
from docx import Document
import pytesseract
from PIL import Image
import cv2
import numpy as np
import os
import re
import logging
import spacy
from model.api import CVData, PersonalInfo, EducationEntry, WorkExperienceEntry, SkillsData
from typing import List, Optional
from modules.llm_analyzer import CVAnalyzer

nlp = spacy.load("en_core_web_sm")

class DocumentProcessor:
    def __init__(self):
        self.llm_analyzer = CVAnalyzer()

    def get_parsed_cv_data(self, file_path: str) -> List[CVData]:
        """
        Extracts text from a document or all documents in a directory based on file type.
        """
        try:
            texts = []
            if os.path.isdir(file_path):
                for filename in os.listdir(file_path):
                    full_path = os.path.join(file_path, filename)
                    if os.path.isfile(full_path):
                        try:
                            logging.info("Processing file: %s", full_path)
                            cv_text = self._extract_from_file(full_path)
                            texts.append(self.get_parsed_cv(cv_text))
                        except DocumentProcessingError as e:
                            logging.error("Failed to process %s: %s", full_path, e)
                            continue
            else:
                cv_text = self._extract_from_file(file_path)
                texts.append(self.get_parsed_cv(cv_text))
            
            return texts
        except Exception as e:
            logging.error("Unexpected error in get_parsed_cv_data: %s", e)
            raise DocumentProcessingError(f"Failed to process documents: {e}")

    def _extract_from_file(self, file_path: str) -> str:
        """Extracts text with file validation and error handling."""
        if not os.path.exists(file_path):
            raise DocumentProcessingError(f"File not found: {file_path}")

        allowed_extensions = ('.pdf', '.docx', '.doc', '.png', '.jpg', '.jpeg')
        if not file_path.lower().endswith(allowed_extensions):
            raise DocumentProcessingError(f"Unsupported file type. Supported: {allowed_extensions}")

        try:
            if file_path.endswith('.pdf'):
                return self._process_pdf(file_path)
            elif file_path.endswith(('.docx', '.doc')):
                return self._process_docx(file_path)
            elif file_path.endswith(('.png', '.jpg', '.jpeg')):
                return self._process_image(file_path)
        except Exception as e:
            raise DocumentProcessingError(f"Error processing {file_path}: {e}")
        
        return ""

    def _process_pdf(self, file_path: str) -> str:
        """Processes PDF file to extract text."""
        try:
            with pdf_open(file_path) as pdf:
                text = ""
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if not page_text: 
                        img = page.to_image(resolution=300).original
                        text += self._ocr_image(img)
                    else:
                        text += page_text
            return text
        except Exception as e:
            raise DocumentProcessingError(f"PDF processing error: {e}")

    def _process_docx(self, file_path: str) -> str:
        """Processes DOCX file to extract text."""
        try:
            doc = Document(file_path)
            return '\n'.join([para.text for para in doc.paragraphs])
        except Exception as e:
            raise DocumentProcessingError(f"DOCX processing error: {e}")

    def _process_image(self, file_path: str) -> str:
        """Processes image with error handling."""
        try:
            with Image.open(file_path) as img:
                return self._ocr_image(img)
        except Exception as e:
            raise DocumentProcessingError(f"Image processing error: {e}")

    def _ocr_image(self, image: Image.Image) -> str:
        """Performs OCR with quality checks to extract text from images."""
        try:
            img_array = np.array(image)
            if img_array.shape[0] < 500 or img_array.shape[1] < 500:
                logging.warning("Low resolution image detected, OCR results may be poor")

            img = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
            
            text = pytesseract.image_to_string(img)
            if not text.strip():
                logging.warning("OCR produced no text, possible image quality issues")
            return text
        except Exception as e:
            raise DocumentProcessingError(f"OCR processing error: {e}")

    def get_parsed_cv(self, text: str) -> Optional[CVData]:
        """Parses the extracted text using both rule-based and LLM approaches"""
        if not text:
            logging.warning("Empty text provided for CV parsing")
            return None

        try:
            rule_based_result = self._rule_based_parsing(text)
        
            llm_result = self.llm_analyzer.analyze_cv_with_retry(text)
            
            if not llm_result:
                logging.warning("LLM analysis failed, using rule-based results only")
                return rule_based_result
            
            return self._merge_parsing_results(rule_based_result, llm_result)
            
        except Exception as e:
            logging.error(f"Error parsing CV: {e}")
            raise DocumentProcessingError(f"Failed to parse CV: {e}")

    def _rule_based_parsing(self, text: str) -> CVData:
        """Original rule-based parsing logic"""
        return CVData(
            personal_info=PersonalInfo(**self._extract_personal_info(text)),
            education=[EducationEntry(**entry) for entry in self._extract_education(text)],
            work_experience=[WorkExperienceEntry(**entry) for entry in self._extract_work_experience(text)],
            skills=SkillsData(**self._extract_skills(text)),
            projects=self._extract_projects(text),
            certifications=self._extract_certifications(text)
        )
        
    def _merge_parsing_results(self, rule_based: CVData, llm_based: CVData) -> CVData:
        """Merges results from both parsing approaches."""
        try:
            merged_personal_info = PersonalInfo(
                email=llm_based.personal_info.email or rule_based.personal_info.email,
                phone=llm_based.personal_info.phone or rule_based.personal_info.phone,
                names=list(set(llm_based.personal_info.names + rule_based.personal_info.names))
            )

            merged_education = self._merge_education_entries(
                rule_based.education,
                llm_based.education
            )

            merged_work = self._merge_work_experience(
                rule_based.work_experience,
                llm_based.work_experience
            )

            merged_skills = self._merge_skills(
                rule_based.skills,
                llm_based.skills
            )

            return CVData(
                personal_info=merged_personal_info,
                education=merged_education,
                work_experience=merged_work,
                skills=merged_skills,
                projects=list(set(llm_based.projects + rule_based.projects)),
                certifications=list(set(llm_based.certifications + rule_based.certifications))
            )
        except Exception as e:
            logging.error(f"Error merging parsing results: {e}")
            return rule_based

    def _merge_education_entries(
        self, 
        rule_based: List[EducationEntry],
        llm_based: List[EducationEntry]
    ) -> List[EducationEntry]:
        """Merges education entries with deduplication and validation."""
        merged = []
        seen = set()

        for entry in llm_based + rule_based:
            key = f"{entry.institution}:{entry.degree}:{entry.period}"
            if key not in seen:
                seen.add(key)
                merged.append(entry)

        return sorted(
            merged,
            key=lambda x: x.period.split('-')[0] if x.period else '0000',
            reverse=True
        )

    def _merge_work_experience(
        self, 
        rule_based: List[WorkExperienceEntry], 
        llm_based: List[WorkExperienceEntry]
    ) -> List[WorkExperienceEntry]:
        """Merges work experience entries with intelligent deduplication."""
        merged = []
        seen = set()

        for entry in llm_based + rule_based:
            key = f"{entry.company}:{entry.position}:{entry.period}"
            if key not in seen:
                seen.add(key)
                existing = next(
                    (e for e in merged if e.company == entry.company and 
                     e.position == entry.position), 
                    None
                )
                if existing:
                    existing.responsibilities = list(set(
                        existing.responsibilities + entry.responsibilities
                    ))
                    existing.achievements = list(set(
                        existing.achievements + entry.achievements
                    ))
                else:
                    merged.append(entry)

        return sorted(
            merged,
            key=lambda x: x.period.split('-')[0] if x.period else '0000',
            reverse=True
        )

    def _merge_skills(
        self, 
        rule_based: SkillsData, 
        llm_based: SkillsData
    ) -> SkillsData:
        """Merges skills with category validation and deduplication."""
        merged = SkillsData()
        
        for category in ['technical', 'soft_skills', 'languages', 'tools', 
                        'frameworks', 'databases']:
            rule_skills = getattr(rule_based, category, [])
            llm_skills = getattr(llm_based, category, [])
            
            combined_skills = list(set(rule_skills + llm_skills))
        
            validated_skills = self._validate_skills_category(
                combined_skills, 
                category
            )
            
            setattr(merged, category, validated_skills)

        return merged

    def _validate_skills_category(
        self, 
        skills: List[str], 
        category: str
    ) -> List[str]:
        """Validates skills against their intended category."""
        category_patterns = {
            'technical': r'\b(Python|Java|C\+\+|JavaScript|Ruby|PHP|\.NET)\b',
            'soft_skills': r'\b(leadership|communication|teamwork|management)\b',
            'languages': r'\b(English|Spanish|French|German|Mandarin|Japanese)\b',
            'tools': r'\b(Git|Docker|Jenkins|JIRA|VS Code|IDE)\b',
            'frameworks': r'\b(React|Angular|Vue|Django|Flask|Spring)\b',
            'databases': r'\b(SQL|MySQL|PostgreSQL|MongoDB|Oracle|Redis)\b'
        }

        if category not in category_patterns:
            return skills

        pattern = category_patterns[category]
        validated = []
        
        for skill in skills:
            if re.search(pattern, skill, re.IGNORECASE) or \
               self._check_skill_aliases(skill, category):
                validated.append(skill)

        return sorted(validated)

    def _check_skill_aliases(self, skill: str, category: str) -> bool:
        """Checks skills against known aliases for each category."""
        aliases = {
            'technical': {'coding', 'programming', 'development', 'software'},
            'soft_skills': {'interpersonal', 'organizational', 'leadership'},
            'languages': {'native', 'fluent', 'bilingual'},
            'tools': {'editor', 'platform', 'suite'},
            'frameworks': {'library', 'platform', 'sdk'},
            'databases': {'db', 'database', 'storage'}
        }
        
        return any(alias in skill.lower() for alias in aliases.get(category, set()))

    def _extract_personal_info(self, text: str) -> dict:
        """Extracts personal info with error handling."""
        try:
            email = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text)
            phone = re.search(r'\b(?:\+?\d{1,3})?[-.\s]??\(?\d{1,4}?\)?[-.\s]??\d{1,4}[-.\s]??\d{1,9}\b', text)
            
            doc = nlp(text)
            names = [ent.text for ent in doc.ents if ent.label_ == "PERSON"]
            
            return {
                "email": email.group() if email else "",
                "phone": phone.group() if phone else "",
                "names": names if names else []
            }
        except Exception as e:
            logging.error("Error extracting personal info: %s", e)
            return {"email": "", "phone": "", "names": []}

    def _extract_education(self, text: str) -> List[dict]:
        """Enhanced education extraction with structured data."""
        education_data = []
        education_section = re.search(
            r"(Education|Academic Background)(.*?)(Experience|Skills|Projects|Certifications|$)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        
        if education_section:
            education_text = education_section.group(2)
            entries = re.split(r'\n(?=[A-Z])', education_text)
            
            for entry in entries:
                if not entry.strip():
                    continue
                    
                education_entry = {
                    'degree': '',
                    'institution': '',
                    'period': '',
                    'gpa': '',
                    'achievements': []
                }
                
                degree_match = re.search(
                    r'(Bachelor|Master|PhD|B\.S\.|M\.S\.|M\.B\.A|B\.A\.|M\.A\.).+?(?=\n|$)',
                    entry,
                    re.IGNORECASE
                )
                if degree_match:
                    education_entry['degree'] = degree_match.group(0).strip()
             
                institution_match = re.search(
                    r'(University|College|Institute|School).+?(?=\n|$)',
                    entry,
                    re.IGNORECASE
                )
                if institution_match:
                    education_entry['institution'] = institution_match.group(0).strip()
                
                period_match = re.search(
                    r'((19|20)\d{2})\s*-\s*((19|20)\d{2}|Present)',
                    entry,
                    re.IGNORECASE
                )
                if period_match:
                    education_entry['period'] = period_match.group(0).strip()
                
                gpa_match = re.search(r'GPA:?\s*\d\.\d{1,2}', entry, re.IGNORECASE)
                if gpa_match:
                    education_entry['gpa'] = gpa_match.group(0).strip()
        
                achievements = re.findall(r'[-•]\s*(.+?)(?=[-•]|$)', entry)
                education_entry['achievements'] = [ach.strip() for ach in achievements if ach.strip()]
                
                education_data.append(education_entry)
        
        return education_data

    def _extract_work_experience(self, text: str) -> List[dict]:
        """Enhanced work experience extraction with structured data."""
        experience_data = []
        experience_section = re.search(
            r"(Work Experience|Experience)(.*?)(Education|Skills|Projects|Certifications|$)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        
        if experience_section:
            experience_text = experience_section.group(2)
            entries = re.split(r'\n(?=[A-Z])', experience_text)
            
            for entry in entries:
                if not entry.strip():
                    continue
                    
                experience_entry = {
                    'company': '',
                    'position': '',
                    'period': '',
                    'location': '',
                    'responsibilities': [],
                    'achievements': []
                }
                
                company_match = re.search(
                    r'^([^•-].*?)(?=\n|\||$)',
                    entry.strip(),
                    re.MULTILINE
                )
                if company_match:
                    experience_entry['company'] = company_match.group(1).strip()
                
                # Extract position
                position_match = re.search(
                    r'(Senior|Junior|Lead|Manager|Engineer|Developer|Consultant|Analyst).+?(?=\n|\||$)',
                    entry,
                    re.IGNORECASE
                )
                if position_match:
                    experience_entry['position'] = position_match.group(0).strip()
                
                # Extract period
                period_match = re.search(
                    r'((19|20)\d{2})\s*-\s*((19|20)\d{2}|Present)',
                    entry,
                    re.IGNORECASE
                )
                if period_match:
                    experience_entry['period'] = period_match.group(0).strip()
                

                location_match = re.search(
                    r'([A-Z][a-z]+(?:[\s,]+[A-Z][a-z]+)*,\s*[A-Z]{2})',
                    entry
                )
                if location_match:
                    experience_entry['location'] = location_match.group(0).strip()
                
       
                bullet_points = re.findall(r'[-•]\s*(.+?)(?=[-•]|$)', entry)
                for point in bullet_points:
                    point = point.strip()
                    if any(keyword in point.lower() for keyword in ['achieved', 'increased', 'improved', 'reduced', 'awarded']):
                        experience_entry['achievements'].append(point)
                    else:
                        experience_entry['responsibilities'].append(point)
                
                experience_data.append(experience_entry)
        
        return experience_data

    def _extract_skills(self, text: str) -> dict:
        """Enhanced skills extraction with categorization."""
        skills_categories = {
            'technical': [],
            'soft_skills': [],
            'languages': [],
            'tools': [],
            'frameworks': [],
            'databases': [],
            'methodologies': []
        }        
        skills_section = re.search(
            r"(Skills|Technical Skills|Competencies)(.*?)(Experience|Education|Projects|Certifications|$)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        
        if skills_section:
            skills_text = skills_section.group(2)
            
            
            category_patterns = {
                'technical': r'(Python|Java|C\+\+|JavaScript|Ruby|PHP|Swift|Kotlin|Go|Rust)',
                'soft_skills': r'(Leadership|Communication|Teamwork|Problem.?solving|Critical.?thinking|Time.?management)',
                'languages': r'(English|Spanish|French|German|Mandarin|Japanese|Korean|Arabic)',
                'tools': r'(Git|Docker|Jenkins|JIRA|Confluence|VS Code|IntelliJ|Eclipse)',
                'frameworks': r'(React|Angular|Vue|Django|Flask|Spring|Laravel|Express)',
                'databases': r'(MySQL|PostgreSQL|MongoDB|Oracle|SQL Server|Redis|Cassandra)',
                'methodologies': r'(Agile|Scrum|Kanban|Waterfall|DevOps|CI/CD|TDD|BDD)'
            }
            
           
            for category, pattern in category_patterns.items():
                matches = re.findall(pattern, skills_text, re.IGNORECASE)
                skills_categories[category].extend([match.strip() for match in matches])
            
            additional_skills = re.findall(r'[-•,]\s*([^,•-]+?)(?=[-•,]|$)', skills_text)
            
            for skill in additional_skills:
                skill = skill.strip()
                if not skill:
                    continue
                
                if any(skill in category_skills for category_skills in skills_categories.values()):
                    continue
                
                if re.search(r'\b(ing|tion|ship|ity)\b', skill, re.IGNORECASE):
                    skills_categories['soft_skills'].append(skill)
                elif re.search(r'\b(\.js|\.py|\.java|\.net)\b', skill, re.IGNORECASE):
                    skills_categories['technical'].append(skill)
                elif re.search(r'\b(tool|suite|ide)\b', skill, re.IGNORECASE):
                    skills_categories['tools'].append(skill)
                else:
                    skills_categories['technical'].append(skill)
            
            for category in skills_categories:
                skills_categories[category] = sorted(list(set(skills_categories[category])))
        
        return skills_categories

    def _extract_projects(self, text):
        """Extracts projects section from text."""
        doc = nlp(text)
        project_keywords = {"project", "developed", "created", "implemented", "designed", "built"}
        projects = []

        for sent in doc.sents:
            if any(keyword in sent.text.lower() for keyword in project_keywords):
                projects.append(sent.text.strip())

        return projects

    def _extract_certifications(self, text):
        """Extracts certifications section from text."""
        doc = nlp(text)
        certification_keywords = {"certification", "certified", "course", "accreditation", "credential"}
        certifications = []

        for sent in doc.sents:
            if any(keyword in sent.text.lower() for keyword in certification_keywords):
                certifications.append(sent.text.strip())

        return certifications  