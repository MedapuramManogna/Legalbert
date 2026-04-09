import os
import logging
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, BackgroundTasks, HTTPException, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from pydantic import BaseModel
import requests
from dotenv import load_dotenv, dotenv_values

from ingest import ingest_path
from retriever import Retriever
from extractor import extract_pdf_pages
from cleaner import regex_clean
from case_comparer import compare_cases_juris_ai, detect_bias_juris_ai, compare_cases_radar_batch

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

"""FastAPI app entry for LexiGuard backend."""

# Load environment variables from common locations
try:
    # 1) Default cwd .env
    load_dotenv(override=True)
    # 2) Project root .env
    this_dir = os.path.dirname(__file__)
    project_root = os.path.abspath(os.path.join(this_dir, '..'))
    load_dotenv(os.path.join(project_root, '.env'), override=True)
    # 3) api_testing/.env
    load_dotenv(os.path.join(project_root, 'api_testing', '.env'), override=True)
    
app = FastAPI(title="LexiGuard Backend API")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Store ingestion status
ingestion_status = {
    "last_run": None,
    "running": False
}




class IngestRequest(BaseModel):
    path: Optional[str] = None
    reindex: Optional[bool] = False


class QueryRequest(BaseModel):
    query: str
    filters: Optional[Dict[str, Any]] = None
    k: Optional[int] = None





def inject_full_text(docs):
    from extractor import extract_pdf_pages
    from cleaner import regex_clean
    for d in docs:
        doc_id = d.get('doc_id') or d.get('tid')
        if not doc_id:
            continue
        info = _retriever.resolve_doc_source(doc_id)
        if info and info.get('source_path') and os.path.exists(info['source_path']):
            try:
                pages = extract_pdf_pages(info['source_path'])
                text = regex_clean(" ".join(pages))
                d['local_document_text'] = text[:15000] # Provide first ~15k chars to fit context
            except Exception as e:
                logger.warning(f"Failed to load text for {doc_id}: {e}")

class MetadataCompareRequest(BaseModel):
    docs: List[Dict[str, Any]]


class BatchRadarRequest(BaseModel):
    primary_doc: Dict[str, Any]
    other_docs: List[Dict[str, Any]]


class QueryRequest(BaseModel):
    query: str
    filters: Optional[Dict[str, Any]] = None
    k: Optional[int] = None


def run_ingestion(path: str, reindex: bool):
    """Background task for ingestion."""
    ingestion_status["running"] = True
    try:
        result = ingest_path(path, reindex_all=reindex)
        ingestion_status["last_run"] = result
        ingestion_status["running"] = False
        logger.info(f"Ingestion completed: {result}")
    except Exception as e:
        ingestion_status["last_run"] = {"status": "error", "error": str(e)}
        ingestion_status["running"] = False
        logger.error(f"Ingestion failed: {e}")


@app.post('/api/ingest')
async def api_ingest(body: IngestRequest, background_tasks: BackgroundTasks):
    """Start ingestion as background task."""
    target_path = body.path or os.getenv('DEFAULT_INGEST_PATH')
    if not target_path:
        return {"status": "error", "error": "path is required"}
    
    if ingestion_status["running"]:
        return {"status": "error", "error": "Ingestion already running"}
    
    # Start background task
    background_tasks.add_task(run_ingestion, target_path, bool(body.reindex))
    
    return {
        "status": "started",
        "message": f"Ingestion started for path: {target_path}",
        "reindex": bool(body.reindex)
    }


@app.get('/api/ingest/status')
async def ingest_status():
    """Get last ingestion run summary."""
    return {
        "running": ingestion_status["running"],
        "last_run": ingestion_status["last_run"]
    }


# Singleton retriever instance
_retriever = Retriever()


@app.post('/api/query')
async def api_query(body: QueryRequest):
    try:
        payload, _em, _cm, _am = _retriever.query(
            query=body.query,
            filters=body.filters,
            k=body.k,
        )
        return JSONResponse(content=payload)
    except RuntimeError as e:
        msg = str(e)
        if msg == 'embedding_failed':
            raise HTTPException(status_code=503, detail="Embedding service unavailable")
        if msg == 'chroma_query_failed':
            raise HTTPException(status_code=500, detail="Vector store query failed")
        raise HTTPException(status_code=500, detail="Unexpected server error")


@app.get('/api/document/serve')
async def serve_document(id: str = Query(..., description="Stable document id"), download: bool = False):
    info = _retriever.resolve_doc_source(id)
    if not info or not info.get('source_path') or not os.path.exists(info['source_path']):
        raise HTTPException(status_code=404, detail="Document not found")
    headers = {}
    filename = os.path.basename(info['source_path'])
    if download:
        headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    return FileResponse(info['source_path'], media_type='application/pdf', headers=headers)


