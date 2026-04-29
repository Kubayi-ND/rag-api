"""FastAPI application for Startup Project Guide automation with RAG and streaming support."""

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from knowledge_base import KnowledgeBase, initialize_knowledge_base
from llm_service import LLMService
from config import KNOWLEDGE_BASE_PATH, TOP_K_RESULTS, MAX_CONTEXT_LENGTH
import os

# Initialize FastAPI app
app = FastAPI(
    title="Startup Project Guide API",
    description="AI-powered startup planning and guidance using RAG (Retrieval-Augmented Generation)",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",      # Next.js frontend dev
        "http://localhost:3001",      # Alternative dev port
        "http://127.0.0.1:3000",      # Localhost alias
        "http://127.0.0.1:3001",      # Localhost alias
        "http://localhost:8080",      # Vite dev port
        "http://localhost:5173",      # Vite default port
        
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
kb = None
llm = None


@app.on_event("startup")
async def startup_event():
    """Initialize knowledge base and LLM service on startup."""
    global kb, llm
    
    # Initialize knowledge base
    if os.path.exists(KNOWLEDGE_BASE_PATH):
        kb = initialize_knowledge_base(str(KNOWLEDGE_BASE_PATH))
    else:
        kb = KnowledgeBase()
        print(f"Warning: Knowledge base file not found at {KNOWLEDGE_BASE_PATH}")
    
    # Initialize LLM service
    llm = LLMService()
    print("Services initialized successfully")


# Request/Response Models
class QuestionRequest(BaseModel):
    question: str


class StartupIdeaRequest(BaseModel):
    idea_description: str


class StrategyRequest(BaseModel):
    topic: str


class DocumentRequest(BaseModel):
    document_type: str  # pitch_deck, business_plan, investor_update, product_roadmap
    topic: str


class RAGResponse(BaseModel):
    question: str
    answer: str
    context_used: list
    information_source: str  # "knowledge_base", "mixed", or "general_knowledge"
    source_note: str  # Transparency note about information source
    context_analysis: dict  # Relevance analysis metadata
    enrichment_applied: bool  # Whether AI enrichment was applied
    model: str


class StartupPlanResponse(BaseModel):
    startup_plan: str
    context_used: list
    information_source: str  # "knowledge_base" or "general_knowledge"
    context_analysis: dict  # Relevance analysis
    model: str


class StrategiesResponse(BaseModel):
    strategies: str
    context_used: list
    information_source: str  # "knowledge_base" or "general_knowledge"
    context_analysis: dict  # Relevance analysis
    model: str


class DocumentResponse(BaseModel):
    document_type: str
    content: str
    context_used: list
    information_source: str  # "knowledge_base" or "general_knowledge"
    context_analysis: dict  # Relevance analysis
    model: str


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "services": {
            "knowledge_base": kb is not None,
            "llm": llm is not None
        }
    }


