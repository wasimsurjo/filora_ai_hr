from pdfplumber import open as pdf_open
from docx import Document
import pytesseract
from PIL import Image
import cv2
import numpy as np
import os
import re
import logging
from pprint import pprint
import spacy

nlp = spacy.load("en_core_web_sm")

class DocumentProcessor:
    def get_parsed_cv_data(self, file_path: str) -> str:
        """
        Extracts text from a document or all documents in a directory based on file type.
        """
        if os.path.isdir(file_path):
            texts = []
            for filename in os.listdir(file_path):
                full_path = os.path.join(file_path, filename)
                if os.path.isfile(full_path):
                    logging.info("Extracting text from %s", full_path)
                    cv_text = self._extract_from_file(full_path)
                    # logging.info("Extracted text: %s", cv_text)
                    texts.append(self.get_parsed_cv(cv_text))
        else:
            cv_text = self._extract_from_file(file_path)
            texts.append(self.get_parsed_cv(cv_text))
        
        return texts

    def _extract_from_file(self, file_path: str) -> str:
        """Extracts text from a single document based on its file type."""
        if file_path.endswith('.pdf'):
            return self._process_pdf(file_path)
        elif file_path.endswith(('.docx', '.doc')):
            return self._process_docx(file_path)
        elif file_path.endswith(('.png', '.jpg', '.jpeg')):
            return self._process_image(file_path)
        return ""

    def _process_pdf(self, file_path: str) -> str:
        """Processes a PDF file to extract text."""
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

    def _process_docx(self, file_path: str) -> str:
        """Processes a DOCX file to extract text."""
        doc = Document(file_path)
        return '\n'.join([para.text for para in doc.paragraphs])

    def _process_image(self, file_path: str) -> str:
        """Processes an image file to extract text using OCR."""
        return self._ocr_image(Image.open(file_path))

    def _ocr_image(self, image: Image.Image) -> str:
        """Performs OCR on an image to extract text."""
        img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
        img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        return pytesseract.image_to_string(img)

    def get_parsed_cv(self, text: str) -> dict:
        """Parses the extracted text to identify and extract specific CV sections."""
        logging.info("Parsing CV....")
        parsed_data = {
            "personal_info": self._extract_personal_info(text),
            "education": self._extract_education(text),
            "work_experience": self._extract_work_experience(text),
            "skills": self._extract_skills(text),
            "projects": self._extract_projects(text),
            "certifications": self._extract_certifications(text),
        }
        pprint(parsed_data)
        return parsed_data

    def _extract_personal_info(self, text):
        """Extracts personal information from text."""
        email = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text)
        phone = re.search(r'\b(?:\+?\d{1,3})?[-.\s]??\(?\d{1,4}?\)?[-.\s]??\d{1,4}[-.\s]??\d{1,9}\b', text)
        
        doc = nlp(text)
        names = [ent.text for ent in doc.ents if ent.label_ == "PERSON"]
        
        return {
            "email": email.group() if email else "",
            "phone": phone.group() if phone else "",
            "names": names if names else ""
        }

    def _extract_education(self, text: str) -> str:
        """Extracts education section from text."""
        education_section = re.search(
            r"(Education|Academic Background)(.*?)(Experience|Skills|Projects|Certifications|$)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        return education_section.group(2).strip() if education_section else ""
    
    def _extract_work_experience(self, text: str) -> str:
        """Extracts work experience section from text."""
        experience_section = re.search(
            r"(Work Experience|Experience)(.*?)(Education|Skills|Projects|Certifications|$)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        return experience_section.group(2).strip() if experience_section else ""

    def _extract_skills(self, text: str) -> str:
        """Extracts skills section from text."""
        skills_section = re.search(
            r"(Skills|Competencies)(.*?)(Experience|Education|Projects|Certifications|$)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        return skills_section.group(2).strip() if skills_section else ""

    def _extract_projects(self, text):
        """Extracts projects section from text."""
        doc = nlp(text)
        project_keywords = {"project", "developed", "created", "implemented", "designed", "built"}
        projects = []

        for sent in doc.sents:
            if any(keyword in sent.text.lower() for keyword in project_keywords):
                projects.append(sent.text.strip())

        return projects if projects else ""

    def _extract_certifications(self, text):
        """Extracts certifications section from text."""
        doc = nlp(text)
        certification_keywords = {"certification", "certified", "course", "accreditation", "credential"}
        certifications = []

        for sent in doc.sents:
            if any(keyword in sent.text.lower() for keyword in certification_keywords):
                certifications.append(sent.text.strip())

        return certifications if certifications else ""