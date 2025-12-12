import streamlit as st
import pandas as pd
import os
import time
from utils import configure_genai, analyze_with_gemini, extract_text_from_pdf_stream, extract_text_from_pdf, rename_local_pdf, SYSTEM_PROMPT

# Page Config
st.set_page_config(
    page_title="AutoSLRs - AI Literature Review",
    page_icon="📚",
    layout="wide"
)

# Sidebar: Configuration
st.sidebar.title("Configuration")
api_status, api_msg = configure_genai()

if not api_status:
    st.sidebar.error("❌ " + api_msg)
    st.sidebar.warning("Please verify your .env file or enter key below.")
    user_key = st.sidebar.text_input("Gemini API Key", type="password")
    if user_key:
        os.environ["GEMINI_API_KEY"] = user_key
        st.experimental_rerun()
else:
    st.sidebar.success("✅ API Connected")

# --- FEATURE: CUSTOM PROMPT ---
st.sidebar.subheader("System Prompt")
with st.sidebar.expander("Edit System Prompt"):
    custom_prompt = st.text_area("Customize what AI extracts:", value=SYSTEM_PROMPT, height=300)

st.title("📚 Automated Literature Review System")
st.markdown("Automated System for Extracting Information from Research Papers using Google Gemini AI.")

# Tabs
tab1, tab2 = st.tabs(["⚡ Single Paper Scan", "📦 Batch Processing & Organizing"])

# --- TAB 1: SINGLE PAPER ---
with tab1:
    st.header("Single Paper Analysis")
    st.caption("Analyze a single paper. You can upload or pick a local file to rename it.")
    
    # Selection Mode
    mode = st.radio("Select Source:", ["Upload File", "Select from 'papers/' Folder (Enable Rename)"], horizontal=True)
    
    selected_file_path = None
    uploaded_file = None
    file_name_display = ""
    
    if mode == "Upload File":
        uploaded_file = st.file_uploader("Upload PDF here", type=['pdf'], key="single_upload")
        if uploaded_file:
            file_name_display = uploaded_file.name
            
    else:
        # Local Mode
        local_dir = "papers"
        if not os.path.exists(local_dir):
            st.error(f"Folder '{local_dir}' not found. Please create it and add PDFs.")
        else:
            files = [f for f in os.listdir(local_dir) if f.lower().endswith('.pdf')]
            if not files:
                st.warning("No PDF files found in 'papers/' folder.")
            else:
                selected_file = st.selectbox("Choose a paper:", files)
                if selected_file:
                    selected_file_path = os.path.join(local_dir, selected_file)
                    file_name_display = selected_file

    # Analyze Button
    if (uploaded_file or selected_file_path) and st.button("Analyze This Paper", type="primary"):
        with st.spinner("Reading and analyzing paper..."):
            # 1. Extract
            text = None
            if uploaded_file:
                text = extract_text_from_pdf_stream(uploaded_file)
            elif selected_file_path:
                text = extract_text_from_pdf(selected_file_path)
            
            if text:
                # 2. Analyze
                result = analyze_with_gemini(text, file_name_display, custom_system_prompt=custom_prompt)
                
                if result:
                    st.success("Analysis Complete!")
                    st.session_state['last_analysis'] = result # Save for rename
                    st.session_state['last_file_path'] = selected_file_path # Save path if available
                    
                    # Display as JSON
                    with st.expander("View Raw JSON"):
                        st.json(result)
                    
                    # Display as Table
                    df_single = pd.DataFrame([result])
                    cols = ['title', 'conference', 'year', 'rank', 'summary', 'context_challenges_gap', 'key_insights', 'methodology_techniques', 'method_limitations', 'evidence']
                    existing_cols = [c for c in cols if c in df_single.columns]
                    other_cols = [c for c in df_single.columns if c not in cols]
                    df_single = df_single[existing_cols + other_cols]
                    
                    st.subheader("Result Table (Copyable)")
                    st.dataframe(df_single, use_container_width=True)
                    st.info("💡 Tip: Click on the table, use shortcuts to Select All then Copy, and Paste into Google Sheets.")
                    
                else:
                    st.error("Failed to analyze content.")
            else:
                st.error("Could not extract text from PDF.")

    # Show Rename Button if we have a valid analysis AND a local file
    if mode == "Select from 'papers/' Folder (Enable Rename)" and 'last_analysis' in st.session_state and 'last_file_path' in st.session_state:
        # Check if the currently selected file matches the analyzed one (simple check)
        if st.session_state['last_file_path'] and os.path.exists(st.session_state['last_file_path']):
             # Only show if the current selection in box is somewhat related or just trust user flow
             # Better: show renaming confirmation
             st.divider()
             st.subheader("Rename File")
             new_data = st.session_state['last_analysis']
             current_path = st.session_state['last_file_path']
             
             # Preview Name
             from utils import sanitize_filename
             year = new_data.get('year', 'Unknown')
             conf = new_data.get('conference', 'Unknown')
             title = new_data.get('title', 'Untitled')
             if len(title) > 50: title = title[:50] + "..."
             preview_name = f"{sanitize_filename(str(year))} - {sanitize_filename(str(conf))} - {sanitize_filename(title)}.pdf"
             
             st.write(f"**Current:** `{os.path.basename(current_path)}`")
             st.write(f"**New Name:** `{preview_name}`")
             
             if st.button("🚀 Rename File Now"):
                 new_path = rename_local_pdf(current_path, new_data)
                 st.success(f"Renamed to: {os.path.basename(new_path)}")
                 # Clear state to restart
                 # st.experimental_rerun() # Optional

