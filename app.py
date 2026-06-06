"""
Streamlit web UI for the US Legal Advisor.
Run with: streamlit run app.py
"""
import os
import tempfile
import streamlit as st
from main import (
    add_document_to_store,
    list_indexed_documents,
    remove_document_from_store,
    build_qa_chain,
    ask_question,
)
from config import DOC_TYPES

st.set_page_config(
    page_title="US Legal Advisor",
    page_icon="⚖️",
    layout="wide",
)

DOC_TYPE_LABELS = {
    "federal_statute":      "Federal Statute",
    "state_code":           "State Code / MPC",
    "court_opinion":        "Court Opinion",
    "sentencing_guidelines":"Sentencing Guidelines",
    "constitutional_rights":"Constitutional Rights",
    "other":                "Other",
}

SAMPLE_DOCS = {
    "documents/federal_statutes/title18_criminal_code_excerpts.txt":       "federal_statute",
    "documents/federal_statutes/fetched_key_statutes.txt":                 "federal_statute",
    "documents/constitutional_rights/bill_of_rights_criminal_procedure.txt":"constitutional_rights",
    "documents/sentencing_guidelines/federal_sentencing_guidelines_overview.txt": "sentencing_guidelines",
    "documents/court_opinions/landmark_criminal_cases.txt":                "court_opinion",
    "documents/court_opinions/fetched_supreme_court_cases.txt":            "court_opinion",
    "documents/state_codes/model_penal_code_offenses.txt":                 "state_code",
}


# ── Auto-index sample documents on first load ──────────────────────────────────
@st.cache_resource(show_spinner="Initializing legal knowledge base...")
def initialize_knowledge_base():
    """Index all sample documents once per server session."""
    total = 0
    for path, dtype in SAMPLE_DOCS.items():
        if os.path.exists(path):
            _, n = add_document_to_store(path, dtype)
            total += n
    return total


initialize_knowledge_base()


# ── Session state ──────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []
if "qa_chain" not in st.session_state:
    st.session_state.qa_chain = build_qa_chain()   # search all docs by default
if "active_scope" not in st.session_state:
    st.session_state.active_scope = []


# ── Header ─────────────────────────────────────────────────────────────────────
st.title("⚖️ US Legal Advisor")
st.caption(
    "**DISCLAIMER:** Educational purposes only — NOT legal advice. "
    "If facing criminal charges, contact a licensed defense attorney immediately."
)

