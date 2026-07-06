from fastapi import FastAPI, HTTPException, Query
from db import get_connection
from schemas import MessageRequest
from llm import call_llm
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request
import os

app = FastAPI(title="Chatbot Backend Assignment")

USER_ID = 1
CONTEXT_WINDOW_SIZE = 5


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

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
def send_message(request: MessageRequest):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        is_new_conversation = request.conversation_id is None

        if is_new_conversation:
            title = request.content.strip()[:60]

            cursor.execute("""
                INSERT INTO conversations (user_id, title, created_at, updated_at)
                VALUES (%s, %s, NOW(), NOW())
            """, (USER_ID, title))

            conversation_id = cursor.lastrowid

        else:
            conversation_id = request.conversation_id

            cursor.execute("""
                SELECT id, title 
                FROM conversations
                WHERE id = %s AND user_id = %s
            """, (conversation_id, USER_ID))

            conversation = cursor.fetchone()

            if conversation is None:
                raise HTTPException(status_code=404, detail="Conversation not found")

            title = conversation["title"]

        cursor.execute("""
            INSERT INTO messages (conversation_id, role, content, created_at)
            VALUES (%s, 'user', %s, NOW())
        """, (conversation_id, request.content))

        user_message_id = cursor.lastrowid

        cursor.execute("""
            SELECT id, conversation_id, role, content, created_at
            FROM messages
            WHERE id = %s
        """, (user_message_id,))

        user_message = cursor.fetchone()

        cursor.execute("""
            SELECT role, content
            FROM messages
            WHERE conversation_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT %s
        """, (conversation_id, CONTEXT_WINDOW_SIZE))

        recent_messages = cursor.fetchall()
        recent_messages.reverse()

        prompt_messages = [
            {
                "role": "system",
                "content": "You are a helpful chatbot assistant. Answer clearly and simply."
            }
        ]

        for msg in recent_messages:
            prompt_messages.append({
                "role": msg["role"],
                "content": msg["content"]
            })

        assistant_text = call_llm(prompt_messages)

        cursor.execute("""
            INSERT INTO messages (conversation_id, role, content, created_at)
            VALUES (%s, 'assistant', %s, NOW())
        """, (conversation_id, assistant_text))

        assistant_message_id = cursor.lastrowid

        cursor.execute("""
            SELECT id, conversation_id, role, content, created_at
            FROM messages
            WHERE id = %s
        """, (assistant_message_id,))

        assistant_message = cursor.fetchone()

        cursor.execute("""
            UPDATE conversations
            SET updated_at = NOW()
            WHERE id = %s
        """, (conversation_id,))

        conn.commit()

        response = {
            "conversation_id": conversation_id,
            "user_message": user_message,
            "assistant_message": assistant_message
        }

        if is_new_conversation:
            response["title"] = title

        return response

    except Exception as e:
        conn.rollback()
        raise e

    finally:
        cursor.close()
        conn.close()


@app.get("/conversations")
def get_conversations(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1)
):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        offset = (page - 1) * limit

        cursor.execute("""
            SELECT id, title, updated_at
            FROM conversations
            WHERE user_id = %s
            ORDER BY updated_at DESC
            LIMIT %s OFFSET %s
        """, (USER_ID, limit, offset))

        conversations = cursor.fetchall()

        cursor.execute("""
            SELECT COUNT(*) AS total_count
            FROM conversations
            WHERE user_id = %s
        """, (USER_ID,))

        total_count = cursor.fetchone()["total_count"]

        return {
            "conversations": conversations,
            "page": page,
            "limit": limit,
            "total_count": total_count
        }

    finally:
        cursor.close()
        conn.close()


@app.get("/conversations/{conversation_id}/messages")
def get_messages(
    conversation_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1)
):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        offset = (page - 1) * limit

        cursor.execute("""
            SELECT id, conversation_id, role, content, created_at
            FROM messages
            WHERE conversation_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT %s OFFSET %s
        """, (conversation_id, limit, offset))

        messages = cursor.fetchall()
        messages.reverse()

        cursor.execute("""
            SELECT COUNT(*) AS total_count
            FROM messages
            WHERE conversation_id = %s
        """, (conversation_id,))

        total_count = cursor.fetchone()["total_count"]

        return {
            "messages": messages,
            "page": page,
            "limit": limit,
            "total_count": total_count
        }

    finally:
        cursor.close()
        conn.close()