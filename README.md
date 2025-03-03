# Filora AI CV Analyzer 

## Project Summary

### What Filora AI Does
Filora AI is a sophisticated CV/resume analysis platform that leverages both rule-based parsing and AI-powered language models to extract structured information from resumes. The system offers:

1. Intelligent CV Parsing: Extracts personal information, education, work experience, skills, projects, and certifications from various document formats (PDF, DOCX, images)
2. Advanced Search Capabilities: Allows searching for candidates by specific skills, with percentage-based matching
3. Candidate Comparison: Provides side-by-side comparison of multiple candidates based on experience, education, and skills
4. Job Matching: Matches candidates against job requirements with detailed scoring on required/preferred skills, experience, and education
5. Conversational Interface: Offers a chat-based interface to query information about candidates and perform operations

### How It Can Be Used
Filora AI can be extended to create:
1. Automated Recruitment Platform: Build a complete recruitment system that automatically screens and ranks candidates
2. HR Analytics Tool: Extend the comparison features to generate insights about talent pools and skill gaps
3. Career Development System: Adapt it to analyze skills gaps between a person's CV and job requirements, suggesting training paths
4. Educational Institution Tool: Help universities match students with internships or job opportunities based on their skills
5. Freelancer Marketplace: Match freelancers with projects based on skill requirements
6. Internal Talent Management: Help large organizations discover internal talent for new projects or roles
7. Interview Preparation: Generate tailored interview questions based on CV analysis and job requirements

### Future Work:

1. Improve CV parsing:
   - Handle more complex document formats (e.g., scanned documents, multi-page resumes)
   - Extract information from non-standard sections (e.g., "References" page)
   - Enhance skill extraction by analyzing context and synonyms
   - Include more detailed project information (e.g., roles, responsibilities, technologies used)

2. Add more features to the search and comparison capabilities
3. Add more features to the job matching capabilities
4. Improve the chat interface:
   - Add more natural language processing capabilities
   - Implement context-aware responses
   - Include more complex query capabilities (e.g., "find candidates with experience in both Java and Python")


The modular architecture makes Filora AI highly extensible, allowing developers to build specialized HR tech solutions without starting from scratch. The combination of traditional NLP techniques with modern LLMs provides a robust foundation for accurate document understanding that can be applied across various HR and recruitment workflows.

## BACKEND:
```
cd server
```

### Install Tesseract OCR:

```
sudo apt update
```
```
sudo apt install tesseract-ocr
```

### Set up Python virtual environment:

Create virtual environment:
```
python3 -m venv venv
```

Activate virtual environment:
On Linux/Mac:
```
source venv/bin/activate
```

On Windows:
```
.\venv\Scripts\activate
```

### Install dependencies:
```
pip install -r requirements.txt
```

Install spaCy model:
```
python -m spacy download en_core_web_sm
```

## Configuration

- Copy the `.env.example` to `.env` and update the `openai_api_key` with your OpenAI API key.
  
  ```plaintext
  openai_api_key="your-openai-api-key"
  ```

- The application uses a `.flake8` configuration file to ignore certain style checks and set the maximum line length to 120 characters.

- The `.gitignore` file is configured to ignore virtual environments, Python cache files, and other unnecessary files.

## Usage

To run the application, use the following command:
```
uvicorn app:app --reload
```


## FRONTEND:

```
cd client
```

To set up the project, run the following command to install all necessary dependencies:
```
npm install
```

### Compiles and hot-reloads for development
To start the development server with hot-reloading, use:
```
npm run serve
```

### Compiles and minifies for production
To build the project for production, run:
```
npm run build
```

### Lints and fixes files
To lint the project files and automatically fix issues, execute:
```
npm run lint
```

### Project Structure
- **`src/`**: Contains the main application code.
  - **`components/`**: Vue components used in the application.
  - **`App.vue`**: The root component of the application.
  - **`main.js`**: The entry point of the application.
- **`public/`**: Contains static assets and the `index.html` file.
- **`config.json`**: Configuration file for API endpoints.

### Environment Variables
- The application uses a `config.json` file to store the API URL. Ensure the `FILORA_API_URL` is correctly set to point to your backend server.

### Deployment
To deploy the application, ensure you have built the project using `npm run build`. The output will be in the `dist/` directory, which can be served by any static file server.


### Additional Notes
- Ensure that the backend server is running and accessible at the URL specified in `config.json`.
- The `.gitignore` file is configured to ignore common files and directories such as `node_modules`, `dist`, and local environment files.


FORK and use as you want.
