import os
import shutil
from fastapi import UploadFile
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document

# Configuration
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
EMBEDDING_MODEL = "nomic-embed-text"
CHROMA_DB_DIR = "./chroma_db"
UPLOAD_DIR = "./uploads"

# Ensure upload directory exists
os.makedirs(UPLOAD_DIR, exist_ok=True)

def get_vectorstore(conversation_id: int):
    """
    Returns the persistent Chroma vector store for a specific conversation.
    Path: ./chroma_db/conversation_{id}
    """
    persist_dir = os.path.join(CHROMA_DB_DIR, f"conversation_{conversation_id}")
    embeddings = OllamaEmbeddings(
        model=EMBEDDING_MODEL,
        base_url=OLLAMA_BASE_URL,
    )
    return Chroma(
        persist_directory=persist_dir,
        embedding_function=embeddings
    )

async def ingest_document(file: UploadFile, conversation_id: int, message_id: int) -> str:
    """
    Ingests a document attached to a specific message.
    Saves the file persistently and indexes it in Chroma.
    """
    # 1. Save file persistently
    user_upload_dir = os.path.join(UPLOAD_DIR, str(conversation_id))
    os.makedirs(user_upload_dir, exist_ok=True)
    
    file_path = os.path.join(user_upload_dir, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    try:
        # ... (Loading logic same as before) ...
        # 2. Load Document
        documents = []
        if file.filename.endswith(".pdf"):
            loader = PyPDFLoader(file_path)
            documents = loader.load()
        elif file.filename.endswith(".txt"):
            loader = TextLoader(file_path)
            documents = loader.load()
        else:
            return "Unsupported file type. Please upload .pdf or .txt"

        # 3. Split Text
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            add_start_index=True
        )
        chunks = text_splitter.split_documents(documents)
        
        if not chunks:
            return "No content found in document."

        # 4. Add Metadata
        for chunk in chunks:
            chunk.metadata["conversation_id"] = str(conversation_id)
            chunk.metadata["message_id"] = str(message_id) # Link to specific message
            chunk.metadata["type"] = "document"
            chunk.metadata["source"] = file.filename

        # 5. Index into Chroma
        # ISOLATION: Use the specific vector store for this conversation
        vectorstore = get_vectorstore(conversation_id)
        vectorstore.add_documents(chunks)
        
        return file_path
        
    except Exception as e:
        print(f"Error ingesting document: {str(e)}")
        # If ingestion fails, we might still want to keep the file, or delete it.
        # For now, let's keep it but return empty string to indicate failure in main logic
        return ""