# --- TAB 2: BATCH PROCESSING ---
with tab2:
    st.header("Batch Processing & Organizing")
    
    st.subheader("1. Batch Analysis (Upload)")
    uploaded_files = st.file_uploader("Upload multiple PDFs", type=['pdf'], accept_multiple_files=True, key="batch")
    
    if uploaded_files:
        if st.button("Start Batch Processing", type="primary"):
            progress_bar = st.progress(0)
            status_text = st.empty()
            results = []
            
            for i, pdf_file in enumerate(uploaded_files):
                status_text.text(f"Processing ({i+1}/{len(uploaded_files)}): {pdf_file.name}...")
                text = extract_text_from_pdf_stream(pdf_file)
                if not text: continue
                
                analysis = analyze_with_gemini(text, pdf_file.name, custom_system_prompt=custom_prompt)
                if analysis:
                    analysis['filename'] = pdf_file.name
                    results.append(analysis)
                
                progress_bar.progress((i + 1) / len(uploaded_files))
                time.sleep(1) 
            
            status_text.text("Processing Complete!")
            if results:
                df_batch = pd.DataFrame(results)
                cols = ['filename', 'title', 'conference', 'year', 'rank', 'summary', 'context_challenges_gap', 'key_insights', 'methodology_techniques', 'method_limitations', 'evidence']
                existing_cols = [c for c in cols if c in df_batch.columns]
                other_cols = [c for c in df_batch.columns if c not in cols]
                df_batch = df_batch[existing_cols + other_cols]
                st.dataframe(df_batch)
                csv = df_batch.to_csv(index=False, encoding='utf-8-sig').encode('utf-8-sig')
                st.download_button("Download CSV", csv, "batch_reviews.csv", "text/csv")
    
    # --- FEATURE: AUTO RENAME ---
    st.divider()
    st.subheader("2. Organize Local Folder (Experimental)")
    st.caption("This tool scans the 'papers/' folder, analyzes files, and renames them to: [Year] - [Conference] - [Title].pdf")
    
    if st.button("🚀 Rename & Organize 'papers/' Folder"):
        local_paper_dir = "papers"
        if not os.path.exists(local_paper_dir):
            st.error(f"Folder '{local_paper_dir}' not found!")
        else:
            files = [f for f in os.listdir(local_paper_dir) if f.lower().endswith('.pdf')]
            progress_bar_rename = st.progress(0)
            log_area = st.empty()
            
            for i, f in enumerate(files):
                f_path = os.path.join(local_paper_dir, f)
                log_area.text(f"Analyzing {f}...")
                
                # 1. Read
                text = extract_text_from_pdf(f_path)
                
                if text:
                    # 2. Analyze 
                    res = analyze_with_gemini(text, f, custom_system_prompt=custom_prompt)
                    
                    if res:
                        # 3. Rename
                        new_path = rename_local_pdf(f_path, res)
                        new_name = os.path.basename(new_path)
                        log_area.text(f"✅ Renamed: {f} -> {new_name}")
                    else:
                        log_area.text(f"❌ Failed to analyze: {f}")
                
                progress_bar_rename.progress((i + 1) / len(files))
                time.sleep(1)
            st.success("Organizing Complete!")
