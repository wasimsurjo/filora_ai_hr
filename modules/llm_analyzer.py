import openai
import logging
import time

# Set your OpenAI API key
openai.api_key = 'your-api-key-here'

def analyze_cv_with_llm(cv_text):
    """Analyzes CV text using an LLM API."""
    try:
        response = openai.Completion.create(
            engine="text-davinci-003",
            prompt=create_prompt(cv_text),
            max_tokens=1500
        )
        return response.choices[0].text.strip()
    except openai.error.OpenAIError as e:
        logging.error("Error with OpenAI API: %s", e)
        return None

def create_prompt(cv_text):
    """Creates a prompt for the LLM to analyze the CV."""
    return f"""
    You are an expert in CV analysis. Extract the following information from the CV:
    - Personal Information
    - Education History
    - Work Experience
    - Skills
    - Projects
    - Certifications

    CV Text:
    {cv_text}
    """

def analyze_cv_with_retry(cv_text, retries=3):
    """Analyzes CV text with retry logic for API calls."""
    for attempt in range(retries):
        result = analyze_cv_with_llm(cv_text)
        if result:
            return result
        logging.warning("Retrying... (%d/%d)", attempt + 1, retries)  # Use lazy % formatting
        time.sleep(2 ** attempt)  # Exponential backoff
    logging.error("Failed to analyze CV after multiple attempts.")
    return None 