@app.get('/api/document/text')
async def document_text(id: str = Query(...), page: int = Query(..., ge=1, description="1-indexed page number")):
    info = _retriever.resolve_doc_source(id)
    if not info or not info.get('source_path') or not os.path.exists(info['source_path']):
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        pages = extract_pdf_pages(info['source_path'])
        if page < 1 or page > len(pages):
            raise HTTPException(status_code=400, detail=f"page must be between 1 and {len(pages)}")
        raw = pages[page - 1]
        cleaned = regex_clean(raw)
        return {"doc_id": id, "page": page, "text": cleaned}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to extract page text")



@app.get('/api/document/summarize')
async def api_document_summarize(id: str = Query(..., description='Document ID')):
    info = _retriever.resolve_doc_source(id)
    if not info or not info.get('source_path') or not os.path.exists(info['source_path']):
        raise HTTPException(status_code=404, detail="Document not found")
    
    try:
        pages = extract_pdf_pages(info['source_path'])
        raw = " ".join(pages)
        cleaned_text = regex_clean(raw)
    except Exception as e:
        logger.exception("Failed to extract text for summarization")
        raise HTTPException(status_code=500, detail="Failed to extract document text")
        
    try:
        import google.generativeai as genai
    except ImportError:
        raise HTTPException(status_code=500, detail='google-generativeai not installed on server')

    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        raise HTTPException(status_code=500, detail='Missing GEMINI_API_KEY')

    genai.configure(api_key=api_key)
    model_name = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')

    system_prompt = (
        "You are a Supreme-level Legal Analyst AI trained on Indian judiciary data. "
        "Read the entire judgment text and produce the most accurate, human-readable, context-rich summary. "
        "Use clear formal legal English; no fluff; if unknown say 'Not clearly stated in text.' "
        "Return Markdown with EXACT sections: \n\n"
        "Case Overview:\n"
        "Background Facts:\n"
        "Key Legal Issues:\n- ...\n"
        "Arguments Presented:\n"
        "Court’s Analysis and Reasoning:\n"
        "Final Judgment / Decision:\n"
        "Outcome Summary:\n"
        "Legal Significance:\n"
    )

    user_prompt = (
        "Summarize the following Indian judgment. Remove headers/footers, and redundant tags that may remain. "
        "Keep legal precision.\n\n"
        f"Title: {info.get('case_title', 'Unknown')}\n\n"
        "Full Cleaned Judgment Text:\n" + cleaned_text[:30000] # limit len to Avoid token limits
    )

    try:
        generation_config = {
            'temperature': 0.2,
            'top_p': 0.95,
            'top_k': 40,
            'max_output_tokens': 4096,
        }
        from google.generativeai.types import HarmCategory, HarmBlockThreshold
        safety_settings = {
            HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
        }

        model = genai.GenerativeModel(model_name, generation_config=generation_config)
        resp = model.generate_content([system_prompt, user_prompt], safety_settings=safety_settings)
        
        summary_md = (resp.text or '').strip()
        if not summary_md:
            raise HTTPException(status_code=502, detail='Gemini returned empty summary')
            
    except Exception as e:
        logger.exception('Gemini summarization error')
        raise HTTPException(status_code=500, detail='Failed to generate summary')

    return JSONResponse(content={
        'id': id,
        'title': info.get('case_title', 'Unknown'),
        'summary_markdown': summary_md,
    })

@app.post('/api/compare')

async def api_compare(body: MetadataCompareRequest):
    """
    Compare two cases using Juris-AI logic (metadata-based).
    """
    try:
        inject_full_text(body.docs)
        result = compare_cases_juris_ai(body.docs)
        return result
    except Exception as e:
        logger.error(f"Error in Juris-AI comparison: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post('/api/compare-radar-batch')
async def api_compare_radar_batch(body: BatchRadarRequest):
    """
    Compare primary case against multiple cases (Radar phase only).
    """
    try:
        inject_full_text([body.primary_doc])
        inject_full_text(body.other_docs)
        result = compare_cases_radar_batch(body.primary_doc, body.other_docs)
        return result
    except Exception as e:
        logger.error(f"Error in batch radar comparison: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post('/api/detect-bias')
async def api_detect_bias(body: MetadataCompareRequest):
    """
    Detect judicial bias using the 6-part framework (metadata-based).
    """
    try:
        inject_full_text(body.docs)
        result = detect_bias_juris_ai(body.docs)
        return result
    except Exception as e:
        logger.error(f"Error in bias detection: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Uvicorn entry
if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='0.0.0.0', port=int(os.getenv('PORT', '8000')))
