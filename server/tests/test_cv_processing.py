import logging
from pathlib import Path
import requests
import time
import uuid

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)


def wait_for_server(url: str, timeout: int = 30) -> bool:
    """Wait for server to be ready"""
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            response = requests.get(f"{url}/health")
            if response.status_code == 200:
                logging.info("Server is ready")
                return True
        except requests.exceptions.ConnectionError:
            logging.info("Waiting for server to be ready...")
            time.sleep(1)
    logging.error("Server did not become ready within timeout period")
    return False


def test_cv_processing():
    """Test CV processing with files from data directory"""
    # API endpoint
    BASE_URL = "http://localhost:8000"

    # Wait for server to be ready
    if not wait_for_server(BASE_URL, timeout=30):
        logging.error("Server is not ready. Exiting tests.")
        return

    # Test welcome endpoint
    test_welcome_endpoint(BASE_URL)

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
    supported_extensions = (".pdf", ".docx", ".doc", ".png", ".jpg", ".jpeg")

    for file_path in data_dir.rglob("*"):
        if file_path.suffix.lower() in supported_extensions:
            cv_files.append(file_path)

    if not cv_files:
        logging.error("No CV files found in data directory")
        return

    logging.info(f"Found {len(cv_files)} CV files to process")

    # # Test single CV processing
    # logging.info("\nTesting single CV processing:")
    # cv_data = None
    # for cv_file in cv_files[:1]:  # Test first CV
    #     cv_data = test_single_cv(cv_file, f"{BASE_URL}/analyze_cv")

    # Test batch CV processing
    logging.info("\nTesting batch CV processing:")
    batch_results = test_batch_cvs(
        cv_files[:5], f"{BASE_URL}/process_cvs"
    )  # Process first 3 CVs

    # Store CV IDs for further testing
    cv_ids = []

    # Test list_cvs endpoint
    logging.info("\nTesting list_cvs endpoint:")
    cv_list = test_list_cvs(f"{BASE_URL}/list_cvs")
    if cv_list and "cvs" in cv_list:
        cv_ids = [cv["id"] for cv in cv_list["cvs"]]
        logging.info(f"Found {len(cv_ids)} CVs in the system")

    if cv_ids:
        # Test query_cvs endpoint
        logging.info("\nTesting query_cvs endpoint:")
        test_query_cvs(
            f"{BASE_URL}/query_cvs", cv_ids[:2], "What are their technical skills?"
        )

        # Test search_by_skills endpoint
        logging.info("\nTesting search_by_skills endpoint:")
        test_search_by_skills(f"{BASE_URL}/search_by_skills", ["Python", "JavaScript"])

        if len(cv_ids) >= 2:
            # Test compare_candidates endpoint
            logging.info("\nTesting compare_candidates endpoint:")
            test_compare_candidates(f"{BASE_URL}/compare_candidates", cv_ids[:2])

        # Test match_job endpoint
        logging.info("\nTesting match_job endpoint:")
        test_match_job(
            f"{BASE_URL}/match_job",
            {
                "required_skills": ["Python", "SQL"],
                "preferred_skills": ["Docker", "AWS"],
                "min_experience": 2,
                "education_level": "Bachelor",
            },
        )

        # Test chat with CV data endpoint
        logging.info("\nTesting chat with CV data endpoint:")
        test_chat_with_cv(
            f"{BASE_URL}/chat", cv_ids[:1], "Summarize this candidate's experience"
        )
        # Test retrieving a specific CV
        if cv_ids:
            logging.info("\nTesting get_cv endpoint:")
            test_get_cv(f"{BASE_URL}/cv/{cv_ids[0]}", cv_ids[0])
        # Test delete CV endpoint for the last CV
        if cv_ids:
            logging.info("\nTesting delete CV endpoint:")
            test_delete_cv(f"{BASE_URL}/cv/{cv_ids[-1]}")


def test_welcome_endpoint(base_url: str):
    """Test the welcome endpoint"""
    try:
        response = requests.get(f"{base_url}/")
        if response.status_code == 200:
            result = response.json()
            logging.info(
                f"Welcome message: {result.get('message', 'No message found')}"
            )
        else:
            logging.error(f"Failed to get welcome message: {response.text}")
    except Exception as e:
        logging.error(f"Error testing welcome endpoint: {e}")


def test_single_cv(file_path, url):
    """Test processing of a single CV"""
    try:
        with open(file_path, "rb") as f:
            files = {"file": (file_path.name, f.read())}  # Read file content first
            response = requests.post(url, files=files)

        if response.status_code == 200:
            result = response.json()
            logging.info(f"Successfully processed {file_path.name}")
            log_cv_data(result)
            return result
        else:
            logging.error(f"Failed to process {file_path.name}: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error processing {file_path.name}: {e}")
        return None


def test_batch_cvs(file_paths, url):
    """Test processing of multiple CVs"""
    try:
        files = []
        # Read all files first
        for file_path in file_paths:
            with open(file_path, "rb") as f:
                content = f.read()
                files.append(("files", (file_path.name, content)))

        response = requests.post(url, files=files)

        if response.status_code == 200:
            results = response.json()
            logging.info(f"Successfully processed {len(results)} CVs")
            for i, result in enumerate(results):
                logging.info(f"\nResults for CV {i+1}:")
                log_cv_data(result)
            return results
        else:
            logging.error(f"Batch processing failed: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error in batch processing: {e}")
        return None


