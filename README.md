BACKEND:

# Document Processing Application

## Prerequisites

- Python 3.x
- Tesseract OCR

## Installation

1. Install Tesseract OCR:

\\\sudo apt update\\\
\\\sudo apt install tesseract-ocr\\\

2. Set up Python virtual environment:

Create virtual environment:
\\\python3 -m venv venv\\\

Activate virtual environment:
On Linux/Mac:
\\\source venv/bin/activate\\\

On Windows:
\\\.\venv\Scripts\activate\\\

3. Install dependencies:
\\\pip install -r requirements.txt\\\

4. Install spaCy model:
\\\python -m spacy download en_core_web_sm\\\

## Configuration

- Copy the `.env.example` to `.env` and update the `openai_api_key` with your OpenAI API key.
  
  ```plaintext
  openai_api_key="your-openai-api-key"
  ```

- The application uses a `.flake8` configuration file to ignore certain style checks and set the maximum line length to 120 characters.

- The `.gitignore` file is configured to ignore virtual environments, Python cache files, and other unnecessary files.

## Usage

To run the application, use the following command:
\\\uvicorn app:app --reload\\\


FRONTEND:

## Project setup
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

### Customize configuration
For more configuration options, see the [Vue CLI Configuration Reference](https://cli.vuejs.org/config/).

### Additional Notes
- Ensure that the backend server is running and accessible at the URL specified in `config.json`.
- The `.gitignore` file is configured to ignore common files and directories such as `node_modules`, `dist`, and local environment files.



