from typing import List
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage
from langchain.chains.history_aware_retriever import create_history_aware_retriever
from langchain.chains.retrieval import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_ollama import ChatOllama
from sqlmodel import Session, select
from .database import engine
from .models import Message
import os
from .ingestion import get_vectorstore
from langchain.callbacks.base import BaseCallbackHandler

import time

class PromptDebugCallback(BaseCallbackHandler):
    def on_llm_start(self, serialized, prompts, **kwargs):
        self.start_time = time.time()
        print("\n" + "="*80)
        print("LLM CALLED WITH PROMPT:")
        print("="*80)
        
        for i, prompt in enumerate(prompts, 1):
            print(f"\n--- PROMPT {i} ---")
            print(prompt)
            print("\n" + "-"*80)
            
    def on_llm_end(self, response, **kwargs):
        duration = time.time() - self.start_time
        print(f"\n[TIMING] LLM Call took: {duration:.2f} seconds")
        print("="*80 + "\n")


# Configuration
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

# Initialize LLM
llm = ChatOllama(
    model=OLLAMA_MODEL, 
    base_url=OLLAMA_BASE_URL,
    callbacks=[PromptDebugCallback()],
    verbose = True
)

def get_recent_messages(conversation_id: int) -> List[BaseMessage]:
    """
    Fetches the last 20 messages from the database for the given conversation_id.
    """
    with Session(engine) as session:
        statement = select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at)
        messages = session.exec(statement).all()
        
        # Last 20 messages
        recent_messages = messages[-20:] if len(messages) > 20 else messages
        
        history = []
        for msg in recent_messages:
            if msg.role == "user":
                history.append(HumanMessage(content=msg.content))
            elif msg.role == "assistant":
                history.append(AIMessage(content=msg.content))
                
        return history

def create_rag_chain(conversation_id: int):
    """
    Creates the full RAG chain with isolated context.
    Now uses manual history injection instead of RunnableWithMessageHistory.
    """
    # ISOLATION: Get the specific store for this conversation
    vectorstore = get_vectorstore(conversation_id)
    
    # Retrieve documents/memories from THIS conversation only
    # Note: This will now retrive summaries (type='summary') and docs (type='document')
    # We might want to filter? The prompt says "use retrieved context...". 
    # Everything in the store is relevant context.
    retriever = vectorstore.as_retriever()

    # 1. Contextualize Question
    # Rephrases the latest user question using history to make it standalone
    contextualize_q_system_prompt = (
        "Given a chat history and the latest user question "
        "which might reference context in the chat history, "
        "formulate a standalone question which can be understood "
        "without the chat history. Do NOT answer the question, "
        "just reformulate it if needed and otherwise return it as is."
    )
    contextualize_q_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", contextualize_q_system_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )
    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_q_prompt
    )

    # 2. Answer Question
    # Uses the retrieved context to answer
    system_prompt = (
        "You are a helpful and polite AI assistant. Answer the user's question clearly and courteously. "
        "Use the following pieces of retrieved context (which includes summaries of older conversations and uploaded documents) to answer the question. "
        "If you don't know the answer, say that you don't know."
        "\n\n"
        "{context}"
    )
    qa_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", system_prompt),
            MessagesPlaceholder("chat_history"), # Chat history is now part of the final prompt too
            ("human", "{input}")
        ]
    )

    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)

    # 3. Combine
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)
    print(type(rag_chain))
    return rag_chain
