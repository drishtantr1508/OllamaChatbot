from sqlmodel import Session, select
from .models import Conversation, Message
from typing import List, Optional

def create_conversation(session: Session, title: str) -> Conversation:
    conversation = Conversation(title=title)
    session.add(conversation)
    session.commit()
    session.refresh(conversation)
    return conversation

def get_conversations(session: Session, skip: int = 0, limit: int = 100) -> List[Conversation]:
    statement = select(Conversation).offset(skip).limit(limit).order_by(Conversation.created_at.desc())
    return session.exec(statement).all()

def get_conversation(session: Session, conversation_id: int) -> Optional[Conversation]:
    return session.get(Conversation, conversation_id)

def delete_conversation(session: Session, conversation_id: int):
    conversation = session.get(Conversation, conversation_id)
    if conversation:
        # Delete associated messages first
        statement = select(Message).where(Message.conversation_id == conversation_id)
        messages = session.exec(statement).all()
        for message in messages:
            session.delete(message)
            
        session.delete(conversation)
        session.commit()
        return True
    return False

def create_message(session: Session, conversation_id: int, role: str, content: str) -> Message:
    message = Message(conversation_id=conversation_id, role=role, content=content)
    session.add(message)
    session.commit()
    session.refresh(message)
    return message

def get_messages(session: Session, conversation_id: int) -> List[Message]:
    statement = select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at)
    return session.exec(statement).all()

def delete_message(session: Session, message_id: int):
    message = session.get(Message, message_id)
    if message:
        session.delete(message)
        session.commit()
        return True
    return False