def test_list_cvs(url):
    """Test listing all processed CVs"""
    try:
        response = requests.get(url)

        if response.status_code == 200:
            result = response.json()
            logging.info(f"Found {len(result.get('cvs', []))} processed CVs")
            for cv in result.get("cvs", []):
                logging.info(
                    f"- ID: {cv['id']}, Name: {cv['name']}, Skills: {cv['skills_count']}"
                )
            return result
        else:
            logging.error(f"Failed to list CVs: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error listing CVs: {e}")
        return None


def test_query_cvs(url, cv_ids, query):
    """Test querying CVs with natural language"""
    try:
        # The API expects query as a query parameter and cv_ids as a list directly
        response = requests.post(f"{url}?query={query}", json=cv_ids)

        if response.status_code == 200:
            result = response.json()
            logging.info(f"Query: '{query}'")
            logging.info(f"Response: {result.get('response', 'No response')}")
            return result
        else:
            logging.error(f"Failed to query CVs: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error querying CVs: {e}")
        return None


def test_search_by_skills(url, skills, cv_ids=None):
    """Test searching CVs by skills"""
    try:
        # Prepare request data
        data = {"skills": skills}
        if cv_ids:
            data["cv_ids"] = cv_ids

        response = requests.post(url, json=data)

        if response.status_code == 200:
            result = response.json()
            logging.info(f"Searching for skills: {', '.join(skills)}")
            for match in result.get("results", []):
                logging.info(
                    f"- {match['name']}: {match['match_percentage']:.1f}% match"
                )
                logging.info(f"  Matched skills: {', '.join(match['matched_skills'])}")
            return result
        else:
            logging.error(f"Failed to search by skills: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error searching by skills: {e}")
        return None


def test_compare_candidates(url, cv_ids):
    """Test comparing candidates"""
    try:
        # Send cv_ids as a list directly
        response = requests.post(url, json=cv_ids)

        if response.status_code == 200:
            result = response.json()
            logging.info(f"Comparing {len(cv_ids)} candidates")
            return result
        else:
            logging.error(f"Failed to compare candidates: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error comparing candidates: {e}")
        return None


def test_match_job(url, requirements, cv_ids=None):
    """Test matching CVs against job requirements"""
    try:
        # Prepare request data
        data = {"requirements": requirements}
        if cv_ids:
            data["cv_ids"] = cv_ids

        response = requests.post(url, json=data)

        if response.status_code == 200:
            result = response.json()
            logging.info(f"Job requirements: {requirements}")
            for match in result.get("matches", []):
                logging.info(
                    f"- {match['name']}: {match['overall_match']:.1f}% overall match"
                )
                logging.info(
                    f"  Required skills: {match['required_skills_match']:.1f}%, Preferred: {match['preferred_skills_match']:.1f}%"
                )
            return result
        else:
            logging.error(f"Failed to match job requirements: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error matching job requirements: {e}")
        return None


def test_chat_with_cv(url, cv_ids, message):
    """Test chatting with CV data"""
    try:
        # Include cv_ids in the request body
        data = {
            "message": message,
            "context_id": str(uuid.uuid4()),
            "cv_ids": cv_ids,  # Add cv_ids to the request body
        }

        response = requests.post(url, json=data)

        if response.status_code == 200:
            result = response.json()
            logging.info(f"Chat message: '{message}'")
            logging.info(f"Response: {result.get('message', 'No response')}")
            return result
        else:
            logging.error(f"Failed to chat with CV data: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error chatting with CV data: {e}")
        return None


def test_delete_cv(url):
    """Test deleting a CV"""
    try:
        response = requests.delete(url)

        if response.status_code == 200:
            result = response.json()
            logging.info(f"Delete CV result: {result.get('message', 'No message')}")
            return result
        else:
            logging.error(f"Failed to delete CV: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error deleting CV: {e}")
        return None


def test_get_cv(url, cv_id):
    """Test retrieving a specific CV by ID"""
    try:
        response = requests.get(url)

        if response.status_code == 200:
            result = response.json()
            logging.info(f"Retrieved CV with ID: {cv_id}")

            # Log some basic information about the retrieved CV
            cv_data = result.get("cv_data", {})
            names = cv_data.get("personal_info", {}).get("names", ["Unknown"])
            name_str = ", ".join(names) if names else "Unknown"

            work_exp_count = len(cv_data.get("work_experience", []))
            education_count = len(cv_data.get("education", []))

            logging.info(f"Name: {name_str}")
            logging.info(f"Work Experience: {work_exp_count} entries")
            logging.info(f"Education: {education_count} entries")

            # Optional: Log detailed CV data
            # log_cv_data(cv_data)

            return result
        else:
            logging.error(f"Failed to retrieve CV: {response.text}")
            return None

    except Exception as e:
        logging.error(f"Error retrieving CV: {e}")
        return None


def log_cv_data(cv_data):
    """Log parsed CV data in a structured format"""
    print("\nParsed CV Data:")
    print("-" * 50)
    # Personal Info
    print("Personal Information:")
    print(cv_data["personal_info"])
    print("\n")

    # Education
    print("Education:")
    print(cv_data["education"])
    print("\n")

    # Work Experience
    print("Work Experience:")
    print(cv_data["work_experience"])
    print("\n")
    # Skills
    print("Skills:")
    print(cv_data["skills"])
    print("\n")

    print("Projects:")
    print(cv_data["projects"])
    print("\n")

    print("Certifications:")
    print(cv_data["certifications"])
    print("\n")
    print("-" * 50)


if __name__ == "__main__":
    test_cv_processing()
