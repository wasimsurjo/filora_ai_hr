import os
import sys
import logging
from pathlib import Path
import requests
import json
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def wait_for_server(url: str, timeout: int = 30) -> bool:
    """Wait for server to be ready"""
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            response = requests.get(f"{url}/health")
            if response.status_code == 200:
                return True
        except requests.exceptions.ConnectionError:
            time.sleep(1)
    return False

def test_cv_processing():
    """Test CV processing with files from data directory"""
    # API endpoint
    BASE_URL = "http://localhost:8000"
    
    # Get path to data directory
    data_dir = Path("data/sample_cvs")
    if not data_dir.exists():
        logging.error(f"Data directory not found: {data_dir}")
        logging.info("Creating data directory...")
        data_dir.mkdir(parents=True, exist_ok=True)
        logging.error("Please add CV files to the data/sample_cvs directory")
        return

    # Collect all CV files
    cv_files = []
    supported_extensions = ('.pdf', '.docx', '.doc', '.png', '.jpg', '.jpeg')
    
    for file_path in data_dir.rglob("*"):
        if file_path.suffix.lower() in supported_extensions:
            cv_files.append(file_path)

    if not cv_files:
        logging.error("No CV files found in data directory")
        return

    logging.info(f"Found {len(cv_files)} CV files to process")

    # Test single CV processing
    logging.info("\nTesting single CV processing:")
    for cv_file in cv_files[:1]:  # Test first CV
        test_single_cv(cv_file, f"{BASE_URL}/analyze_cv")

    # Test batch CV processing
    logging.info("\nTesting batch CV processing:")
    test_batch_cvs(cv_files[:3], f"{BASE_URL}/process_cvs")  # Process first 3 CVs

def test_single_cv(file_path, url):
    """Test processing of a single CV"""
    try:
        with open(file_path, 'rb') as f:
            files = {'file': (file_path.name, f.read())}  # Read file content first
            response = requests.post(url, files=files)
            
        if response.status_code == 200:
            result = response.json()
            logging.info(f"Successfully processed {file_path.name}")
            log_cv_data(result)
        else:
            logging.error(f"Failed to process {file_path.name}: {response.text}")
            
    except Exception as e:
        logging.error(f"Error processing {file_path.name}: {e}")

def test_batch_cvs(file_paths, url):
    """Test processing of multiple CVs"""
    try:
        files = []
        # Read all files first
        for file_path in file_paths:
            with open(file_path, 'rb') as f:
                content = f.read()
                files.append(('files', (file_path.name, content)))
                
        response = requests.post(url, files=files)
        
        if response.status_code == 200:
            results = response.json()
            logging.info(f"Successfully processed {len(results)} CVs")
            for i, result in enumerate(results):
                logging.info(f"\nResults for CV {i+1}:")
                log_cv_data(result)
        else:
            logging.error(f"Batch processing failed: {response.text}")
            
    except Exception as e:
        logging.error(f"Error in batch processing: {e}")

def log_cv_data(cv_data):
    """Log parsed CV data in a structured format"""
    logging.info("\nParsed CV Data:")
    logging.info("-" * 50)
    
    # Personal Info
    logging.info("Personal Information:")
    logging.info(f"Email: {cv_data['personal_info']['email']}")
    logging.info(f"Phone: {cv_data['personal_info']['phone']}")
    logging.info(f"Names: {', '.join(cv_data['personal_info']['names'])}")
    
    # Education
    logging.info("\nEducation:")
    for edu in cv_data['education']:
        logging.info(f"- {edu['degree']} at {edu['institution']} ({edu['period']})")
    
    # Work Experience
    logging.info("\nWork Experience:")
    for exp in cv_data['work_experience']:
        logging.info(f"- {exp['position']} at {exp['company']} ({exp['period']})")
        if exp['responsibilities']:
            logging.info("  Responsibilities:")
            for resp in exp['responsibilities'][:2]:  # Show first 2 responsibilities
                logging.info(f"  * {resp}")
    
    # Skills
    logging.info("\nSkills:")
    skills = cv_data['skills']
    for category in skills:
        if skills[category]:
            logging.info(f"- {category.replace('_', ' ').title()}: {', '.join(skills[category][:5])}")  # Show first 5 skills
    
    logging.info("-" * 50)

if __name__ == "__main__":
    test_cv_processing() 