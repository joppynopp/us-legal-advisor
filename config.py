import os
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

DOCUMENTS_DIR = "documents"
VECTOR_DB_DIR = "vector_db"
SHARED_DB_DIR = "vector_db/shared"   # single collection for all documents

# Smaller chunks work better for legal clauses (preserve section boundaries)
CHUNK_SIZE = 800
CHUNK_OVERLAP = 150

# More chunks for criminal law — answers often span multiple statutes/sections
NUM_RETRIEVED_DOCS = 6

# Very low temperature: legal answers must be accurate, not creative
TEMPERATURE = 0.1

MODEL_NAME = "gpt-3.5-turbo"
EMBEDDING_MODEL = "text-embedding-3-small"

# Document categories for U.S. criminal law
DOC_TYPES = [
    "federal_statute",
    "state_code",
    "court_opinion",
    "sentencing_guidelines",
    "constitutional_rights",
    "other",
]
