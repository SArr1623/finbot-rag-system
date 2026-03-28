import logging
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from guardrails.input_guardrails import run_input_guards

logger = logging.getLogger(__name__)

class GuardrailMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # We only apply guardrails to the /chat endpoint
        if request.url.path == "/chat" and request.method == "POST":
            # NOTE: In a real middleware, you'd need to consume the body and then re-set it
            # since await request.json() exhausts the stream.
            # For simplicity in this RAG, we call guards inside the endpoint directly
            # but this middleware skeleton is provided as per requested architecture.
            pass
            
        response = await call_next(request)
        return response
