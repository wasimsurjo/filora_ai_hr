from pdfplumber import open as pdf_open
from docx import Document
import pytesseract
from PIL import Image
import io
import cv2
import numpy as np

class DocumentProcessor:
    def extract_text(self, file_path: str) -> str:
        """
        Extracts text from a document based on its file type.

        Args:
            file_path (str): The path to the document file.

        Returns:
            str: The extracted text from the document.
        """
        if file_path.endswith('.pdf'):
            return self._process_pdf(file_path)
        elif file_path.endswith(('.docx', '.doc')):
            return self._process_docx(file_path)
        elif file_path.endswith(('.png', '.jpg', '.jpeg')):
            return self._process_image(file_path)
            
    def _process_pdf(self, file_path: str) -> str:
        """
        Processes a PDF file to extract text.

        Args:
            file_path (str): The path to the PDF file.

        Returns:
            str: The extracted text from the PDF.
        """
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
        """
        Processes a DOCX file to extract text.

        Args:
            file_path (str): The path to the DOCX file.

        Returns:
            str: The extracted text from the DOCX.
        """
        doc = Document(file_path)
        return '\n'.join([para.text for para in doc.paragraphs])

    def _process_image(self, file_path: str) -> str:
        """
        Processes an image file to extract text using OCR.

        Args:
            file_path (str): The path to the image file.

        Returns:
            str: The extracted text from the image.
        """
        return self._ocr_image(Image.open(file_path))

    def _ocr_image(self, image: Image.Image) -> str:
        """
        Performs OCR on an image to extract text.

        Args:
            image (Image.Image): The image to perform OCR on.

        Returns:
            str: The extracted text from the image.
        """
        img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
        img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        return pytesseract.image_to_string(img)