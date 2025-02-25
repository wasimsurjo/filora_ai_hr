from fastapi import APIRouter, HTTPException, UploadFile, File, Body, Request
from model.api import CVData, ChatRequest, ChatResponse
from modules.doc_processor import DocumentProcessor
from modules.query_processor import QueryProcessor
from typing import List, Dict, Any, Optional
import logging
import os
import uuid
from json import JSONDecodeError

msg_router = APIRouter()
document_processor = DocumentProcessor()
query_processor = QueryProcessor()

# Store processed CVs in memory (in a real app, use a database)
processed_cvs = {}


@msg_router.post("/process_cvs", response_model=List[CVData])
async def process_cv_data(files: List[UploadFile] = File(...)):
    """Process multiple CV files."""
    try:
        results = []
        cv_ids = []

        for file in files:
            temp_path = f"temp_{file.filename}"
            try:
                with open(temp_path, "wb") as buffer:
                    content = await file.read()
                    buffer.write(content)

                cv_text = document_processor._extract_from_file(temp_path)
                parsed_cv = document_processor.get_parsed_cv(cv_text)

                if parsed_cv:
                    # Generate a unique ID for this CV
                    cv_id = str(uuid.uuid4())
                    processed_cvs[cv_id] = parsed_cv
                    cv_ids.append(cv_id)

                    # Add the ID to the CV data for reference
                    results.append(parsed_cv)

            except Exception as e:
                logging.error(f"Error processing {file.filename}: {e}")
            finally:
                # Cleanup
                if os.path.exists(temp_path):
                    os.remove(temp_path)

        if not results:
            raise HTTPException(
                status_code=404, detail="No CVs were successfully processed"
            )

        return results

    except Exception as e:
        logging.error(f"Error processing CVs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@msg_router.post("/analyze_cv", response_model=CVData)
async def analyze_single_cv(file: UploadFile = File(...)):
    """Analyze a single CV file."""
    try:
        temp_path = f"temp_{file.filename}"

        try:
            with open(temp_path, "wb") as buffer:
                content = await file.read()
                buffer.write(content)

            cv_text = document_processor._extract_from_file(temp_path)
            parsed_cv = document_processor.get_parsed_cv(cv_text)

            if not parsed_cv:
                raise HTTPException(status_code=404, detail="Failed to analyze CV")

            # Generate a unique ID for this CV
            cv_id = str(uuid.uuid4())
            processed_cvs[cv_id] = parsed_cv

            return parsed_cv

        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    except Exception as e:
        logging.error(f"Error analyzing CV: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@msg_router.post("/query_cvs")
async def query_cvs(query: str, cv_ids: List[str]):
    """Query processed CVs using natural language"""
    try:
        # Get relevant CV data
        cvs = []
        for cv_id in cv_ids:
            if cv_id in processed_cvs:
                cvs.append(processed_cvs[cv_id])
            else:
                logging.warning(f"CV with ID {cv_id} not found")

        if not cvs:
            raise HTTPException(
                status_code=404, detail="No valid CVs found for the provided IDs"
            )

        # Process query
        results = query_processor.process_query(query, cvs)

        return results
    except Exception as e:
        logging.error(f"Error querying CVs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@msg_router.post("/search_by_skills")
async def search_by_skills(request: Request):
    """Search CVs by skills with improved error handling"""
    try:
        # Parse request body manually to handle different formats
        body = await request.json()

        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Invalid request body format")

        skills = body.get("skills", [])
        cv_ids = body.get("cv_ids", [])

        if not skills:
            raise HTTPException(status_code=400, detail="Skills are required")

        # Get CVs to search
        cvs = []
        if cv_ids:
            for cv_id in cv_ids:
                if cv_id in processed_cvs:
                    cvs.append(processed_cvs[cv_id])
                else:
                    logging.warning(f"CV with ID {cv_id} not found")
        else:
            # If no CV IDs provided, search all CVs
            cvs = list(processed_cvs.values())

        if not cvs:
            raise HTTPException(
                status_code=404, detail="No valid CVs found for the search"
            )

        # Search by skills
        results = query_processor.search_by_skills(skills, cvs)

        return {"results": results}
    except JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON in request body")
    except Exception as e:
        logging.error(f"Error searching by skills: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@msg_router.post("/compare_candidates")
async def compare_candidates(request: Request):
    """Compare multiple candidates based on their CVs"""
    try:
        # Get CV IDs from request body
        body = await request.json()
        cv_ids = body if isinstance(body, list) else body.get("cv_ids", [])

        if len(cv_ids) < 2:
            raise HTTPException(
                status_code=400,
                detail="At least two CV IDs are required for comparison",
            )

        # Get CV data for the provided IDs
        cvs = []
        for cv_id in cv_ids:
            if cv_id in processed_cvs:
                cvs.append(processed_cvs[cv_id])
            else:
                logging.warning(f"CV with ID {cv_id} not found")

        if len(cvs) < 2:
            raise HTTPException(
                status_code=404,
                detail="At least two valid CVs are required for comparison",
            )

        # Compare candidates
        comparison = query_processor.compare_candidates(cv_ids, cvs)
        return comparison

    except JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON in request body")
    except Exception as e:
        logging.error(f"Error comparing candidates: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@msg_router.post("/match_job")
async def match_job_requirements(
    requirements: Dict[str, Any] = Body(...), cv_ids: Optional[List[str]] = None
):
    """Match CVs against job requirements"""
    try:
        # If no CV IDs provided, match against all processed CVs
        if cv_ids:
            cvs = [processed_cvs[cv_id] for cv_id in cv_ids if cv_id in processed_cvs]
        else:
            cvs = list(processed_cvs.values())

        if not cvs:
            raise HTTPException(
                status_code=404, detail="No valid CVs found for job matching"
            )

        # Validate requirements
        required_fields = ["required_skills"]
        missing_fields = [
            field for field in required_fields if field not in requirements
        ]

        if missing_fields:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required fields: {', '.join(missing_fields)}",
            )

        # Match CVs against job requirements
        results = query_processor.match_job_requirements(requirements, cvs)
        return {"matches": results}

    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error matching job requirements: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@msg_router.post("/chat", response_model=ChatResponse)
async def chat_with_cv_data(request: ChatRequest):
    """Chat with CV data using natural language"""
    try:
        # Get CV data for the provided IDs
        cvs = []
        if request.cv_ids:
            for cv_id in request.cv_ids:
                if cv_id in processed_cvs:
                    cvs.append(processed_cvs[cv_id])
                else:
                    logging.warning(f"CV with ID {cv_id} not found")

        # Process the chat message
        chat_manager = query_processor.chat_manager

        # Get or create chat context
        context_id, _ = chat_manager.get_or_create_context(request.context_id)

        # Add CVs to context if provided
        for cv in cvs:
            chat_manager.add_cv_to_context(context_id, cv)

        # Process the message
        context_id, response = chat_manager.process_message(request.message, context_id)

        return ChatResponse(message=response, context_id=context_id)

    except Exception as e:
        logging.error(f"Error in chat: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@msg_router.get("/list_cvs")
async def list_processed_cvs():
    """List all processed CVs with their IDs"""
    try:
        cv_list = []

        for cv_id, cv_data in processed_cvs.items():
            name = (
                ", ".join(cv_data.personal_info.names)
                if cv_data.personal_info.names
                else "Unknown"
            )

            cv_list.append(
                {
                    "id": cv_id,
                    "name": name,
                    "email": cv_data.personal_info.email,
                    "skills_count": sum(
                        len(skills) for skills in cv_data.skills.__dict__.values()
                    ),
                    "experience_count": len(cv_data.work_experience),
                }
            )

        return {"cvs": cv_list}

    except Exception as e:
        logging.error(f"Error listing CVs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@msg_router.delete("/cv/{cv_id}")
async def delete_cv(cv_id: str):
    """Delete a processed CV by ID"""
    try:
        if cv_id in processed_cvs:
            del processed_cvs[cv_id]
            return {"message": f"CV with ID {cv_id} deleted successfully"}
        else:
            raise HTTPException(status_code=404, detail=f"CV with ID {cv_id} not found")

    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deleting CV: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@msg_router.get("/cv/{cv_id}", response_model=CVData)
async def get_cv(cv_id: str):
    """Retrieve a processed CV by ID"""
    try:
        if cv_id in processed_cvs:
            return processed_cvs[cv_id]
        else:
            raise HTTPException(status_code=404, detail=f"CV with ID {cv_id} not found")
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error retrieving CV: {e}")
        raise HTTPException(status_code=500, detail=str(e))
