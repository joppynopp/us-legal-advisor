"""
fetch_documents.py — Auto-fetch U.S. criminal law documents from free public sources.

Sources that work without authentication:
  - Cornell LII  (law.cornell.edu)  — federal statutes
  - FindLaw      (caselaw.findlaw.com) — Supreme Court opinions

Run:
    python fetch_documents.py                  # fetch all
    python fetch_documents.py --index          # fetch + index into vector store
    python fetch_documents.py --list           # show what will be fetched
"""
import os
import time
import argparse
import requests
from bs4 import BeautifulSoup

# ── Targets ────────────────────────────────────────────────────────────────────
STATUTES = [
    # (url, output_filename, friendly_name)
    ("https://www.law.cornell.edu/uscode/text/18/2",    "18_usc_002_principals.txt",          "18 U.S.C. § 2 — Principals"),
    ("https://www.law.cornell.edu/uscode/text/18/371",  "18_usc_371_conspiracy.txt",          "18 U.S.C. § 371 — Conspiracy"),
    ("https://www.law.cornell.edu/uscode/text/18/922",  "18_usc_922_firearms.txt",            "18 U.S.C. § 922 — Firearms Unlawful Acts"),
    ("https://www.law.cornell.edu/uscode/text/18/1028", "18_usc_1028_identity_theft.txt",     "18 U.S.C. § 1028 — Identity Theft"),
    ("https://www.law.cornell.edu/uscode/text/18/1030", "18_usc_1030_computer_fraud.txt",     "18 U.S.C. § 1030 — Computer Fraud (CFAA)"),
    ("https://www.law.cornell.edu/uscode/text/18/1341", "18_usc_1341_mail_fraud.txt",         "18 U.S.C. § 1341 — Mail Fraud"),
    ("https://www.law.cornell.edu/uscode/text/18/1343", "18_usc_1343_wire_fraud.txt",         "18 U.S.C. § 1343 — Wire Fraud"),
    ("https://www.law.cornell.edu/uscode/text/18/1349", "18_usc_1349_fraud_conspiracy.txt",   "18 U.S.C. § 1349 — Fraud Conspiracy"),
    ("https://www.law.cornell.edu/uscode/text/18/1512", "18_usc_1512_witness_tampering.txt",  "18 U.S.C. § 1512 — Witness Tampering"),
    ("https://www.law.cornell.edu/uscode/text/18/1951", "18_usc_1951_hobbs_act.txt",          "18 U.S.C. § 1951 — Hobbs Act (Extortion/Robbery)"),
    ("https://www.law.cornell.edu/uscode/text/18/2113", "18_usc_2113_bank_robbery.txt",       "18 U.S.C. § 2113 — Bank Robbery"),
    ("https://www.law.cornell.edu/uscode/text/18/2339B","18_usc_2339b_terrorism.txt",         "18 U.S.C. § 2339B — Material Support to Terrorism"),
    ("https://www.law.cornell.edu/uscode/text/18/3553", "18_usc_3553_sentencing_factors.txt", "18 U.S.C. § 3553 — Sentencing Factors"),
    ("https://www.law.cornell.edu/uscode/text/18/3582", "18_usc_3582_compassionate_release.txt","18 U.S.C. § 3582 — Compassionate Release"),
    ("https://www.law.cornell.edu/uscode/text/21/841",  "21_usc_841_drug_penalties.txt",      "21 U.S.C. § 841 — Drug Manufacture & Distribution"),
    ("https://www.law.cornell.edu/uscode/text/21/846",  "21_usc_846_drug_conspiracy.txt",     "21 U.S.C. § 846 — Drug Conspiracy"),
]

CASES = [
    # (url, output_filename, friendly_name)
    ("https://caselaw.findlaw.com/court/us-supreme-court/372/335.html",
     "gideon_v_wainwright_372_us_335.txt", "Gideon v. Wainwright (1963)"),
    ("https://caselaw.findlaw.com/court/us-supreme-court/392/1.html",
     "terry_v_ohio_392_us_1.txt", "Terry v. Ohio (1968)"),
    ("https://caselaw.findlaw.com/court/us-supreme-court/466/668.html",
     "strickland_v_washington_466_us_668.txt", "Strickland v. Washington (1984)"),
    ("https://caselaw.findlaw.com/court/us-supreme-court/543/220.html",
     "us_v_booker_543_us_220.txt", "United States v. Booker (2005)"),
    ("https://caselaw.findlaw.com/court/us-supreme-court/573/373.html",
     "riley_v_california_573_us_373.txt", "Riley v. California (2014)"),
]

STATUTE_DIR = "documents/federal_statutes"
OPINION_DIR = "documents/court_opinions"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}


# ── Fetchers ───────────────────────────────────────────────────────────────────

