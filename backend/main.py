from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlmodel import Session
from typing import List, Dict
from pydantic import BaseModel
from .database import create_db_and_tables, get_session, engine
from .models import Conversation, Message
from . import crud, ingestion, chain, memory
from contextlib import asynccontextmanager
from fastapi import Form

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield

app = FastAPI(lifespan=lifespan)


@app.get("/")
def read_root():
    return {"message": "Ollama Chatbot API is running"}

@app.post("/conversations/", response_model=Conversation)
def create_conversation(title: str, session: Session = Depends(get_session)):
    return crud.create_conversation(session, title)

@app.get("/conversations/", response_model=List[Conversation])
def read_conversations(skip: int = 0, limit: int = 100, session: Session = Depends(get_session)):
    return crud.get_conversations(session, skip=skip, limit=limit)

@app.get("/conversations/{conversation_id}", response_model=Conversation)
def read_conversation(conversation_id: int, session: Session = Depends(get_session)):
    conversation = crud.get_conversation(session, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation

@app.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: int, session: Session = Depends(get_session)):
    success = crud.delete_conversation(session, conversation_id)
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"ok": True}

@app.get("/conversations/{conversation_id}/messages/", response_model=List[Message])
def read_messages(conversation_id: int, session: Session = Depends(get_session)):
    return crud.get_messages(session, conversation_id)

@app.delete("/messages/{message_id}")
def delete_message(message_id: int, session: Session = Depends(get_session)):
    success = crud.delete_message(session, message_id)
    if not success:
        raise HTTPException(status_code=404, detail="Message not found")
    return {"ok": True}



@app.post("/chat")
async def chat(
    conversation_id: int = Form(...),
    content: str = Form(...),
    file: UploadFile = File(None),
    session: Session = Depends(get_session)
):
    # 1. Check conversation exists
    conversation = crud.get_conversation(session, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # 2. Add USER Message to SQL
    # We need to know the document path if a file is uploaded
    doc_path = None
    doc_filename = None

    # NEW: Fetch Recent History manually
    recent_messages = chain.get_recent_messages(conversation_id)
    
    # Create the user message first to get an ID? 
    # Actually, we need the ID to tag the chunk metadata.
    # So: Create Message -> Get ID -> Ingest -> Update Message with path?
    # Or: Ingest -> Get Path -> Create Message?
    # But Ingestion needs message_id for metadata linkage.
    # Solution: Create Message with null path -> Ingest -> Update Message.
    
    user_msg = crud.create_message(session, conversation_id, "user", content)
    # commenting above code mitigates creation of message in db before we get full response from our model and second it avoids repeating of messages. 
    #but also creates issue of not saving document path in db because it cannot get message id before adding the input as a message in db.
    
    if file:
        doc_filename = file.filename
        # Ingest
        doc_path = await ingestion.ingest_document(file, conversation_id, user_msg.id)
        
        # Update User Message with file info
        user_msg.document_filename = doc_filename
        user_msg.document_path = doc_path
        session.add(user_msg)
        session.commit()
    
    
    # 4. Initialize RAG Chain (Global)
    rag_chain = chain.create_rag_chain(conversation_id)
    
    

    # 5. Stream Response
    async def stream_generator():
        full_response = ""
        
        try:
            # We pass input and chat_history explicitly
            # Use astream for async streaming
            async for chunk in rag_chain.astream({"input": content, "chat_history": recent_messages}):
                if "answer" in chunk:
                    text_chunk = chunk["answer"]
                    if text_chunk:
                        full_response += text_chunk
                        yield text_chunk
        except Exception as e:
            yield f"Error: {str(e)}"
        
        # 6. Save Assistant Message (SQL)
        if full_response:
            # user_msg = crud.create_message(session, conversation_id, "user", content)
            with Session(engine) as new_session:
                crud.create_message(new_session, conversation_id, "assistant", full_response)
                
            # 7. Update Conversation Summary (Vector Store)
            # This summarizes older messages if necessary
            memory.update_conversation_summary(conversation_id)

    return StreamingResponse(stream_generator(), media_type="text/plain")
