# AutoSLRs: Automated Systematic Literature Review System

AutoSLRs is a Python-based tool designed to automate the process of extracting key information from scientific research papers (PDFs) using Google's Gemini AI.

## Features

- **Automated Extraction**: Extracts Title, Conference, Year, Summary, Challenges, Key Insights, Methodology, Limitations, and Evidence.
- **Batched Processing**: Process hundreds of PDFs at once and export a consolidated CSV report.
- **Single Paper Analysis**: Quick analysis for individual files with "Copy to Clipboard" friendly tables.
- **Auto-Renaming**: Automatically renames local PDF files to `[Year] - [Conference] - [Title].pdf`.
- **Custom Prompts**: Edit the AI system prompt directly from the UI to customize extraction fields.

## Installation

1. Clone the repository:
   ```bash
   git clone <your-repo-url>
   cd autoSLRs
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Setup API Key:
   - Rename `.env.example` to `.env`.
   - Add your Google Gemini API Key: `GEMINI_API_KEY=your_key_here`.

## Usage

**Windows:**
Double-click `run.bat` to launch the Web Interface.

**Manual:**
```bash
streamlit run src/app.py
```

## Tech Stack
- **Frontend**: Streamlit
- **AI**: Google Gemini 1.5 Flash / 2.0 Flash
- **PDF Engine**: pypdf
