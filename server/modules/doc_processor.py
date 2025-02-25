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
from model.api import (
    CVData,
    PersonalInfo,
    EducationEntry,
    WorkExperienceEntry,
    SkillsData,
)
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

        allowed_extensions = (".pdf", ".docx", ".doc", ".png", ".jpg", ".jpeg")
        if not file_path.lower().endswith(allowed_extensions):
            raise DocumentProcessingError(
                f"Unsupported file type. Supported: {allowed_extensions}"
            )

        try:
            if file_path.endswith(".pdf"):
                return self._process_pdf(file_path)
            elif file_path.endswith((".docx", ".doc")):
                return self._process_docx(file_path)
            elif file_path.endswith((".png", ".jpg", ".jpeg")):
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
            return "\n".join([para.text for para in doc.paragraphs])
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
                logging.warning(
                    "Low resolution image detected, OCR results may be poor"
                )
                # Resize image for better OCR
                img_array = cv2.resize(
                    img_array, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC
                )

            img = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]

            # Configure Tesseract for better results
            custom_config = r"--oem 3 --psm 6"
            text = pytesseract.image_to_string(img, config=custom_config)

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
            education=[
                EducationEntry(**entry) for entry in self._extract_education(text)
            ],
            work_experience=[
                WorkExperienceEntry(**entry)
                for entry in self._extract_work_experience(text)
            ],
            skills=SkillsData(**self._extract_skills(text)),
            projects=self._extract_projects(text),
            certifications=self._extract_certifications(text),
        )

    def _merge_parsing_results(self, rule_based: CVData, llm_based: CVData) -> CVData:
        """Merges results from both parsing approaches."""
        try:
            merged_personal_info = PersonalInfo(
                email=llm_based.personal_info.email or rule_based.personal_info.email,
                phone=llm_based.personal_info.phone or rule_based.personal_info.phone,
                names=list(
                    set(llm_based.personal_info.names + rule_based.personal_info.names)
                ),
            )

            merged_education = self._merge_education_entries(
                rule_based.education, llm_based.education
            )

            merged_work = self._merge_work_experience(
                rule_based.work_experience, llm_based.work_experience
            )

            merged_skills = self._merge_skills(rule_based.skills, llm_based.skills)

            return CVData(
                personal_info=merged_personal_info,
                education=merged_education,
                work_experience=merged_work,
                skills=merged_skills,
                projects=list(set(llm_based.projects + rule_based.projects)),
                certifications=list(
                    set(llm_based.certifications + rule_based.certifications)
                ),
            )
        except Exception as e:
            logging.error(f"Error merging parsing results: {e}")
            return rule_based

    def _merge_education_entries(
        self, rule_based: List[EducationEntry], llm_based: List[EducationEntry]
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
            key=lambda x: x.period.split("-")[0] if x.period else "0000",
            reverse=True,
        )

    def _merge_work_experience(
        self,
        rule_based: List[WorkExperienceEntry],
        llm_based: List[WorkExperienceEntry],
    ) -> List[WorkExperienceEntry]:
        """Merges work experience entries with intelligent deduplication."""
        merged = []
        seen = set()

        for entry in llm_based + rule_based:
            key = f"{entry.company}:{entry.position}:{entry.period}"
            if key not in seen:
                seen.add(key)
                existing = next(
                    (
                        e
                        for e in merged
                        if e.company == entry.company and e.position == entry.position
                    ),
                    None,
                )
                if existing:
                    existing.responsibilities = list(
                        set(existing.responsibilities + entry.responsibilities)
                    )
                    existing.achievements = list(
                        set(existing.achievements + entry.achievements)
                    )
                else:
                    merged.append(entry)

        return sorted(
            merged,
            key=lambda x: x.period.split("-")[0] if x.period else "0000",
            reverse=True,
        )

    def _merge_skills(
        self, rule_based: SkillsData, llm_based: SkillsData
    ) -> SkillsData:
        """Merges skills with category validation and deduplication."""
        merged = SkillsData()

        for category in [
            "technical",
            "soft_skills",
            "languages",
            "tools",
            "frameworks",
            "databases",
        ]:
            rule_skills = getattr(rule_based, category, [])
            llm_skills = getattr(llm_based, category, [])

            combined_skills = list(set(rule_skills + llm_skills))

            validated_skills = self._validate_skills_category(combined_skills, category)

            setattr(merged, category, validated_skills)

        return merged

    def _validate_skills_category(self, skills: List[str], category: str) -> List[str]:
        """Validates skills against their intended category with improved pattern matching."""
        category_patterns = {
            "technical": r"\b(Python|Java|C\+\+|JavaScript|TypeScript|Ruby|PHP|Go|Rust|Swift|Kotlin|Scala|R|MATLAB|Perl|Shell|Bash|PowerShell|HTML|CSS|SQL|NoSQL)\b",
            "soft_skills": r"\b(leadership|communication|teamwork|management|problem.?solving|critical.?thinking|time.?management|adaptability|creativity|collaboration|negotiation|presentation|conflict.?resolution)\b",
            "languages": r"\b(English|Spanish|French|German|Italian|Portuguese|Russian|Mandarin|Cantonese|Japanese|Korean|Arabic|Hindi|Bengali|Urdu|Dutch|Swedish|Norwegian|Finnish|Danish|Greek|Turkish)\b",
            "tools": r"\b(Git|GitHub|GitLab|Bitbucket|Docker|Kubernetes|Jenkins|CircleCI|Travis|JIRA|Confluence|Trello|Asana|Slack|VS Code|Visual Studio|IntelliJ|PyCharm|Eclipse|Atom|Sublime|Postman|Swagger|Figma|Sketch)\b",
            "frameworks": r"\b(React|Angular|Vue|Svelte|Next\.js|Nuxt\.js|Django|Flask|FastAPI|Spring|Laravel|Express|Rails|ASP\.NET|Symfony|Bootstrap|Tailwind|Material-UI|jQuery|Node\.js|TensorFlow|PyTorch|Keras|Scikit-learn)\b",
            "databases": r"\b(MySQL|PostgreSQL|SQLite|Oracle|SQL Server|MongoDB|Cassandra|Redis|Elasticsearch|DynamoDB|Firebase|Firestore|Neo4j|CouchDB|MariaDB|Snowflake|BigQuery|Redshift)\b",
        }

        # Add more comprehensive aliases
        aliases = {
            "technical": {
                "coding",
                "programming",
                "development",
                "software",
                "scripting",
                "algorithm",
                "computation",
                "data science",
                "machine learning",
                "ai",
                "artificial intelligence",
                "backend",
                "frontend",
                "fullstack",
                "web development",
                "mobile development",
            },
            "soft_skills": {
                "interpersonal",
                "organizational",
                "leadership",
                "project management",
                "team building",
                "mentoring",
                "coaching",
                "public speaking",
                "writing",
                "analytical",
                "strategic",
                "planning",
            },
            "languages": {
                "native",
                "fluent",
                "bilingual",
                "multilingual",
                "proficient",
                "conversational",
                "business level",
                "mother tongue",
            },
            "tools": {
                "editor",
                "platform",
                "suite",
                "environment",
                "ide",
                "version control",
                "ci/cd",
                "continuous integration",
                "deployment",
                "testing",
                "monitoring",
                "analytics",
            },
            "frameworks": {
                "library",
                "platform",
                "sdk",
                "toolkit",
                "api",
                "stack",
                "environment",
                "ecosystem",
            },
            "databases": {
                "db",
                "database",
                "storage",
                "data warehouse",
                "data lake",
                "data store",
                "nosql",
                "sql",
                "relational",
                "document store",
            },
        }

        if category not in category_patterns:
            return skills

        pattern = category_patterns[category]
        validated = []

        for skill in skills:
            # Skip entries that are clearly not skills
            if len(skill) > 100 or not skill.strip():
                continue

            # Check against pattern
            if re.search(pattern, skill, re.IGNORECASE):
                validated.append(skill)
                continue

            # Check against aliases
            if any(alias in skill.lower() for alias in aliases.get(category, set())):
                validated.append(skill)
                continue

            # For technical skills, also check for common programming patterns
            if category == "technical" and re.search(
                r"\b[A-Z][a-z]*(?:\+\+|#|\.js|\.NET)\b", skill
            ):
                validated.append(skill)
                continue

        return sorted(list(set(validated)))

    def _extract_personal_info(self, text: str) -> dict:
        """Extracts personal info with error handling."""
        try:
            email = re.search(
                r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text
            )
            phone = re.search(
                r"\b(?:\+?\d{1,3})?[-.\s]??\(?\d{1,4}?\)?[-.\s]??\d{1,4}[-.\s]??\d{1,9}\b",
                text,
            )

            doc = nlp(text)
            names = [ent.text for ent in doc.ents if ent.label_ == "PERSON"]

            return {
                "email": email.group() if email else "",
                "phone": phone.group() if phone else "",
                "names": names if names else [],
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
            re.DOTALL | re.IGNORECASE,
        )

        if education_section:
            education_text = education_section.group(2)
            entries = re.split(r"\n(?=[A-Z])", education_text)

            for entry in entries:
                if not entry.strip():
                    continue

                education_entry = {
                    "degree": "",
                    "institution": "",
                    "period": "",
                    "gpa": "",
                    "achievements": [],
                }

                degree_match = re.search(
                    r"(Bachelor|Master|PhD|B\.S\.|M\.S\.|M\.B\.A|B\.A\.|M\.A\.).+?(?=\n|$)",
                    entry,
                    re.IGNORECASE,
                )
                if degree_match:
                    education_entry["degree"] = degree_match.group(0).strip()

                institution_match = re.search(
                    r"(University|College|Institute|School).+?(?=\n|$)",
                    entry,
                    re.IGNORECASE,
                )
                if institution_match:
                    education_entry["institution"] = institution_match.group(0).strip()

                period_match = re.search(
                    r"((19|20)\d{2})\s*-\s*((19|20)\d{2}|Present)", entry, re.IGNORECASE
                )
                if period_match:
                    education_entry["period"] = period_match.group(0).strip()

                gpa_match = re.search(r"GPA:?\s*\d\.\d{1,2}", entry, re.IGNORECASE)
                if gpa_match:
                    education_entry["gpa"] = gpa_match.group(0).strip()

                achievements = re.findall(r"[-•]\s*(.+?)(?=[-•]|$)", entry)
                education_entry["achievements"] = [
                    ach.strip() for ach in achievements if ach.strip()
                ]

                education_data.append(education_entry)

        return education_data

    def _extract_work_experience(self, text: str) -> List[dict]:
        """Extracts work experience with improved pattern recognition."""
        work_experience = []
        
        # Look for work experience section with multiple patterns
        experience_section = re.search(
            r"(?:Work Experience|Professional Experience|Employment|Career History|Experience)(.*?)(?:Education|Skills|Projects|Certifications|$)",
            text,
            re.DOTALL | re.IGNORECASE,
        )
        
        if experience_section:
            experience_text = experience_section.group(1)
            
            # Split by job entries - look for company/position patterns
            job_entries = re.split(
                r"\n(?=(?:[A-Z][a-zA-Z0-9\s&,.]+|[A-Z][a-z]+\s+[A-Z][a-z]+)(?:,|\s+at|\s+\||\.|\s+-\s+|\s+\(\d{4}))",
                experience_text
            )
            
            for entry in job_entries:
                if not entry.strip() or len(entry.strip()) < 20:  # Skip short entries
                    continue
                    
                # Extract company name with improved patterns
                company_match = re.search(
                    r"(?:at|with|for|@)?\s*([A-Z][A-Za-z0-9\s&,.]+?)(?:,|\n|\s-\s|\s\(|\s\||$)",
                    entry
                )
                
                # Extract position with comprehensive job title patterns
                position_match = re.search(
                    r"((?:Senior|Junior|Lead|Chief|Principal|Staff)?\s*(?:Software|Systems|Data|Web|Cloud|DevOps|Full Stack|Frontend|Backend|Mobile|UI/UX|Product|Project|Program|Technical|IT|HR|Marketing|Sales|Financial|Business|Operations)?\s*(?:Developer|Engineer|Manager|Analyst|Consultant|Director|Specialist|Lead|Architect|Designer|Administrator|Coordinator|Officer|Associate|Intern|Scientist|Researcher))",
                    entry,
                    re.IGNORECASE
                )
                
                # Extract period with normalized date formats
                period_match = re.search(
                    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}\s*(?:-|–|to)\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}\s*(?:-|–|to)\s*Present|\d{4}\s*(?:-|–|to)\s*\d{4}|\d{4}\s*(?:-|–|to)\s*Present|\d{2}/\d{4}\s*(?:-|–|to)\s*\d{2}/\d{4}|\d{2}/\d{4}\s*(?:-|–|to)\s*Present)",
                    entry,
                    re.IGNORECASE
                )
                
                # Extract location
                location_match = re.search(
                    r"(?:in|at)\s+([A-Z][A-Za-z\s,]+(?:,\s*[A-Z]{2})?)",
                    entry
                )
                
                # Extract responsibilities and achievements
                responsibilities = []
                achievements = []
                
                # Look for bullet points with various markers
                bullet_points = re.findall(r"[•*\-●■◆○◦➢➤▶►]\s*(.*?)(?=[•*\-●■◆○◦➢➤▶►]|\n\n|$)", entry)
                
                # If no bullet points found, try to extract sentences
                if not bullet_points:
                    sentences = re.findall(r"([A-Z][^.!?]*[.!?])", entry)
                    bullet_points = [s.strip() for s in sentences if len(s.strip()) > 20]
                
                for point in bullet_points:
                    point = point.strip()
                    if not point:
                        continue
                        
                    # Classify as achievement or responsibility
                    if re.search(
                        r"(increased|decreased|improved|reduced|achieved|won|delivered|completed|launched|implemented|created|developed|designed|led|managed|%|\d+\s*%|saved|generated|revenue|profit|growth|success|award)",
                        point,
                        re.IGNORECASE
                    ):
                        achievements.append(point)
                    else:
                        responsibilities.append(point)
                
                # If no company found, try to extract from the position
                company = ""
                if company_match:
                    company = company_match.group(1).strip()
                elif position_match and "at" in entry:
                    company_from_pos = re.search(
                        r"at\s+([A-Z][A-Za-z0-9\s&,.]+)(?:,|\n|\s-\s|\s\(|\s\||$)",
                        entry,
                    )
                    if company_from_pos:
                        company = company_from_pos.group(1).strip()
                
                # Create work experience entry
                work_entry = {
                    "company": company,
                    "position": position_match.group(1).strip() if position_match else "",
                    "period": period_match.group(1).strip() if period_match else "",
                    "location": location_match.group(1).strip() if location_match else "",
                    "responsibilities": responsibilities,
                    "achievements": achievements,
                }
                
                # Only add if we have at least company or position
                if work_entry["company"] or work_entry["position"]:
                    work_experience.append(work_entry)
        
        return work_experience

    def _extract_skills(self, text: str) -> dict:
        """Enhanced skills extraction with categorization."""
        skills_categories = {
            "technical": [],
            "soft_skills": [],
            "languages": [],
            "tools": [],
            "frameworks": [],
            "databases": [],
            "methodologies": [],
        }
        skills_section = re.search(
            r"(Skills|Technical Skills|Competencies)(.*?)(Experience|Education|Projects|Certifications|$)",
            text,
            re.DOTALL | re.IGNORECASE,
        )

        if skills_section:
            skills_text = skills_section.group(2)

            category_patterns = {
                "technical": r"(Python|Java|C\+\+|JavaScript|Ruby|PHP|Swift|Kotlin|Go|Rust)",
                "soft_skills": r"(Leadership|Communication|Teamwork|Problem.?solving|Critical.?thinking|Time.?management)",
                "languages": r"(English|Spanish|French|German|Mandarin|Japanese|Korean|Arabic)",
                "tools": r"(Git|Docker|Jenkins|JIRA|Confluence|VS Code|IntelliJ|Eclipse)",
                "frameworks": r"(React|Angular|Vue|Django|Flask|Spring|Laravel|Express)",
                "databases": r"(MySQL|PostgreSQL|MongoDB|Oracle|SQL Server|Redis|Cassandra)",
                "methodologies": r"(Agile|Scrum|Kanban|Waterfall|DevOps|CI/CD|TDD|BDD)",
            }

            for category, pattern in category_patterns.items():
                matches = re.findall(pattern, skills_text, re.IGNORECASE)
                skills_categories[category].extend([match.strip() for match in matches])

            additional_skills = re.findall(
                r"[-•,]\s*([^,•-]+?)(?=[-•,]|$)", skills_text
            )

            for skill in additional_skills:
                skill = skill.strip()
                if not skill:
                    continue

                if any(
                    skill in category_skills
                    for category_skills in skills_categories.values()
                ):
                    continue

                if re.search(r"\b(ing|tion|ship|ity)\b", skill, re.IGNORECASE):
                    skills_categories["soft_skills"].append(skill)
                elif re.search(r"\b(\.js|\.py|\.java|\.net)\b", skill, re.IGNORECASE):
                    skills_categories["technical"].append(skill)
                elif re.search(r"\b(tool|suite|ide)\b", skill, re.IGNORECASE):
                    skills_categories["tools"].append(skill)
                else:
                    skills_categories["technical"].append(skill)

            for category in skills_categories:
                skills_categories[category] = sorted(
                    list(set(skills_categories[category]))
                )

        return skills_categories

    def _extract_projects(self, text: str) -> List[str]:
        """Extracts projects with improved pattern recognition."""
        projects = []

        # Look for projects section with multiple patterns
        projects_section = re.search(
            r"(Projects|Personal Projects|Side Projects|Portfolio|GitHub Projects)(.*?)(Work Experience|Education|Skills|Certifications|$)",
            text,
            re.DOTALL | re.IGNORECASE,
        )

        if projects_section:
            projects_text = projects_section.group(2)

            # Extract project entries with better pattern recognition
            project_entries = re.split(
                r"\n(?=[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s*[:|]\s*|\n[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s*-\s*)",
                projects_text,
            )

            for entry in project_entries:
                entry = entry.strip()
                if entry and len(entry) > 10:  # Minimum length to avoid fragments
                    # Extract just the project name if possible
                    project_name = re.search(r"^([A-Za-z0-9\s]+)(?::|–|-|\n)", entry)
                    if project_name:
                        projects.append(project_name.group(1).strip())
                    else:
                        # Limit to first 100 chars to avoid including entire descriptions
                        projects.append(
                            entry[:100] + ("..." if len(entry) > 100 else "")
                        )

        # If no projects found in dedicated section, look for GitHub/GitLab links
        if not projects:
            github_projects = re.findall(
                r"(?:github\.com|gitlab\.com)/[a-zA-Z0-9_-]+/([a-zA-Z0-9_-]+)", text
            )

            for project in github_projects:
                projects.append(project.replace("-", " ").title())

        # Also look for project keywords in the text
        if not projects:
            project_keywords = re.findall(
                r"(?:Developed|Created|Built|Implemented|Designed|Launched)\s+(?:a|an)\s+([A-Za-z0-9\s]+?(?:application|app|website|system|platform|tool|solution|framework|library))",
                text,
                re.IGNORECASE,
            )

            for keyword in project_keywords:
                if keyword.strip() and len(keyword.strip()) > 5:
                    projects.append(keyword.strip())

        return projects

    def _extract_certifications(self, text: str) -> List[str]:
        """Extracts certifications with improved pattern recognition."""
        certifications = []

        # Look for certifications section with multiple patterns
        cert_section = re.search(
            r"(Certifications|Certificates|Professional Certifications|Credentials|Qualifications)(.*?)(Work Experience|Education|Skills|Projects|$)",
            text,
            re.DOTALL | re.IGNORECASE,
        )

        if cert_section:
            cert_text = cert_section.group(2)

            # Extract certification entries with improved pattern
            cert_entries = re.findall(
                r"[•*\-●■◆○◦➢➤▶►]?\s*([A-Za-z0-9\s\-']+(?:Certification|Certificate|Certified|Credential|CCNA|AWS|Azure|Google|Oracle|Microsoft|CompTIA|PMP|CISSP|CISA|Scrum|Agile|Professional|Specialist|Associate|Expert|Practitioner)[A-Za-z0-9\s\-']*)",
                cert_text,
            )

            for entry in cert_entries:
                entry = entry.strip()
                if entry:
                    certifications.append(entry)

        # If no certifications found in dedicated section, look for common certification patterns
        if not certifications:
            common_certs = re.findall(
                r"((?:AWS|Azure|Google|Oracle|Microsoft|CompTIA|Cisco|ITIL|PMP|CISSP|CISA|CISM|CEH|CCNA|CCNP|MCSA|MCSE|CFA|CPA|Scrum|Agile|SAFe|PMI|TOGAF|PRINCE2|ISTQB|IIBA|CSM|CSPO|CSD|PSM|PSPO|ACP|Six Sigma|ITIL|COBIT)\s+[A-Za-z0-9\s\-']+(?:Certification|Certificate|Certified|Credential|Professional|Specialist|Associate|Expert|Practitioner)?)",
                text,
            )

            for cert in common_certs:
                certifications.append(cert.strip())

        # Also look for certification keywords
        if not certifications:
            cert_keywords = re.findall(
                r"(Certified\s+[A-Za-z0-9\s\-']+(?:Professional|Specialist|Associate|Expert|Practitioner))",
                text,
            )

            for keyword in cert_keywords:
                certifications.append(keyword.strip())

        return certifications
