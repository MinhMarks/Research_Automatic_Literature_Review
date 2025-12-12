import os
import glob
import json
import logging
import time
import pandas as pd
from pypdf import PdfReader
import google.generativeai as genai
from dotenv import load_dotenv

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY or "Paste_Your_API_Key_Here" in API_KEY:
    logger.error("❌ API Key not found! Please create a .env file and add GEMINI_API_KEY.")
    logger.error("👉 Check .env.example for reference.")
    exit(1)

# Configure Gemini
genai.configure(api_key=API_KEY)

# Configuration
INPUT_FOLDER = "papers"
OUTPUT_FOLDER = "output"
OUTPUT_FILE = os.path.join(OUTPUT_FOLDER, "reviews.csv")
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

def extract_text_from_pdf(pdf_path):
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        logger.error(f"Error reading PDF {pdf_path}: {e}")
        return None

def analyze_with_gemini(text, filename):
    try:
        model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            system_instruction=SYSTEM_PROMPT
        )
        
        # Safe prompt construction
        prompt = f"Đây là nội dung của bài báo (Filename: {filename}):\n\n{text[:100000]}" # Truncate if too huge to be safe, though Flash has 1M context
        
        response = model.generate_content(
            prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        
        return json.loads(response.text)
    except Exception as e:
        logger.error(f"Error analyzing with Gemini for {filename}: {e}")
        return None

def main():
    # Ensure output directory exists
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    
    # Get all PDF files
    pdf_files = glob.glob(os.path.join(INPUT_FOLDER, "*.pdf"))
    
    if not pdf_files:
        logger.warning(f"⚠️ No PDF files found in '{INPUT_FOLDER}'. Please put some papers there!")
        return

    results = []
    
    logger.info(f"🚀 Found {len(pdf_files)} papers. Starting automatic review...")
    
    for i, pdf_path in enumerate(pdf_files):
        filename = os.path.basename(pdf_path)
        logger.info(f"[{i+1}/{len(pdf_files)}] Processing: {filename}...")
        
        # 1. Extract Text
        content = extract_text_from_pdf(pdf_path)
        if not content:
            continue
            
        # 2. Analyze with AI
        analysis = analyze_with_gemini(content, filename)
        
        if analysis:
            analysis['filename'] = filename # Add filename to record
            results.append(analysis)
            logger.info(f"✅ Finished: {filename}")
        else:
            logger.error(f"❌ Failed to analyze: {filename}")
        
        # Initial sleep to avoid hitting rate limits too hard (though free tier is generous)
        time.sleep(2) 

    # 3. Save to CSV
    if results:
        df = pd.DataFrame(results)
        
        # Reorder columns to make it nice
        cols = ['filename', 'title', 'conference', 'year', 'rank', 'summary', 'context_challenges_gap', 'key_insights', 'methodology_techniques', 'method_limitations', 'evidence']
        # Only use columns that actually exist in the data (in case of schema drift)
        existing_cols = [c for c in cols if c in df.columns]
        other_cols = [c for c in df.columns if c not in cols]
        df = df[existing_cols + other_cols]
        
        df.to_csv(OUTPUT_FILE, index=False, encoding='utf-8-sig') # utf-8-sig for Excel compatibility
        logger.info(f"🎉 All done! Saved reviews to: {OUTPUT_FILE}")
    else:
        logger.warning("No results to save.")

if __name__ == "__main__":
    main()