# Core RAG endpoint - Answer founder questions with enhanced accuracy
@app.post("/ask", response_model=RAGResponse)
async def ask_startup_question(request: QuestionRequest):
    """
    Answer a startup-related question using enhanced RAG with AI thinking.
    
    The system:
    1. Retrieves relevant context with relevance scoring
    2. Analyzes context relevance
    3. Enriches context with AI reasoning for specificity
    4. Generates response with transparency about information source
    
    Args:
        request: Question from the founder
        
    Returns:
        Answer with context analysis, information source transparency, and enrichment details
    """
    if not kb or not llm:
        raise HTTPException(status_code=503, detail="Services not initialized")
    
    try:
        # Step 1: Retrieve relevant context with relevance scoring
        query_result = kb.query_with_relevance(request.question, n_results=TOP_K_RESULTS)
        
        # Get documents and relevance scores
        documents = query_result["documents"]
        relevance_scores = query_result["relevance_scores"]
        is_kb_match = query_result["is_relevant"]
        
        # Combine retrieved documents
        context = "\n\n".join(documents) if documents else ""
        
        # Truncate context if too long
        if len(context) > MAX_CONTEXT_LENGTH:
            context = context[:MAX_CONTEXT_LENGTH] + "..."
        
        # Step 2: Generate enhanced response with AI thinking and context analysis
        rag_result = llm.generate_rag_response_enhanced(
            request.question, 
            context, 
            relevance_scores=relevance_scores,
            is_kb_match=is_kb_match
        )
        
        # Step 3: Return answer with comprehensive metadata
        return RAGResponse(
            question=request.question,
            answer=rag_result[
                "answer"],
            context_used=documents,
            information_source=rag_result["information_source"],
            source_note=rag_result["source_note"],
            context_analysis=rag_result["context_analysis"],
            enrichment_applied=rag_result["enrichment_applied"],
            model="qwen2.5:0.5b"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing question: {str(e)}")


# Generate comprehensive startup plan with enhanced accuracy
@app.post("/startup-plan", response_model=StartupPlanResponse)
async def generate_startup_plan(request: StartupIdeaRequest):
    """
    Generate a comprehensive startup project guide with AI-enriched accuracy.
    
    Creates a structured plan including executive summary, market opportunity,
    go-to-market strategy, financial projections, team requirements, milestones,
    risks, metrics, and next steps.
    
    The system combines knowledge base context with AI enrichment for more specific
    and accurate recommendations.
    
    Args:
        request: Startup idea description
        
    Returns:
        Structured startup plan with context analysis and information source transparency
    """
    if not kb or not llm:
        raise HTTPException(status_code=503, detail="Services not initialized")
    
    try:
        # Retrieve relevant context with relevance scoring
        query_result = kb.query_with_relevance(request.idea_description, n_results=TOP_K_RESULTS)
        
        documents = query_result["documents"]
        relevance_scores = query_result["relevance_scores"]
        is_kb_match = query_result["is_relevant"]
        
        context = "\n\n".join(documents) if documents else ""
        
        if len(context) > MAX_CONTEXT_LENGTH:
            context = context[:MAX_CONTEXT_LENGTH] + "..."
        
        # Generate startup plan with enhancement
        plan_result = llm.generate_startup_plan(
            request.idea_description, 
            context, 
            is_kb_match=is_kb_match
        )
        
        return StartupPlanResponse(
            startup_plan=plan_result["plan"],
            context_used=documents,
            information_source=plan_result["information_source"],
            context_analysis=plan_result["context_analysis"],
            model="qwen2.5:0.5b"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating startup plan: {str(e)}")


# Generate strategies endpoint with AI enrichment
@app.post("/strategies", response_model=StrategiesResponse)
async def generate_strategies(request: StrategyRequest):
    """
    Generate strategic recommendations with AI-enriched accuracy.
    
    Provides actionable strategies with implementation steps and success metrics.
    Topics can include fundraising, customer acquisition, product development, etc.
    
    Combines knowledge base context with AI reasoning for more specific recommendations.
    
    Args:
        request: Topic to generate strategies for
        
    Returns:
        Strategic recommendations with context analysis and information source transparency
    """
    if not kb or not llm:
        raise HTTPException(status_code=503, detail="Services not initialized")
    
    try:
        # Retrieve relevant context with relevance scoring
        query_result = kb.query_with_relevance(request.topic, n_results=TOP_K_RESULTS)
        
        documents = query_result["documents"]
        relevance_scores = query_result["relevance_scores"]
        is_kb_match = query_result["is_relevant"]
        
        context = "\n\n".join(documents) if documents else ""
        
        if len(context) > MAX_CONTEXT_LENGTH:
            context = context[:MAX_CONTEXT_LENGTH] + "..."
        
        # Generate strategies with enhancement
        strategies_result = llm.generate_strategies(
            request.topic, 
            context, 
            is_kb_match=is_kb_match
        )
        
        return StrategiesResponse(
            strategies=strategies_result["strategies"],
            context_used=documents,
            information_source=strategies_result["information_source"],
            context_analysis=strategies_result["context_analysis"],
            model="qwen2.5:0.5b"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating strategies: {str(e)}")


# Generate documents endpoint with AI enrichment
@app.post("/generate-document", response_model=DocumentResponse)
async def generate_document(request: DocumentRequest):
    """
    Generate startup documents with AI-enriched accuracy.
    
    Supported document types:
    - pitch_deck: 10-slide pitch deck outline
    - business_plan: Detailed business plan
    - investor_update: Quarterly investor update
    - product_roadmap: 12-month product roadmap
    
    Combines knowledge base context with AI reasoning for more specific and accurate documents.
    
    Args:
        request: Document type and topic
        
    Returns:
        Generated document with context analysis and information source transparency
    """
    if not kb or not llm:
        raise HTTPException(status_code=503, detail="Services not initialized")
    
    try:
        # Retrieve relevant context with relevance scoring
        query_result = kb.query_with_relevance(request.topic, n_results=TOP_K_RESULTS)
        
        documents = query_result["documents"]
        relevance_scores = query_result["relevance_scores"]
        is_kb_match = query_result["is_relevant"]
        
        context = "\n\n".join(documents) if documents else ""
        
        if len(context) > MAX_CONTEXT_LENGTH:
            context = context[:MAX_CONTEXT_LENGTH] + "..."
        
        # Generate document with enhancement
        doc_result = llm.generate_document(
            request.document_type,
            request.topic,
            context,
            is_kb_match=is_kb_match
        )
        
        return DocumentResponse(
            document_type=request.document_type,
            content=doc_result["document"],
            context_used=documents,
            information_source=doc_result["information_source"],
            context_analysis=doc_result["context_analysis"],
            model="qwen2.5:0.5b"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating document: {str(e)}")


# ==================== STREAMING ENDPOINTS ====================
# Real-time streaming versions of the API endpoints

@app.post("/ask-stream")
async def ask_startup_question_stream(request: QuestionRequest):
    """
    Stream startup question answers in real-time using Server-Sent Events (SSE).
    
    The response streams chunks as they're generated, enabling live display.
    
    Response format (JSONL):
    - First line: {"type": "metadata", "data": {...}} - Contains source info and context analysis
    - Middle lines: {"type": "content", "data": "chunk"} - Response content chunks
    - Last line: {"type": "done", "data": null} - Marks completion
    
    Args:
        request: Question from the founder
        
    Returns:
        StreamingResponse with JSONL content
    """
    if not kb or not llm:
        raise HTTPException(status_code=503, detail="Services not initialized")
    
    async def stream_response():
        try:
            # Retrieve relevant context with relevance scoring
            query_result = kb.query_with_relevance(request.question, n_results=TOP_K_RESULTS)
            
            documents = query_result["documents"]
            relevance_scores = query_result["relevance_scores"]
            is_kb_match = query_result["is_relevant"]
            
            # Combine retrieved documents
            context = "\n\n".join(documents) if documents else ""
            
            # Truncate context if too long
            if len(context) > MAX_CONTEXT_LENGTH:
                context = context[:MAX_CONTEXT_LENGTH] + "..."
            
            # Stream the enhanced response
            for chunk in llm.generate_rag_response_stream(
                request.question,
                context,
                relevance_scores=relevance_scores,
                is_kb_match=is_kb_match
            ):
                yield chunk
        except Exception as e:
            yield f'{{"type": "error", "data": "{str(e)}"}}\n'
    
    return StreamingResponse(stream_response(), media_type="application/x-ndjson")


@app.post("/startup-plan-stream")
async def generate_startup_plan_stream(request: StartupIdeaRequest):
    """
    Stream startup plan generation in real-time using Server-Sent Events (SSE).
    
    The response streams plan sections and details as they're generated.
    
    Response format (JSONL):
    - First line: {"type": "metadata", "data": {...}} - Contains source info
    - Middle lines: {"type": "content", "data": "chunk"} - Plan content chunks
    - Last line: {"type": "done", "data": null} - Marks completion
    
    Args:
        request: Startup idea description
        
    Returns:
        StreamingResponse with JSONL content
    """
    if not kb or not llm:
        raise HTTPException(status_code=503, detail="Services not initialized")
    
    async def stream_response():
        try:
            # Retrieve relevant context
            query_result = kb.query_with_relevance(request.idea_description, n_results=TOP_K_RESULTS)
            
            documents = query_result["documents"]
            relevance_scores = query_result["relevance_scores"]
            is_kb_match = query_result["is_relevant"]
            
            context = "\n\n".join(documents) if documents else ""
            
            if len(context) > MAX_CONTEXT_LENGTH:
                context = context[:MAX_CONTEXT_LENGTH] + "..."
            
            # Stream the startup plan
            for chunk in llm.generate_startup_plan_stream(
                request.idea_description,
                context,
                is_kb_match=is_kb_match
            ):
                yield chunk
        except Exception as e:
            yield f'{{"type": "error", "data": "{str(e)}"}}\n'
    
    return StreamingResponse(stream_response(), media_type="application/x-ndjson")


@app.post("/strategies-stream")
async def generate_strategies_stream(request: StrategyRequest):
    """
    Stream strategic recommendations in real-time using Server-Sent Events (SSE).
    
    Strategies are streamed as they're generated, enabling live display.
    
    Response format (JSONL):
    - First line: {"type": "metadata", "data": {...}} - Contains source info
    - Middle lines: {"type": "content", "data": "chunk"} - Strategy content chunks
    - Last line: {"type": "done", "data": null} - Marks completion
    
    Args:
        request: Topic to generate strategies for
        
    Returns:
        StreamingResponse with JSONL content
    """
    if not kb or not llm:
        raise HTTPException(status_code=503, detail="Services not initialized")
    
    async def stream_response():
        try:
            # Retrieve relevant context
            query_result = kb.query_with_relevance(request.topic, n_results=TOP_K_RESULTS)
            
            documents = query_result["documents"]
            relevance_scores = query_result["relevance_scores"]
            is_kb_match = query_result["is_relevant"]
            
            context = "\n\n".join(documents) if documents else ""
            
            if len(context) > MAX_CONTEXT_LENGTH:
                context = context[:MAX_CONTEXT_LENGTH] + "..."
            
            # Stream the strategies
            for chunk in llm.generate_strategies_stream(
                request.topic,
                context,
                is_kb_match=is_kb_match
            ):
                yield chunk
        except Exception as e:
            yield f'{{"type": "error", "data": "{str(e)}"}}\n'
    
    return StreamingResponse(stream_response(), media_type="application/x-ndjson")


@app.post("/generate-document-stream")
async def generate_document_stream(request: DocumentRequest):
    """
    Stream document generation in real-time using Server-Sent Events (SSE).
    
    Generated documents stream sections as they're created.
    
    Response format (JSONL):
    - First line: {"type": "metadata", "data": {...}} - Contains source info
    - Middle lines: {"type": "content", "data": "chunk"} - Document content chunks
    - Last line: {"type": "done", "data": null} - Marks completion
    
    Supported document types:
    - pitch_deck: 10-slide pitch deck outline
    - business_plan: Detailed business plan
    - investor_update: Quarterly investor update
    - product_roadmap: 12-month product roadmap
    
    Args:
        request: Document type and topic
        
    Returns:
        StreamingResponse with JSONL content
    """
    if not kb or not llm:
        raise HTTPException(status_code=503, detail="Services not initialized")
    
    async def stream_response():
        try:
            # Retrieve relevant context
            query_result = kb.query_with_relevance(request.topic, n_results=TOP_K_RESULTS)
            
            documents = query_result["documents"]
            relevance_scores = query_result["relevance_scores"]
            is_kb_match = query_result["is_relevant"]
            
            context = "\n\n".join(documents) if documents else ""
            
            if len(context) > MAX_CONTEXT_LENGTH:
                context = context[:MAX_CONTEXT_LENGTH] + "..."
            
            # Stream the document
            for chunk in llm.generate_document_stream(
                request.document_type,
                request.topic,
                context,
                is_kb_match=is_kb_match
            ):
                yield chunk
        except Exception as e:
            yield f'{{"type": "error", "data": "{str(e)}"}}\n'
    
    return StreamingResponse(stream_response(), media_type="application/x-ndjson")


# Batch query endpoint
@app.post("/batch-ask")
async def batch_ask(requests: list[QuestionRequest]):
    """
    Process multiple questions in a batch request.
    
    Useful for processing multiple founder questions at once.
    
    Args:
        requests: List of questions
        
    Returns:
        List of answers
    """
    if not kb or not llm:
        raise HTTPException(status_code=503, detail="Services not initialized")
    
    results = []
    for req in requests:
        try:
            query_results = kb.query(req.question, n_results=TOP_K_RESULTS)
            context = "\n\n".join(query_results["documents"][0])
            
            if len(context) > MAX_CONTEXT_LENGTH:
                context = context[:MAX_CONTEXT_LENGTH] + "..."
            
            answer = llm.generate_rag_response(req.question, context)
            
            results.append({
                "question": req.question,
                "answer": answer,
                "status": "success"
            })
        except Exception as e:
            results.append({
                "question": req.question,
                "error": str(e),
                "status": "error"
            })
    
    return {"results": results, "total": len(results), "successful": sum(1 for r in results if r["status"] == "success")}


# Root endpoint
@app.get("/")
async def root():
    """Welcome endpoint with API documentation."""
    return {
        "title": "Startup Project Guide API",
        "description": "AI-powered startup planning using RAG (Retrieval-Augmented Generation) with real-time streaming",
        "version": "2.0.0",
        "endpoints": {
            "health": "GET /health",
            "ask": "POST /ask - Answer founder startup questions",
            "ask_stream": "POST /ask-stream - Stream answers in real-time (SSE)",
            "startup_plan": "POST /startup-plan - Generate comprehensive startup plan",
            "startup_plan_stream": "POST /startup-plan-stream - Stream plan in real-time (SSE)",
            "strategies": "POST /strategies - Generate strategic recommendations",
            "strategies_stream": "POST /strategies-stream - Stream strategies in real-time (SSE)",
            "generate_document": "POST /generate-document - Create startup documents",
            "generate_document_stream": "POST /generate-document-stream - Stream document in real-time (SSE)",
            "batch_ask": "POST /batch-ask - Process multiple questions",
        },
        "streaming": {
            "description": "All endpoints have -stream variants for real-time response generation",
            "format": "Server-Sent Events (JSONL format)",
            "message_types": [
                {"type": "metadata", "description": "Initial message with source info and context analysis"},
                {"type": "content", "description": "Content chunks streamed in real-time"},
                {"type": "done", "description": "Completion marker"},
                {"type": "error", "description": "Error message if something fails"}
            ]
        },
        "documentation": "/docs"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
