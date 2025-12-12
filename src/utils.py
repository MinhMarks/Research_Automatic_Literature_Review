import os
import logging
import json
import time
import google.generativeai as genai
from pypdf import PdfReader
from dotenv import load_dotenv

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

def configure_genai():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or "Paste_Your_API_Key_Here" in api_key:
        return False, "API Key not found or invalid."
    genai.configure(api_key=api_key)
    return True, "Success"

MODEL_NAME = "gemini-flash-latest"

SYSTEM_PROMPT = """
You are an AI research expert in Anti-Money Laundering (AML). Your task is to read the research paper and extract accurate information.
Return the result as a pure JSON object (no markdown block ```json) with the following fields:
{
    "title": "Paper Title",
    "conference": "Conference or Journal Name",
    "year": "Publication Year",
    "rank": "Conference/Journal Rank (e.g., CORE A*, Q1, if found)",
    "summary": "Summary of the paper content",
    "context_challenges_gap": "Context, Challenges, and Research Gap",
    "key_insights": "Key Insights and Main Takeaways",
    "methodology_techniques": "Methodologies and Techniques proposed to improve accuracy",
    "method_limitations": "Weaknesses/Limitations of the proposed method",
    "evidence": "Evidence supporting the claims"
}
"""

def extract_text_from_pdf_stream(pdf_file):
    """
    Extracts text from a PyPDF2-compatible file object (stream).
    """
    try:
        reader = PdfReader(pdf_file)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        logger.error(f"Error reading PDF stream: {e}")
        return None

def extract_text_from_pdf(pdf_path):
    """
    Extracts text from a file path.
    """
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        logger.error(f"Error reading PDF {pdf_path}: {e}")
        return None

def analyze_with_gemini(text, filename="Uploaded File", custom_system_prompt=None):
    try:
        # Use custom prompt if provided, otherwise default
        instruction = custom_system_prompt if custom_system_prompt else SYSTEM_PROMPT
        
        model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            system_instruction=instruction
        )
        
        # Safe prompt construction
        prompt = f"Here is the content of the paper (Filename: {filename}):\n\n{text[:2000000]}"
        
        # Retry logic with exponential backoff
        max_retries = 3
        base_delay = 5
        
        for attempt in range(max_retries):
            try:
                response = model.generate_content(
                    prompt,
                    generation_config={"response_mime_type": "application/json"}
                )
                return json.loads(response.text)
            except Exception as e:
                # Check for 429 or quota errors
                if "429" in str(e) or "quota" in str(e).lower():
                    if attempt < max_retries - 1:
                        wait_time = base_delay * (2 ** attempt)
                        logger.warning(f"⚠️ Quota hit for {filename}. Retrying in {wait_time}s...")
                        time.sleep(wait_time)
                        continue
                logger.error(f"Error analyzing {filename} (Attempt {attempt+1}): {e}")
                return None
        return None
    except Exception as e:
        logger.error(f"Error analyzing with Gemini for {filename}: {e}")
        return None

def ask_gemini_about_paper(history, paper_content):
    """
    Sends a chat message to Gemini based on paper content.
    history: List of {"role": "user"|"model", "parts": ["text"]}
    """
    try:
        model = genai.GenerativeModel(MODEL_NAME)
        chat = model.start_chat(history=history)
        
        # We don't send the full paper every time context caching isn't used here for simplicity.
        # Instead, we assume the history contains the context or we pre-pend it.
        # Actually, standard chat practice: send context in system prompt or first message.
        # Here we will rely on the UI managing the history effectively.
        return chat
    except Exception as e:
        logger.error(f"Error in chat: {e}")
        return None

def sanitize_filename(name):
    """Removes illegal characters from filename"""
    return "".join([c for c in name if c.isalpha() or c.isdigit() or c in (' ', '-', '_')]).strip()

def rename_local_pdf(original_path, metadata):
    """
    Renames a local PDF based on metadata: Year - Conference - Title.pdf
    """
    try:
        year = metadata.get('year', 'Unknown')
        conf = metadata.get('conference', 'Unknown')
        title = metadata.get('title', 'Untitled')
        
        # Shorten logic
        if len(title) > 50:
            title = title[:50] + "..."
            
        safe_name = f"{sanitize_filename(str(year))} - {sanitize_filename(str(conf))} - {sanitize_filename(title)}.pdf"
        
        dir_name = os.path.dirname(original_path)
        new_path = os.path.join(dir_name, safe_name)
        
        # Avoid overwriting
        if os.path.exists(new_path):
            base, ext = os.path.splitext(safe_name)
            new_path = os.path.join(dir_name, f"{base}_{int(time.time())}{ext}")
            
        os.rename(original_path, new_path)
        return new_path
    except Exception as e:
        logger.error(f"Error renaming file {original_path}: {e}")
        return original_path
