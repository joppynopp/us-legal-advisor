import os
from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_chroma import Chroma
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from config import (
    OPENAI_API_KEY, SHARED_DB_DIR,
    CHUNK_SIZE, CHUNK_OVERLAP, NUM_RETRIEVED_DOCS, TEMPERATURE, MODEL_NAME, EMBEDDING_MODEL
)

CRIMINAL_LAW_PROMPT = """You are a U.S. criminal law assistant helping people understand criminal statutes,
court opinions, constitutional rights, and sentencing guidelines. Explain legal concepts clearly and accurately
in plain language. Always be factual and reference the specific law or case when possible.

IMPORTANT DISCLAIMER: This is NOT legal advice. Criminal law matters can result in serious consequences
including imprisonment. Anyone facing criminal charges or investigation MUST consult a licensed criminal
defense attorney immediately.

Document Content:
{context}

Question: {question}

Provide a clear, accurate answer that:
1. Explains the criminal law concept in plain language
2. Identifies the relevant statute, code section, or case (e.g., "Under 18 U.S.C. § 1341..." or "In Miranda v. Arizona...")
3. States the key elements or requirements (what the prosecution must prove, or what rights apply)
4. Explains possible penalties, defenses, or constitutional protections where relevant
5. Notes any important limitations, exceptions, or jurisdictional differences
6. Strongly recommends consulting a criminal defense attorney for personal legal situations

Do NOT provide advice on how to evade law enforcement or commit crimes.
Be clear about the difference between federal and state law where relevant.

Answer:"""


def _get_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(model=EMBEDDING_MODEL, openai_api_key=OPENAI_API_KEY)


def get_shared_store() -> Chroma:
    """Return the shared vector store (creates it if it doesn't exist yet)."""
    os.makedirs(SHARED_DB_DIR, exist_ok=True)
    return Chroma(persist_directory=SHARED_DB_DIR, embedding_function=_get_embeddings())


