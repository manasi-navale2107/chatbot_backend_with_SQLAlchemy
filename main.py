from fastapi import FastAPI, HTTPException, Query, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from sqlalchemy.orm import Session
from datetime import datetime
import os

from db import get_db, Base, engine
from models import Conversation, Message
from schemas import MessageRequest
from llm import call_llm

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Chatbot Backend Assignment")

USER_ID = 1
CONTEXT_WINDOW_SIZE = 5

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount(
    "/static",
    StaticFiles(directory=os.path.join(BASE_DIR, "static")),
    name="static"
)

templates = Jinja2Templates(
    directory=os.path.join(BASE_DIR, "templates")
)


@app.get("/", response_class=HTMLResponse)
def chatbot_ui(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )


@app.post("/messages")
def send_message(
    request: MessageRequest,
    db: Session = Depends(get_db)
):
    is_new_conversation = request.conversation_id is None

    if is_new_conversation:
        title = request.content.strip()[:60]

        conversation = Conversation(
            user_id=USER_ID,
            title=title,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )

        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    else:
        conversation = db.query(Conversation).filter(
            Conversation.id == request.conversation_id,
            Conversation.user_id == USER_ID
        ).first()

        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")

        title = conversation.title

    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=request.content,
        created_at=datetime.utcnow()
    )

    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    recent_messages = db.query(Message).filter(
        Message.conversation_id == conversation.id
    ).order_by(
        Message.created_at.desc(),
        Message.id.desc()
    ).limit(CONTEXT_WINDOW_SIZE).all()

    recent_messages.reverse()

    prompt_messages = [
        {
            "role": "system",
            "content": "You are a helpful chatbot assistant. Answer clearly and simply."
        }
    ]

    for msg in recent_messages:
        prompt_messages.append({
            "role": msg.role,
            "content": msg.content
        })

    assistant_text = call_llm(prompt_messages)

    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=assistant_text,
        created_at=datetime.utcnow()
    )

    db.add(assistant_message)

    conversation.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(assistant_message)

    response = {
        "conversation_id": conversation.id,
        "user_message": {
            "id": user_message.id,
            "conversation_id": user_message.conversation_id,
            "role": user_message.role,
            "content": user_message.content,
            "created_at": user_message.created_at
        },
        "assistant_message": {
            "id": assistant_message.id,
            "conversation_id": assistant_message.conversation_id,
            "role": assistant_message.role,
            "content": assistant_message.content,
            "created_at": assistant_message.created_at
        }
    }

    if is_new_conversation:
        response["title"] = title

    return response


@app.get("/conversations")
def get_conversations(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1),
    db: Session = Depends(get_db)
):
    offset = (page - 1) * limit

    conversations = db.query(Conversation).filter(
        Conversation.user_id == USER_ID
    ).order_by(
        Conversation.updated_at.desc()
    ).limit(limit).offset(offset).all()

    total_count = db.query(Conversation).filter(
        Conversation.user_id == USER_ID
    ).count()

    return {
        "conversations": [
            {
                "id": conv.id,
                "title": conv.title,
                "updated_at": conv.updated_at
            }
            for conv in conversations
        ],
        "page": page,
        "limit": limit,
        "total_count": total_count
    }


@app.get("/conversations/{conversation_id}/messages")
def get_messages(
    conversation_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1),
    db: Session = Depends(get_db)
):
    offset = (page - 1) * limit

    messages = db.query(Message).filter(
        Message.conversation_id == conversation_id
    ).order_by(
        Message.created_at.desc(),
        Message.id.desc()
    ).limit(limit).offset(offset).all()

    messages.reverse()

    total_count = db.query(Message).filter(
        Message.conversation_id == conversation_id
    ).count()

    return {
        "messages": [
            {
                "id": msg.id,
                "conversation_id": msg.conversation_id,
                "role": msg.role,
                "content": msg.content,
                "created_at": msg.created_at
            }
            for msg in messages
        ],
        "page": page,
        "limit": limit,
        "total_count": total_count
    }