# ── Tabs ───────────────────────────────────────────────────────────────────────
tab_chat, tab_docs = st.tabs(["💬 Chat", "📚 Documents"])


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — CHAT
# ══════════════════════════════════════════════════════════════════════════════
with tab_chat:
    all_docs = list_indexed_documents()

    # ── Sidebar: scope selector ──
    with st.sidebar:
        st.header("🔍 Search Scope")
        search_all = st.checkbox("Search ALL documents", value=True)

        selected_files: list[str] = []
        if not search_all:
            by_type: dict[str, list] = {}
            for d in all_docs:
                by_type.setdefault(d["doc_type"], []).append(d["filename"])
            for dtype, filenames in sorted(by_type.items()):
                label = DOC_TYPE_LABELS.get(dtype, dtype.replace("_", " ").title())
                chosen = st.multiselect(label, filenames, default=filenames)
                selected_files.extend(chosen)

        if st.button("Apply scope", use_container_width=True):
            scope = None if search_all else (selected_files or None)
            st.session_state.qa_chain = build_qa_chain(scope)
            st.session_state.active_scope = [] if search_all else selected_files
            st.session_state.messages = []
            st.rerun()

        st.divider()
        st.subheader("💡 Sample Questions")
        with st.expander("Constitutional Rights"):
            for q in [
                "What are my Miranda rights?",
                "When can police search my home without a warrant?",
                "What is the exclusionary rule?",
                "When does the right to an attorney attach?",
            ]:
                st.markdown(f"- *{q}*")
        with st.expander("Charges & Elements"):
            for q in [
                "What are the elements of murder vs. manslaughter?",
                "What is the difference between robbery and burglary?",
                "What constitutes wire fraud?",
                "What does mens rea mean?",
            ]:
                st.markdown(f"- *{q}*")
        with st.expander("Sentencing"):
            for q in [
                "How are federal sentences calculated?",
                "What is a 5K1.1 departure?",
                "What are mandatory minimums for drug offenses?",
                "What is the safety valve?",
            ]:
                st.markdown(f"- *{q}*")
        with st.expander("Defenses"):
            for q in [
                "How does self-defense work?",
                "What is the insanity defense?",
                "What is the necessity defense?",
            ]:
                st.markdown(f"- *{q}*")

    # ── Active scope banner ──
    if st.session_state.active_scope:
        st.info(f"Searching: **{', '.join(st.session_state.active_scope)}**")
    else:
        st.info(f"Searching across all **{len(all_docs)}** indexed documents.")

    # ── Chat history ──
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("sources"):
                with st.expander("Source references"):
                    seen = set()
                    for src in msg["sources"]:
                        fname = src.metadata.get("filename", "")
                        page  = src.metadata.get("page", "N/A")
                        dtype = src.metadata.get("doc_type", "")
                        if (fname, page) not in seen:
                            seen.add((fname, page))
                            label = DOC_TYPE_LABELS.get(dtype, dtype)
                            st.markdown(f"- **{fname}** `{label}` — page {page}")
                            st.caption(f"> {src.page_content[:250].replace(chr(10), ' ')}...")

    # ── Input ──
    if question := st.chat_input("Ask a question about U.S. criminal law..."):
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("Searching legal documents..."):
                result = ask_question(st.session_state.qa_chain, question)
            st.markdown(result["answer"])
            st.warning("General information only — not legal advice. Consult a criminal defense attorney.")

            if result["sources"]:
                with st.expander("Source references"):
                    seen = set()
                    for src in result["sources"][:5]:
                        fname = src.metadata.get("filename", "")
                        page  = src.metadata.get("page", "N/A")
                        dtype = src.metadata.get("doc_type", "")
                        if (fname, page) not in seen:
                            seen.add((fname, page))
                            label = DOC_TYPE_LABELS.get(dtype, dtype)
                            st.markdown(f"- **{fname}** `{label}` — page {page}")
                            st.caption(f"> {src.page_content[:250].replace(chr(10), ' ')}...")

        st.session_state.messages.append({
            "role": "assistant",
            "content": result["answer"],
            "sources": result["sources"],
        })


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — DOCUMENTS
# ══════════════════════════════════════════════════════════════════════════════
with tab_docs:
    all_docs = list_indexed_documents()

    col_left, col_right = st.columns([1.2, 1])

    # ── Left: indexed document table ──
    with col_left:
        st.subheader(f"📋 Indexed Documents ({len(all_docs)})")

        if not all_docs:
            st.info("No documents indexed yet.")
        else:
            # Group by type
            by_type: dict[str, list] = {}
            for d in all_docs:
                by_type.setdefault(d["doc_type"], []).append(d["filename"])

            for dtype, filenames in sorted(by_type.items()):
                label = DOC_TYPE_LABELS.get(dtype, dtype.replace("_", " ").title())
                with st.expander(f"{label} ({len(filenames)})", expanded=True):
                    for fname in sorted(filenames):
                        col_name, col_btn = st.columns([4, 1])
                        col_name.markdown(f"📄 {fname}")
                        if col_btn.button("Remove", key=f"remove_{fname}", type="secondary"):
                            n = remove_document_from_store(fname)
                            st.success(f"Removed **{fname}** ({n} chunks).")
                            st.session_state.qa_chain = build_qa_chain()
                            st.rerun()

    # ── Right: upload new documents ──
    with col_right:
        st.subheader("📤 Upload Additional Documents")
        uploaded_files = st.file_uploader(
            "Add your own legal documents",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            help="PDF, Word (.docx), or plain text (.txt)",
        )
        doc_type = st.selectbox("Document type", DOC_TYPES, key="upload_type")

        if st.button("Add to Knowledge Base", disabled=not uploaded_files, use_container_width=True):
            for f in uploaded_files:
                with st.spinner(f"Indexing {f.name}..."):
                    suffix = os.path.splitext(f.name)[1]
                    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                        tmp.write(f.getbuffer())
                        tmp_path = tmp.name
                    try:
                        _, n = add_document_to_store(tmp_path, doc_type)
                        if n:
                            st.success(f"Added **{f.name}** — {n} chunks indexed.")
                        else:
                            st.info(f"**{f.name}** already indexed, skipped.")
                    except Exception as exc:
                        st.error(f"{f.name}: {exc}")
                    finally:
                        os.unlink(tmp_path)
            st.session_state.qa_chain = build_qa_chain()
            st.rerun()

        st.divider()
        st.caption(
            "Supported sources: federal statutes, state penal codes, court opinions, "
            "sentencing guidelines, constitutional documents, or any legal text."
        )