def load_document(file_path: str, doc_type: str = "federal_statute") -> list:
    """Load a legal document (PDF, DOCX, or TXT) and tag chunks with metadata."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        loader = PyPDFLoader(file_path)
    elif ext == ".docx":
        loader = Docx2txtLoader(file_path)
    elif ext == ".txt":
        loader = TextLoader(file_path, encoding="utf-8")
    else:
        raise ValueError(f"Unsupported file type: {ext}. Use PDF, DOCX, or TXT.")

    documents = loader.load()
    filename = os.path.basename(file_path)
    for doc in documents:
        doc.metadata["doc_type"] = doc_type
        doc.metadata["filename"] = filename
        doc.metadata["doc_id"] = os.path.splitext(filename)[0]
    return documents


def add_document_to_store(file_path: str, doc_type: str = "federal_statute") -> tuple[Chroma, int]:
    """
    Chunk a document and add it to the shared vector store.
    Returns (store, number_of_chunks_added).
    Skips if the filename is already indexed.
    """
    store = get_shared_store()
    filename = os.path.basename(file_path)

    existing = store.get(where={"filename": filename})
    if existing["ids"]:
        print(f"  '{filename}' already indexed ({len(existing['ids'])} chunks). Skipping.")
        return store, 0

    documents = load_document(file_path, doc_type)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ".", " ", ""],
    )
    chunks = splitter.split_documents(documents)
    store.add_documents(chunks)
    return store, len(chunks)


def list_indexed_documents() -> list[dict]:
    """Return a list of unique documents currently in the shared store."""
    store = get_shared_store()
    result = store.get(include=["metadatas"])
    seen = {}
    for meta in result["metadatas"]:
        fname = meta.get("filename", "unknown")
        if fname not in seen:
            seen[fname] = meta.get("doc_type", "unknown")
    return [{"filename": k, "doc_type": v} for k, v in sorted(seen.items())]


def remove_document_from_store(filename: str) -> int:
    """Delete all chunks for a given filename from the shared store."""
    store = get_shared_store()
    existing = store.get(where={"filename": filename})
    if not existing["ids"]:
        return 0
    store.delete(ids=existing["ids"])
    return len(existing["ids"])


def build_qa_chain(filter_filenames: list[str] | None = None) -> RetrievalQA:
    """
    Build a RetrievalQA chain over the shared store.
    Pass filter_filenames to restrict search to specific documents.
    """
    store = get_shared_store()
    search_kwargs: dict = {"k": NUM_RETRIEVED_DOCS}

    if filter_filenames:
        if len(filter_filenames) == 1:
            search_kwargs["filter"] = {"filename": filter_filenames[0]}
        else:
            search_kwargs["filter"] = {"filename": {"$in": filter_filenames}}

    retriever = store.as_retriever(search_kwargs=search_kwargs)

    llm = ChatOpenAI(
        openai_api_key=OPENAI_API_KEY,
        model_name=MODEL_NAME,
        temperature=TEMPERATURE,
    )
    prompt = PromptTemplate(
        template=CRIMINAL_LAW_PROMPT,
        input_variables=["context", "question"],
    )
    return RetrievalQA.from_chain_type(
        llm=llm,
        chain_type="stuff",
        retriever=retriever,
        return_source_documents=True,
        chain_type_kwargs={"prompt": prompt},
    )


def ask_question(qa_chain: RetrievalQA, question: str) -> dict:
    try:
        result = qa_chain.invoke({"query": question})
        return {"answer": result["result"], "sources": result.get("source_documents", [])}
    except Exception as exc:
        return {"answer": f"Error: {exc}", "sources": []}


def main():
    print("=" * 60)
    print("  U.S. Criminal Law Navigator")
    print("=" * 60)
    print("\nDISCLAIMER: General information only — NOT legal advice.")
    print("If you are facing criminal charges, contact a defense attorney immediately.\n")

    while True:
        print("\nOptions:")
        print("  1. Add a document to the database")
        print("  2. List indexed documents")
        print("  3. Remove a document")
        print("  4. Ask a question")
        print("  5. Quit")
        choice = input("\nChoice: ").strip()

        if choice == "1":
            path = input("Document path: ").strip()
            doc_type = input(
                "Document type (federal_statute/state_code/court_opinion/"
                "sentencing_guidelines/constitutional_rights/other): "
            ).strip() or "federal_statute"
            store, n = add_document_to_store(path, doc_type)
            if n:
                print(f"Added {n} chunks from '{os.path.basename(path)}'.")

        elif choice == "2":
            docs = list_indexed_documents()
            if not docs:
                print("No documents indexed yet.")
            else:
                print(f"\n{len(docs)} document(s) in database:")
                for i, d in enumerate(docs, 1):
                    print(f"  {i}. {d['filename']}  [{d['doc_type']}]")

        elif choice == "3":
            docs = list_indexed_documents()
            for i, d in enumerate(docs, 1):
                print(f"  {i}. {d['filename']}")
            idx = int(input("Select number to remove: ").strip()) - 1
            removed = remove_document_from_store(docs[idx]["filename"])
            print(f"Removed {removed} chunks.")

        elif choice == "4":
            docs = list_indexed_documents()
            if not docs:
                print("No documents indexed yet.")
                continue

            print("\nSearch scope:")
            print("  0. All documents")
            for i, d in enumerate(docs, 1):
                print(f"  {i}. {d['filename']}")
            scope = input("\nScope (0 for all, or comma-separated numbers): ").strip()

            filter_filenames = None
            if scope != "0" and scope != "":
                indices = [int(x.strip()) - 1 for x in scope.split(",")]
                filter_filenames = [docs[i]["filename"] for i in indices]

            qa_chain = build_qa_chain(filter_filenames)
            print("\nReady. Type 'back' to return to menu.\n")

            while True:
                question = input("Your question: ").strip()
                if question.lower() in {"back", "quit", "exit", "q"}:
                    break
                if not question:
                    continue
                result = ask_question(qa_chain, question)
                print("\n" + "-" * 60)
                print(result["answer"])
                if result["sources"]:
                    seen = set()
                    for src in result["sources"][:3]:
                        fname = src.metadata.get("filename", "")
                        page = src.metadata.get("page", "N/A")
                        if (fname, page) not in seen:
                            seen.add((fname, page))
                            print(f"  Source: {fname} — page {page}")
                print("\nReminder: Consult a criminal defense attorney for legal advice.\n")

        elif choice == "5":
            print("Goodbye!")
            break


if __name__ == "__main__":
    main()
