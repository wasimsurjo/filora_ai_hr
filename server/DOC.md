# CV Processing API Documentation
This API is a comprehensive CV/resume processing system that:
Extracts structured data from uploaded CVs using both rule-based parsing and LLM analysis
Allows searching and filtering CVs by skills and other criteria
Enables comparison between multiple candidates
Matches candidates against job requirements
Provides a chat interface to query information about candidates
Manages CV storage, retrieval, and deletion
The system combines traditional NLP techniques with modern LLM capabilities to extract meaningful information from unstructured resume text.


## Endpoints

### 1. POST /upload_cv
Uploads and processes a CV document.

Input:
- file: PDF or DOCX file (multipart/form-data)

Output:
{
  "cv_id": "string",
  "message": "string",
  "cv_data": {
    "personal_info": {
      "email": "string",
      "phone": "string",
      "names": ["string"]
    },
    "education": [{
      "degree": "string",
      "institution": "string",
      "period": "string",
      "gpa": "string"
    }],
    "work_experience": [{
      "company": "string",
      "position": "string",
      "period": "string",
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
}

### 2. GET /cv/{cv_id}
Retrieves processed CV data by ID.

Input:
- cv_id: string (path parameter)

Output:
{
  "cv_data": {
    // Same structure as upload_cv response
  }
}

### 3. DELETE /cv/{cv_id}
Deletes a processed CV.

Input:
- cv_id: string (path parameter)

Output:
{
  "message": "CV with ID {cv_id} deleted successfully"
}

### 4. POST /query_cvs?query={query}
Queries processed CVs using natural language.

Input:
- query: string (query parameter)
- Request body: List of CV IDs as JSON array

Output:
{
  "response": "string",
  "relevant_info": {
    // Extracted relevant information
  }
}

### 5. POST /search_by_skills
Searches CVs by skills.

Input:
{
  "skills": ["string"],
  "cv_ids": ["string"] // Optional
}

Output:
{
  "results": [{
    "cv_id": "string",
    "name": "string",
    "match_percentage": number,
    "matched_skills": ["string"]
  }]
}

### 6. POST /compare_candidates
Compares multiple candidates based on their CVs.

Input:
- List of CV IDs as JSON array

Output:
{
  "experience_comparison": {
    "candidate_name": number // Years of experience
  },
  "education_comparison": {
    "education_level": ["candidate_name"]
  },
  "skill_comparison": {
    "skill_name": ["candidate_name"]
  }
}

### 7. POST /match_job
Matches CVs against job requirements.

Input:
{
  "requirements": {
    "required_skills": ["string"],
    "preferred_skills": ["string"],
    "min_experience": number,
    "education_level": "string"
  },
  "cv_ids": ["string"] // Optional
}

Output:
{
  "matches": [{
    "cv_id": "string",
    "name": "string",
    "overall_match": number,
    "required_skills_match": number,
    "preferred_skills_match": number,
    "experience_match": boolean,
    "education_match": boolean,
    "matched_required_skills": ["string"],
    "matched_preferred_skills": ["string"]
  }]
}

### 8. POST /chat
Chat with CV data.

Input:
{
  "message": "string",
  "context_id": "string",
  "cv_ids": ["string"]
}

Output:
{
  "response": "string",
  "context_id": "string"
}