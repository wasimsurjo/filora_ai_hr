from fastapi import APIRouter, HTTPException, UploadFile, File
from model.api import  CVData
from modules.doc_processor import DocumentProcessor
from typing import List
import logging
import os

msg_router = APIRouter()

@msg_router.post("/process_cvs", response_model=List[CVData])
async def process_cv_data(files: List[UploadFile] = File(...)):
    """Process multiple CV files."""
    try:
        processor = DocumentProcessor()
        results = []
        
        for file in files:
            temp_path = f"temp_{file.filename}"
            try:
                with open(temp_path, "wb") as buffer:
                    content = await file.read()
                    buffer.write(content)
                
                cv_text = processor._extract_from_file(temp_path)
                parsed_cv = processor.get_parsed_cv(cv_text)
                
                if parsed_cv:
                    results.append(parsed_cv)
                    
            except Exception as e:
                logging.error(f"Error processing {file.filename}: {e}")
            finally:
                # Cleanup
                if os.path.exists(temp_path):
                    os.remove(temp_path)
        
        if not results:
            raise HTTPException(
                status_code=404, 
                detail="No CVs were successfully processed"
            )
            
        return results
        
    except Exception as e:
        logging.error(f"Error processing CVs: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@msg_router.post("/analyze_cv", response_model=CVData)
async def analyze_single_cv(file: UploadFile = File(...)):
    """Analyze a single CV file."""
    try:
        processor = DocumentProcessor()
        temp_path = f"temp_{file.filename}"
        
        try:
            with open(temp_path, "wb") as buffer:
                content = await file.read()
                buffer.write(content)
            
            cv_text = processor._extract_from_file(temp_path)
            parsed_cv = processor.get_parsed_cv(cv_text)
            
            if not parsed_cv:
                raise HTTPException(
                    status_code=404, 
                    detail="Failed to analyze CV"
                )
                
            return parsed_cv
            
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        
    except Exception as e:
        logging.error(f"Error analyzing CV: {e}")
        raise HTTPException(status_code=500, detail=str(e))

