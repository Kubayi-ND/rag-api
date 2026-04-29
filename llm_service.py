"""Service for interacting with Ollama LLM with enhanced RAG capabilities and streaming support."""

import json
import ollama
from config import (
    LLM_MODEL, OLLAMA_BASE_URL, DEVELOPER_MENTOR_ROLE, STARTUP_EXPERT_ROLE,
    ENRICHMENT_ENABLED, MAX_CONTEXT_LENGTH
)


class LLMService:
    """Service for interacting with Ollama with advanced RAG features and streaming."""

    def __init__(self, model: str = LLM_MODEL, base_url: str = OLLAMA_BASE_URL):
        """Initialize LLM service."""
        self.model = model
        self.base_url = base_url
        self.client = ollama.Client(host=base_url)

    def generate_response(self, prompt: str, system_role: str = None) -> str:
        """
        Generate a response from the LLM.
        
        Args:
            prompt: The user prompt
            system_role: Optional system role to set context
            
        Returns:
            Generated response text
        """
        messages = []
        
        if system_role:
            messages.append({"role": "system", "content": system_role})
        
        messages.append({"role": "user", "content": prompt})
        
        response = self.client.chat(
            model=self.model,
            messages=messages,
        )
        
        return response["message"]["content"]

    def generate_response_stream(self, prompt: str, system_role: str = None):
        """
        Generate a response from the LLM with streaming output.
        Yields response chunks as they're generated.
        
        Args:
            prompt: The user prompt
            system_role: Optional system role to set context
            
        Yields:
            Response chunks as they're generated
        """
        messages = []
        
        if system_role:
            messages.append({"role": "system", "content": system_role})
        
        messages.append({"role": "user", "content": prompt})
        
        response = self.client.chat(
            model=self.model,
            messages=messages,
            stream=True,
        )
        
        # Ollama returns an iterator of response objects
        for chunk in response:
            if "message" in chunk and "content" in chunk["message"]:
                yield chunk["message"]["content"]

    def analyze_context_relevance(self, question: str, context: str, relevance_scores: list = None) -> dict:
        """
        Analyze if retrieved context is truly relevant to the question.
        
        Args:
            question: The user's question
            context: The retrieved context
            relevance_scores: Vector similarity scores (optional)
            
        Returns:
            Dictionary with analysis results:
            - is_relevant: Boolean indicating relevance
            - relevance_reason: Explanation of relevance
            - confidence: Confidence level (0-1)
            - avg_score: Average relevance score if provided
        """
        analysis_prompt = f"""Analyze if the following context is truly relevant to answer the question.
Consider: Does the context address the key aspects of the question? Is it directly applicable?

Question: {question}

Context: {context}

Respond in JSON format:
{{
  "is_relevant": boolean,
  "reason": "brief explanation",
  "confidence": 0.0-1.0,
  "gap_areas": ["area1", "area2"] if not fully relevant
}}"""
        
        try:
            response = self.generate_response(analysis_prompt)
            # Extract JSON from response
            if "{" in response and "}" in response:
                json_str = response[response.find("{"):response.rfind("}")+1]
                analysis = json.loads(json_str)
            else:
                analysis = {
                    "is_relevant": True,
                    "reason": "Unable to parse detailed analysis",
                    "confidence": 0.5,
                    "gap_areas": []
                }
        except:
            analysis = {
                "is_relevant": True,
                "reason": "Analysis unavailable",
                "confidence": 0.5,
                "gap_areas": []
            }
        
        # Include vector scores if available
        if relevance_scores:
            analysis["avg_score"] = sum(relevance_scores) / len(relevance_scores)
        
        return analysis

    def enrich_context_with_ai_thinking(self, question: str, context: str) -> str:
        """
        Enrich retrieved context by having AI analyze and expand upon it with relevant reasoning.
        This adds AI thinking to improve the specificity and accuracy of responses.
        
        Args:
            question: The user's question
            context: The retrieved context from knowledge base
            
        Returns:
            Enriched context with AI analysis
        """
        enrichment_prompt = f"""You are an expert analyst. Analyze the following context and the question.
Provide deeper insights, corrections, and fill in gaps to make the context more specific and accurate.

Question: {question}

Original Context:
{context}

Provide enriched insights in this format:
[KEY INSIGHTS]: Direct answers to the question
[SPECIFIC DETAILS]: Additional specifics from your expertise
[CORRECTIONS/NUANCES]: Any corrections or nuances to the provided context
[GAPS FILLED]: Information not in context but relevant to the question

Be concise but specific. Focus on actionable insights."""
        
        enriched = self.generate_response(enrichment_prompt)
        return enriched

    def generate_rag_response_enhanced(self, question: str, context: str, 
                                      relevance_scores: list = None, 
                                      is_kb_match: bool = True) -> dict:
        """
        Generate an enhanced RAG response combining vector retrieval and AI thinking.
        
        Args:
            question: The user's question
            context: Retrieved context from knowledge base
            relevance_scores: Vector similarity scores (optional)
            is_kb_match: Whether context came from KB (True) or general knowledge (False)
            
        Returns:
            Dictionary with:
            - answer: The generated answer
            - information_source: 'knowledge_base', 'mixed', or 'general_knowledge'
            - context_analysis: Relevance analysis
            - source_note: Note about information source for transparency
        """
        # Analyze context relevance
        analysis = self.analyze_context_relevance(question, context, relevance_scores)
        
        # Enrich context if enabled and relevant
        enriched_context = context
        if ENRICHMENT_ENABLED and analysis.get("is_relevant", True):
            enriched_context = self.enrich_context_with_ai_thinking(question, context)
        
        # Determine information source
        if is_kb_match and analysis.get("is_relevant", True):
            information_source = "knowledge_base"
            source_note = "This response is based on information from our knowledge base."
        elif is_kb_match and not analysis.get("is_relevant", True):
            information_source = "mixed"
            source_note = "The knowledge base had some relevant information, but I've supplemented it with general expertise for completeness."
        else:
            information_source = "general_knowledge"
            source_note = "⚠️ NOTE: Our knowledge base doesn't contain specific information on this topic. The following is based on general expertise and best practices."
        
        # Generate final response
        if information_source == "general_knowledge":
            # Different prompt for general knowledge
            augmented_prompt = f"""{source_note}

{question}

I'll provide you with practical, well-researched advice based on industry best practices and expertise:"""
        else:
            augmented_prompt = f"""Use the following context to answer the question comprehensively.
The context has been enriched with AI analysis for better specificity and accuracy.
Include specific examples and actionable guidance.

{source_note}

Context (enriched with AI analysis):
{enriched_context}

Question: {question}"""
        
        answer = self.generate_response(augmented_prompt, system_role=DEVELOPER_MENTOR_ROLE)
        
        return {
            "answer": answer,
            "information_source": information_source,
            "context_analysis": analysis,
            "source_note": source_note,
            "enrichment_applied": ENRICHMENT_ENABLED and analysis.get("is_relevant", True)
        }

    def generate_rag_response(self, question: str, context: str) -> str:
        """
        Legacy method - Generate a response using RAG (Retrieval-Augmented Generation).
        
        Args:
            question: The developer's question
            context: Retrieved context from knowledge base
            
        Returns:
            Generated response with practical guidance
        """
        result = self.generate_rag_response_enhanced(question, context, is_kb_match=True)
        return result["answer"]

    def generate_startup_plan(self, idea_description: str, context: str, is_kb_match: bool = True) -> dict:
        """
        Generate an enhanced startup plan with context enrichment.
        
        Args:
            idea_description: Description of the startup idea
            context: Retrieved context from knowledge base
            is_kb_match: Whether context came from KB
            
        Returns:
            Dictionary with plan and metadata
        """
        # Analyze context relevance
        analysis = self.analyze_context_relevance(idea_description, context)
        
        # Enrich context
        enriched_context = context
        if ENRICHMENT_ENABLED and analysis.get("is_relevant", True):
            enriched_context = self.enrich_context_with_ai_thinking(idea_description, context)
        
        prompt = f"""Based on the startup idea and enriched context below, create a comprehensive startup project guide with:

1. EXECUTIVE SUMMARY (2-3 sentences)
2. MARKET OPPORTUNITY (key market insights from context if available)
3. PRODUCT/SERVICE (core value proposition)
4. GO-TO-MARKET STRATEGY (launch approach)
5. FINANCIAL PROJECTIONS (revenue model, key metrics)
6. TEAM REQUIREMENTS (key roles needed)
7. MILESTONES (6-month roadmap)
8. KEY RISKS & MITIGATION (top 3 risks and solutions)
9. SUCCESS METRICS (how to measure traction)
10. NEXT STEPS (immediate action items)

Enriched Relevant Context:
{enriched_context}

Startup Idea:
{idea_description}"""
        
        plan = self.generate_response(prompt, system_role=STARTUP_EXPERT_ROLE)
        
        source_note = "knowledge_base" if is_kb_match else "general_knowledge"
        
        return {
            "plan": plan,
            "information_source": source_note,
            "context_analysis": analysis
        }

    def generate_strategies(self, topic: str, context: str, is_kb_match: bool = True) -> dict:
        """
        Generate strategic recommendations with AI enrichment.
        
        Args:
            topic: The topic to generate strategies for
            context: Retrieved context from knowledge base
            is_kb_match: Whether context came from KB
            
        Returns:
            Dictionary with strategies and metadata
        """
        # Analyze context relevance
        analysis = self.analyze_context_relevance(topic, context)
        
        # Enrich context
        enriched_context = context
        if ENRICHMENT_ENABLED and analysis.get("is_relevant", True):
            enriched_context = self.enrich_context_with_ai_thinking(topic, context)
        
        prompt = f"""Based on your expertise as a startup advisor, provide specific, actionable strategies for:

Topic: {topic}

Format your response with:
1. STRATEGY 1 (with implementation steps)
2. STRATEGY 2 (with implementation steps)
3. STRATEGY 3 (with implementation steps)
4. STRATEGY 4 (with implementation steps)

Include metrics for success and timeline for each strategy.

Enriched Context from Knowledge Base:
{enriched_context}"""
        
        strategies = self.generate_response(prompt, system_role=STARTUP_EXPERT_ROLE)
        
        source_note = "knowledge_base" if is_kb_match else "general_knowledge"
        
        return {
            "strategies": strategies,
            "information_source": source_note,
            "context_analysis": analysis
        }

    def generate_document(self, document_type: str, topic: str, context: str, is_kb_match: bool = True) -> dict:
        """
        Generate a specific type of startup document with context enrichment.
        
        Args:
            document_type: Type of document (pitch_deck, business_plan, investor_update, etc)
            topic: The topic for the document
            context: Retrieved context from knowledge base
            is_kb_match: Whether context came from KB
            
        Returns:
            Dictionary with document and metadata
        """
        # Analyze context relevance
        analysis = self.analyze_context_relevance(topic, context)
        
        # Enrich context
        enriched_context = context
        if ENRICHMENT_ENABLED and analysis.get("is_relevant", True):
            enriched_context = self.enrich_context_with_ai_thinking(topic, context)
        
        prompts = {
            "pitch_deck": f"""Create a 10-slide pitch deck outline for: {topic}
Include: Problem, Solution, Market Size, Business Model, Traction, Team, Financial Projections, Use of Funds, Competition, Ask.
Enriched Context: {enriched_context}""",
            
            "business_plan": f"""Create a detailed business plan for: {topic}
Include: Executive Summary, Company Description, Market Analysis, Organization Structure, Marketing & Sales, Funding Requirements, Financial Projections.
Enriched Context: {enriched_context}""",
            
            "investor_update": f"""Create a quarterly investor update for: {topic}
Include: Key Metrics, Accomplishments, Challenges, Next Month Plans, Funding Status.
Enriched Context: {enriched_context}""",
            
            "product_roadmap": f"""Create a 12-month product roadmap for: {topic}
Include: Q1, Q2, Q3, Q4 with features, milestones, and launch dates.
Enriched Context: {enriched_context}""",
        }
        
        prompt = prompts.get(document_type, f"Create a document about {topic} using this context: {enriched_context}")
        document = self.generate_response(prompt, system_role=STARTUP_EXPERT_ROLE)
        
        source_note = "knowledge_base" if is_kb_match else "general_knowledge"
        
        return {
            "document": document,
            "information_source": source_note,
            "context_analysis": analysis
        }

    # ==================== STREAMING METHODS ====================
    # These methods stream responses in real-time, enabling live display

    def generate_rag_response_stream(self, question: str, context: str,
                                    relevance_scores: list = None,
                                    is_kb_match: bool = True):
        """
        Generate a streaming RAG response that yields chunks in real-time.
        
        Args:
            question: The user's question
            context: Retrieved context from knowledge base
            relevance_scores: Vector similarity scores (optional)
            is_kb_match: Whether context came from KB (True) or general knowledge (False)
            
        Yields:
            JSON chunks containing:
            - type: 'metadata' (initial) or 'content' (stream chunks)
            - data: metadata dict or content string
        """
        # First, analyze context relevance
        analysis = self.analyze_context_relevance(question, context, relevance_scores)
        
        # Determine information source
        if is_kb_match and analysis.get("is_relevant", True):
            information_source = "knowledge_base"
            source_note = "This response is based on information from our knowledge base."
        elif is_kb_match and not analysis.get("is_relevant", True):
            information_source = "mixed"
            source_note = "The knowledge base had some relevant information, but I've supplemented it with general expertise for completeness."
        else:
            information_source = "general_knowledge"
            source_note = "⚠️ NOTE: Our knowledge base doesn't contain specific information on this topic. The following is based on general expertise and best practices."
        
        # Yield metadata first
        yield json.dumps({
            "type": "metadata",
            "data": {
                "information_source": information_source,
                "source_note": source_note,
                "context_analysis": analysis
            }
        }) + "\n"
        
        # Enrich context if enabled
        enriched_context = context
        if ENRICHMENT_ENABLED and analysis.get("is_relevant", True):
            enriched_context = self.enrich_context_with_ai_thinking(question, context)
        
        # Generate and stream response
        if information_source == "general_knowledge":
            augmented_prompt = f"""{source_note}

{question}

I'll provide you with practical, well-researched advice based on industry best practices and expertise:"""
        else:
            augmented_prompt = f"""Use the following context to answer the question comprehensively.
The context has been enriched with AI analysis for better specificity and accuracy.
Include specific examples and actionable guidance.

{source_note}

Context (enriched with AI analysis):
{enriched_context}

Question: {question}"""
        
        # Stream the response
        for chunk in self.generate_response_stream(augmented_prompt, system_role=DEVELOPER_MENTOR_ROLE):
            yield json.dumps({
                "type": "content",
                "data": chunk
            }) + "\n"
        
        # Yield completion marker
        yield json.dumps({
            "type": "done",
            "data": None
        }) + "\n"

    def generate_startup_plan_stream(self, idea_description: str, context: str, is_kb_match: bool = True):
        """
        Stream a startup plan generation in real-time.
        
        Yields:
            JSON chunks with metadata and content streams
        """
        # Analyze context
        analysis = self.analyze_context_relevance(idea_description, context)
        
        information_source = "knowledge_base" if is_kb_match else "general_knowledge"
        
        # Yield metadata
        yield json.dumps({
            "type": "metadata",
            "data": {
                "information_source": information_source,
                "context_analysis": analysis
            }
        }) + "\n"
        
        # Enrich context
        enriched_context = context
        if ENRICHMENT_ENABLED and analysis.get("is_relevant", True):
            enriched_context = self.enrich_context_with_ai_thinking(idea_description, context)
        
        prompt = f"""Based on the startup idea and enriched context below, create a comprehensive startup project guide with:

1. EXECUTIVE SUMMARY (2-3 sentences)
2. MARKET OPPORTUNITY (key market insights from context if available)
3. PRODUCT/SERVICE (core value proposition)
4. GO-TO-MARKET STRATEGY (launch approach)
5. FINANCIAL PROJECTIONS (revenue model, key metrics)
6. TEAM REQUIREMENTS (key roles needed)
7. MILESTONES (6-month roadmap)
8. KEY RISKS & MITIGATION (top 3 risks and solutions)
9. SUCCESS METRICS (how to measure traction)
10. NEXT STEPS (immediate action items)

Enriched Relevant Context:
{enriched_context}

Startup Idea:
{idea_description}"""
        
        # Stream response
        for chunk in self.generate_response_stream(prompt, system_role=STARTUP_EXPERT_ROLE):
            yield json.dumps({
                "type": "content",
                "data": chunk
            }) + "\n"
        
        yield json.dumps({
            "type": "done",
            "data": None
        }) + "\n"

    def generate_strategies_stream(self, topic: str, context: str, is_kb_match: bool = True):
        """
        Stream strategic recommendations in real-time.
        
        Yields:
            JSON chunks with metadata and content streams
        """
        # Analyze context
        analysis = self.analyze_context_relevance(topic, context)
        
        information_source = "knowledge_base" if is_kb_match else "general_knowledge"
        
        # Yield metadata
        yield json.dumps({
            "type": "metadata",
            "data": {
                "information_source": information_source,
                "context_analysis": analysis
            }
        }) + "\n"
        
        # Enrich context
        enriched_context = context
        if ENRICHMENT_ENABLED and analysis.get("is_relevant", True):
            enriched_context = self.enrich_context_with_ai_thinking(topic, context)
        
        prompt = f"""Based on your expertise as a startup advisor, provide specific, actionable strategies for:

Topic: {topic}

Format your response with:
1. STRATEGY 1 (with implementation steps)
2. STRATEGY 2 (with implementation steps)
3. STRATEGY 3 (with implementation steps)
4. STRATEGY 4 (with implementation steps)

Include metrics for success and timeline for each strategy.

Enriched Context from Knowledge Base:
{enriched_context}"""
        
        # Stream response
        for chunk in self.generate_response_stream(prompt, system_role=STARTUP_EXPERT_ROLE):
            yield json.dumps({
                "type": "content",
                "data": chunk
            }) + "\n"
        
        yield json.dumps({
            "type": "done",
            "data": None
        }) + "\n"

    def generate_document_stream(self, document_type: str, topic: str, context: str, is_kb_match: bool = True):
        """
        Stream document generation in real-time.
        
        Yields:
            JSON chunks with metadata and content streams
        """
        # Analyze context
        analysis = self.analyze_context_relevance(topic, context)
        
        information_source = "knowledge_base" if is_kb_match else "general_knowledge"
        
        # Yield metadata
        yield json.dumps({
            "type": "metadata",
            "data": {
                "information_source": information_source,
                "context_analysis": analysis
            }
        }) + "\n"
        
        # Enrich context
        enriched_context = context
        if ENRICHMENT_ENABLED and analysis.get("is_relevant", True):
            enriched_context = self.enrich_context_with_ai_thinking(topic, context)
        
        prompts = {
            "pitch_deck": f"""Create a 10-slide pitch deck outline for: {topic}
Include: Problem, Solution, Market Size, Business Model, Traction, Team, Financial Projections, Use of Funds, Competition, Ask.
Enriched Context: {enriched_context}""",
            
            "business_plan": f"""Create a detailed business plan for: {topic}
Include: Executive Summary, Company Description, Market Analysis, Organization Structure, Marketing & Sales, Funding Requirements, Financial Projections.
Enriched Context: {enriched_context}""",
            
            "investor_update": f"""Create a quarterly investor update for: {topic}
Include: Key Metrics, Accomplishments, Challenges, Next Month Plans, Funding Status.
Enriched Context: {enriched_context}""",
            
            "product_roadmap": f"""Create a 12-month product roadmap for: {topic}
Include: Q1, Q2, Q3, Q4 with features, milestones, and launch dates.
Enriched Context: {enriched_context}""",
        }
        
        prompt = prompts.get(document_type, f"Create a document about {topic} using this context: {enriched_context}")
        
        # Stream response
        for chunk in self.generate_response_stream(prompt, system_role=STARTUP_EXPERT_ROLE):
            yield json.dumps({
                "type": "content",
                "data": chunk
            }) + "\n"
        
        yield json.dumps({
            "type": "done",
            "data": None
        }) + "\n"
