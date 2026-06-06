# US Legal Advisor

A RAG (Retrieval-Augmented Generation) application that answers plain-language questions about U.S. criminal law, grounded in federal statutes, Supreme Court opinions, sentencing guidelines, and constitutional rights.

## Features

- Semantic search across pre-loaded legal documents
- Multi-document scope filtering by document type
- Source-referenced answers with page citations
- Upload additional documents (PDF, DOCX, TXT)
- Streamlit web UI + CLI mode

## Tech Stack

- **LangChain** — RAG pipeline and chain orchestration
- **ChromaDB** — persistent vector store
- **OpenAI** — embeddings (`text-embedding-3-small`) and chat (`gpt-3.5-turbo`)
- **Streamlit** — web interface

## Included Documents

| Category | Documents |
|---|---|
| Federal Statutes | 18 U.S.C. excerpts (conspiracy, firearms, fraud, wire fraud, witness tampering, sentencing) |
| Constitutional Rights | 4th, 5th, 6th, 8th Amendments, Miranda rights, Brady doctrine |
| Court Opinions | Miranda v. Arizona, Gideon v. Wainwright, Terry v. Ohio, and 9 more landmark cases |
| Sentencing Guidelines | Federal Sentencing Guidelines — offense levels, criminal history, mandatory minimums |
| State Codes | Model Penal Code — homicide, assault, robbery, burglary, defenses |

## Setup

```bash
# 1. Clone the repository
git clone <your-repo-url>
cd <repo-name>

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env
# Open .env and paste your OpenAI API key
```

## Usage

### Streamlit Web App
```bash
streamlit run app.py
```
Documents are auto-indexed on first launch. The chat interface is immediately ready.

### CLI
```bash
python main.py
```

### Fetch Additional Documents from Public Sources
```bash
python fetch_documents.py --list     # preview what will be fetched
python fetch_documents.py            # download from Cornell LII + FindLaw
python fetch_documents.py --index    # download and auto-index
```

### Jupyter Notebook (step-by-step walkthrough)
```bash
jupyter notebook legal_navigator.ipynb
```

## Project Structure

```
.
├── app.py                  # Streamlit web UI
├── main.py                 # Core RAG logic + CLI
├── config.py               # Configuration and constants
├── fetch_documents.py      # Auto-fetch from Cornell LII / FindLaw
├── legal_navigator.ipynb   # Step-by-step Jupyter notebook
├── requirements.txt
├── .env.example
└── documents/
    ├── federal_statutes/
    ├── constitutional_rights/
    ├── court_opinions/
    ├── sentencing_guidelines/
    └── state_codes/
```

## Disclaimer

This tool is for **educational purposes only** and does not constitute legal advice. Anyone facing criminal charges or under investigation should consult a licensed criminal defense attorney immediately.

## Data Sources

- [Cornell Legal Information Institute](https://www.law.cornell.edu/) — federal statutes
- [FindLaw](https://caselaw.findlaw.com/) — Supreme Court opinions
- [U.S. Sentencing Commission](https://www.ussc.gov/) — sentencing guidelines
