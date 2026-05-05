from dotenv import load_dotenv
load_dotenv(dotenv_path="../.env")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from db.database import init_db
from routes.policies import router as policies_router
from routes.structured import router as structured_router

app = FastAPI(title="Oscar Guidelines API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()


app.include_router(policies_router)
app.include_router(structured_router)


@app.get("/health")
def health():
    return {"status": "ok"}
