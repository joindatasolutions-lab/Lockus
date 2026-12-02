import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI,HTTPException
from pydantic import BaseModel,Field
from .db import connect
from .engine import ask
from .seed import seed,ROOT

DB=os.getenv('KNOWLEDGE_DB',str(ROOT/'data/knowledge.sqlite3'))

@asynccontextmanager
async def lifespan(app):
    with connect(DB) as c:
        n=c.execute('select count(*) from documents').fetchone()[0]
    if not n:seed(DB)
    yield

app=FastAPI(title='Lockus Wialon Knowledge API (pilot)',version='0.2.0',lifespan=lifespan)
class Question(BaseModel):
    question:str=Field(min_length=5,max_length=1000)

@app.get('/health')
def health():return {'status':'ok','mode':'retrieval_only','wialon_live':False}

@app.get('/stats')
def stats():
    with connect(DB) as c:
        return {'documents':c.execute('select count(*) from documents').fetchone()[0],
                'hardware_verified':c.execute("select count(*) from hardware where status='official_listing'").fetchone()[0],
                'documents_reviewed':c.execute("select count(*) from documents where status='reviewed'").fetchone()[0]}

@app.post('/ask')
def ask_question(req:Question):
    with connect(DB) as c:return ask(c,req.question)
