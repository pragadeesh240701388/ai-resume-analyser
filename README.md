# AI Resume Analyzer

Upload a resume (PDF/DOCX) + paste a job description, and get an ATS-style
match score, skill gap analysis, prioritized suggestions, and a rewritten
summary — all powered by a local Ollama model. No data leaves your machine.

## Setup (Windows, Python 3.14)

1. Make sure [Ollama](https://ollama.com) is installed and running:
   ```
   ollama serve
   ```
   and that you've pulled the recommended model:
   ```
   ollama pull qwen2.5:7b
   ```
   (chosen for reliable JSON output + good reasoning-to-speed balance; any
   other pulled model will still show up in the sidebar dropdown)

2. Install dependencies:
   ```
   pip install -r requirements.txt --break-system-packages
   ```
   (drop `--break-system-packages` if you're using a virtual environment)

3. **For scanned/flattened-to-image resumes (OCR support):** the
   `pytesseract` package above is just a Python wrapper — it needs the
   actual Tesseract OCR engine installed separately:
   - Download the Windows installer from
     https://github.com/UB-Mannheim/tesseract/wiki
   - Run it (default install path is fine)
   - Make sure it's on your PATH, or add this near the top of
     `resume_parser.py`:
     ```python
     pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
     ```
   Regular text-based PDFs/DOCX work fine without this step — it's
   only needed as a last-resort fallback for image-only PDFs.

3. Run the app:
   ```
   run.bat
   ```
   or manually:
   ```
   python -m streamlit run app.py
   ```

## Project structure

```
app.py             Streamlit UI
resume_parser.py    PDF/DOCX text extraction
ai_analyzer.py       Ollama prompt + JSON response parsing
db.py                SQLite history (history.db, created on first run)
requirements.txt
run.bat
```

## Notes

- If Ollama isn't reachable, the sidebar will let you type a model name
  manually — just make sure it's pulled locally.
- Analyses are saved to `history.db` (SQLite) so you can revisit past
  results from the sidebar.
- Works best with text-based PDFs/DOCX. Scanned/image resumes won't
  extract text (no OCR built in).