def fetch_cornell_statute(url: str, name: str) -> str:
    """Fetch a statute page from Cornell LII and extract the statute text."""
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    # Cornell wraps statute text in <div class="field-items"> or <section>
    content_div = (
        soup.find("div", class_="field-items")
        or soup.find("section", class_="primary-content")
        or soup.find("div", id="statute-body")
        or soup.find("div", class_="usc-statute-body")
    )

    if content_div:
        text = content_div.get_text(separator="\n", strip=True)
    else:
        # Fallback: grab all paragraph text
        text = "\n".join(p.get_text(strip=True) for p in soup.find_all("p"))

    header = f"SOURCE: Cornell Legal Information Institute — {url}\n"
    header += f"STATUTE: {name}\n"
    header += "=" * 60 + "\n\n"
    return header + text


def fetch_findlaw_opinion(url: str, name: str) -> str:
    """Fetch a Supreme Court opinion from FindLaw and extract the opinion text."""
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    # FindLaw opinion text is usually in <div class="caselawcontent"> or <article>
    content = (
        soup.find("div", class_="caselawcontent")
        or soup.find("div", class_="case-content")
        or soup.find("article")
        or soup.find("div", id="opinion-content")
    )

    if content:
        text = content.get_text(separator="\n", strip=True)
    else:
        text = "\n".join(p.get_text(strip=True) for p in soup.find_all("p"))

    header = f"SOURCE: FindLaw Case Law — {url}\n"
    header += f"CASE: {name}\n"
    header += "=" * 60 + "\n\n"
    return header + text


def fetch_all(skip_existing: bool = True) -> list[str]:
    """Fetch all statutes and opinions. Returns list of saved file paths."""
    os.makedirs(STATUTE_DIR, exist_ok=True)
    os.makedirs(OPINION_DIR, exist_ok=True)

    saved = []

    print("\n── Federal Statutes (Cornell LII) ──────────────────────")
    for url, filename, name in STATUTES:
        out_path = os.path.join(STATUTE_DIR, filename)
        if skip_existing and os.path.exists(out_path):
            print(f"  [skip]  {name}")
            saved.append(out_path)
            continue
        try:
            print(f"  Fetching {name} ...", end=" ", flush=True)
            text = fetch_cornell_statute(url, name)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(text)
            print(f"saved ({len(text):,} chars)")
            saved.append(out_path)
            time.sleep(1.0)   # be polite to the server
        except Exception as exc:
            print(f"ERROR: {exc}")

    print("\n── Supreme Court Opinions (FindLaw) ────────────────────")
    for url, filename, name in CASES:
        out_path = os.path.join(OPINION_DIR, filename)
        if skip_existing and os.path.exists(out_path):
            print(f"  [skip]  {name}")
            saved.append(out_path)
            continue
        try:
            print(f"  Fetching {name} ...", end=" ", flush=True)
            text = fetch_findlaw_opinion(url, name)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(text)
            print(f"saved ({len(text):,} chars)")
            saved.append(out_path)
            time.sleep(1.5)
        except Exception as exc:
            print(f"ERROR: {exc}")

    return saved


def index_documents(file_paths: list[str]):
    """Index fetched documents into the shared vector store."""
    from main import add_document_to_store

    type_map = {
        STATUTE_DIR: "federal_statute",
        OPINION_DIR: "court_opinion",
    }

    print("\n── Indexing into vector store ──────────────────────────")
    total_chunks = 0
    for path in file_paths:
        folder = os.path.dirname(path)
        doc_type = type_map.get(folder, "other")
        _, n = add_document_to_store(path, doc_type)
        if n:
            print(f"  Indexed {os.path.basename(path)} ({n} chunks)")
            total_chunks += n
        else:
            print(f"  [already indexed] {os.path.basename(path)}")
    print(f"\nTotal new chunks added: {total_chunks}")


def list_targets():
    print("\n── Statutes to fetch ───────────────────────────────────")
    for _, filename, name in STATUTES:
        status = "exists" if os.path.exists(os.path.join(STATUTE_DIR, filename)) else "pending"
        print(f"  [{status:7}]  {name}")
    print("\n── Cases to fetch ──────────────────────────────────────")
    for _, filename, name in CASES:
        status = "exists" if os.path.exists(os.path.join(OPINION_DIR, filename)) else "pending"
        print(f"  [{status:7}]  {name}")


# ── CLI ────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch U.S. criminal law documents from public sources.")
    parser.add_argument("--index",       action="store_true", help="Index fetched documents into vector store after downloading")
    parser.add_argument("--list",        action="store_true", help="List all documents that will be fetched")
    parser.add_argument("--force",       action="store_true", help="Re-fetch even if file already exists")
    args = parser.parse_args()

    if args.list:
        list_targets()
    else:
        saved = fetch_all(skip_existing=not args.force)
        print(f"\nDone. {len(saved)} document(s) ready in documents/")
        if args.index:
            index_documents(saved)
            print("\nAll documents indexed into the shared vector store.")
            print("Run: streamlit run app.py")
