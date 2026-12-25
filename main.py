# FastAPI web server for CirculAI.

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

from agent.controller import has_api_key
from agent.memory import open_conversation
from agent.prompt import SYSTEM_PROMPT
from agent.workflow import reply

app = FastAPI(title="CirculAI — SDG 12 Waste Audit Advisor")
app.mount("/web", StaticFiles(directory=ROOT / "web"), name="web")
COOKIE = "ds314_session"


# Validates incoming chat messages from the browser.
class ChatInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=1500)


# Loads or resets the caller's cookie-backed session.
def browser_chat(request: Request, response: Response, *, reset: bool = False):
    current = request.cookies.get(COOKIE)
    token, conversation = open_conversation(current, reset=reset)
    if token != current:
        response.set_cookie(
            COOKIE,
            token,
            httponly=True,
            samesite="strict",
            secure=request.url.scheme == "https" or os.getenv("RENDER") == "true",
        )
    response.headers["Cache-Control"] = "no-store"
    return conversation


# Serves the main web interface.
@app.get("/")
def home():
    return FileResponse(ROOT / "web" / "index.html")


# Reports configuration status and current session messages.
@app.get("/api/session")
def session(request: Request, response: Response):
    conversation = browser_chat(request, response)
    with conversation.lock:
        configured = bool(SYSTEM_PROMPT.strip() and has_api_key())
        return {"configured": configured, "messages": list(conversation.messages)}


# Clears the current session history.
@app.post("/api/reset")
def reset(request: Request, response: Response):
    browser_chat(request, response, reset=True)
    return {"messages": []}


# Runs one turn through LangGraph and saves it in session memory.
@app.post("/api/chat")
def chat(body: ChatInput, request: Request, response: Response):
    conversation = browser_chat(request, response)
    if not conversation.lock.acquire(blocking=False):
        raise HTTPException(409, "Please wait for your previous message to finish.")
    try:
        result = reply(body.message, list(conversation.messages))
        conversation.remember(body.message, result["answer"])
        return result
    finally:
        conversation.lock.release()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
