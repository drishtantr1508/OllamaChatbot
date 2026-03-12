# Ollama Chatbot App

A custom chatbot application built with **Ollama**, **FastAPI**, **SQLModel**, **PostgreSQL**, and **Streamlit**.

## Features
- **Local LLM Inference**: Uses Ollama to run models like Llama 3.2 locally.
- **Persistent History**: Stores conversations and messages in PostgreSQL.
- **Streaming Responses**: Real-time token streaming from the backend to the frontend.
- **Chat Interface**: Clean Streamlit UI with sidebar history management.

## Prerequisites
- **Python 3.10+**
- **PostgreSQL** (Local)
- **Ollama** (Running locally with a model pulled, e.g., `ollama pull llama3.2`)

## Setup

1. **Clone/Open the project**:
   ```bash
   cd OllamaChatbot
   ```

2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure Environment**:
   - Edit `.env` to match your PostgreSQL credentials and Ollama model.
   - Default `.env` assumes user `postgres` with password `password` on `localhost:5432`.

4. **Start Database (Optional)**:
   If you don't have local Postgres, use Docker:
   ```bash
   docker-compose up -d
   ```

## Running the App

1. **Start the Backend**:
   ```bash
   uvicorn backend.main:app --reload
   ```
   The API will be available at `http://localhost:8000`. Docs at `/docs`.

2. **Start the Frontend**:
   Open a new terminal:
   ```bash
   streamlit run frontend/app.py
   ```
   The UI will open in your browser at `http://localhost:8501`.

## Usage
1. Click **"New Chat"** in the sidebar.
2. Type a message in the chat input.
3. Watch the response stream in real-time.
4. Switch between conversations using the sidebar.
# OllamaChatbot
