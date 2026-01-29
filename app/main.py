import uvicorn
import os
import sys
from fastapi import FastAPI, Depends
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import asyncio
import time
import logging
from loguru import logger
from models.exception_classes import AppException
from dotenv import load_dotenv

load_dotenv()


logger.add(
    "logs/transcription-api.log",
    level=os.environ.get("LOGLEVEL", "DEBUG"),
    rotation="5 MB",
    retention="30 days",
    enqueue=True,
    delay=True
)

logger.debug("🚀 Starting Speech to Text API...")


async def verify_auth(req: Request):
    try:
        req_token = req.headers.get("authorization") or req.headers.get("Authorization") or req.headers.get("secret")
        if not req_token:
            logger.warning("⚠️ Missing authorization token")
            raise HTTPException(status_code=401, detail="Missing Authorization header")

        token = req_token.split(None, 1)[1] if req_token.lower().startswith("bearer ") else req_token
        expected = os.getenv("AUTH_TOKEN")

        if not expected:
            logger.error("❌ AUTH_TOKEN not set")
            raise HTTPException(status_code=500, detail="Server misconfigured")

        if token != expected:
            logger.warning("⚠️ Invalid authorization token")
            raise HTTPException(status_code=401, detail="Invalid token")

    except Exception as e:
        logger.error(f"❌ Authorization error (Unauthorized request): {e}")
        raise HTTPException(status_code=401, detail="Unauthorized")


api_limit = asyncio.Semaphore(50) # Max 50 concurrent requests

app = FastAPI(title="Speech to Text API",
              dependencies=[Depends(verify_auth)])

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # restrict later
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

 
@app.middleware("http")
async def limit_concurrency(request: Request, call_next):

    if api_limit._value <= 0:
        return JSONResponse(
        status_code=503,
        content={"error": "Server is busy", "message": "Too many concurrent requests"}
    )
    
    try:
        response = await call_next(request)
        return response
    finally:
        api_limit.release()



@app.exception_handler(AppException)
async def http_exception_handler(request: Request, exc: AppException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": exc.message},
    )



@app.get("/")
def root():
    return {"message": "Welcome to the Speech to Text API"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000)
