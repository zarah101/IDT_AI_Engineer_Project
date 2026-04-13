#Ingest - taking a textbook and cutting it into flashcards
#document -> chunks -> searchable
#ingest.py prepares raw documents so they can be embedded and searched by the RAG system


from langchain.text_splitter import RecursiveCharacterTextSplitter
from pypdf import PdfReader
import os


def load_pdf(file_path: str) -> str:
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    return text


def load_all_documents(data_folder: str = "data") -> str:

    if not os.path.isdir(data_folder):
        raise FileNotFoundError(
            f"Data folder '{data_folder}' not found. "
            "Create it and add .pdf or .txt files before running ingestion."
        )

    all_text = ""
    files_found = 0

    for file_name in os.listdir(data_folder):
        file_path = os.path.join(data_folder, file_name)
        try:
            if file_name.endswith(".pdf"):
                print(f"Loading PDF: {file_name}")
                all_text += load_pdf(file_path)
                files_found += 1
            elif file_name.endswith(".txt"):
                print(f"Loading TXT: {file_name}")
                with open(file_path, "r", encoding="utf-8") as f:
                    all_text += f.read()
                files_found += 1
        except Exception as e:
            print(f"  Warning: could not load '{file_name}': {e}")

    if files_found == 0:
        raise ValueError(f"No .pdf or .txt files found in '{data_folder}'.")

    return all_text


def chunk_text(text: str) -> list[str]:
    # no empty text
    if not text.strip():
        raise ValueError("Input text is empty — nothing to chunk.")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50
    )
    return splitter.split_text(text)


if __name__ == "__main__":
    print("Starting ingestion...")

    text = load_all_documents("data")
    chunks = chunk_text(text)

    print(f"\nTotal characters loaded: {len(text)}")
    print(f"Total chunks created   : {len(chunks)}")
    print("\nSample chunks:\n")
    for i, chunk in enumerate(chunks[:5]):
        print(f"\nChunk {i+1}:\n{chunk}")