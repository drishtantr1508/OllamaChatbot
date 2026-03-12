from sqlmodel import Session, select
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.documents import Document
from .database import engine
from .models import Message
from .ingestion import get_vectorstore
# Import llm from chain.py. 
# Ensure chain.py does NOT import memory to avoid circular dependency.
from .chain import llm 

def update_conversation_summary(conversation_id: int):
    """
    Summarizes the conversation history (older than last 20 messages) 
    and stores the summary in the vector store.
    """
    with Session(engine) as session:
        # Fetch all messages
        statement = select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at)
        messages = session.exec(statement).all()
        
        # We need at least 21 messages to start summarizing (keep last 20 intact in DB for direct context)
        if len(messages) <= 20:
            return 
            
        # Old messages to summarize
        old_messages = messages[:-20]
        
        # Format for summarization
        conversation_text = ""
        for msg in old_messages:
            conversation_text += f"{msg.role.upper()}: {msg.content}\n"
            
        # Generate Summary
        system_prompt = "You are a helpful assistant. Summarize the following conversation history into a concise paragraph that captures the key details, decisions, and context. This summary will be used to recall previous interactions."
        
        try:
            response = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=conversation_text)
            ])
            summary_text = response.content
            
            # Update Vector Store
            vectorstore = get_vectorstore(conversation_id)
            
            # Define a fixed ID for the summary of this conversation
            summary_id = f"summary_{conversation_id}"
            
            # Delete existing summary if it exists (by ID)
            # vectorstore.delete([summary_id]) # Might raise error if not found? 
            # Chroma delete is tolerant or we can check. 
            # Safest is to just try add, but we want to avoid duplicates.
            # Using ids param in add_documents usually upserts in Chroma?
            # Let's try delete first inside a try/except just in case.
            try:
                # Note: Langchain Chroma implementation varies on delete.
                # Common way: vectorstore.delete(ids=[...])
                vectorstore.delete(ids=[summary_id])
            except Exception:
                pass # Ignore if not found
                
            # Add new summary
            doc = Document(
                page_content=summary_text,
                metadata={
                    "conversation_id": str(conversation_id),
                    "type": "summary"
                }
            )
            
            # Upsert using id
            vectorstore.add_documents([doc], ids=[summary_id])
            
        except Exception as e:
            print(f"Error updating conversation summary: {e}")
