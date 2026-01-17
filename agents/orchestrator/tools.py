"""Tool functions for the orchestrator agent."""

import logging
from typing import Any, Dict, List, Optional

from anthropic import Anthropic

from shared.models import (
    AgentType,
    ConversationContext,
    QueryAnalysis,
    QueryIntent,
)

logger = logging.getLogger(__name__)


async def analyze_query_intent(
    query: str,
    context: Optional[ConversationContext],
    anthropic_client: Anthropic,
) -> QueryAnalysis:
    """Analyze query using Claude to determine intent and complexity.
    
    Args:
        query: User query to analyze
        context: Optional conversation context
        anthropic_client: Anthropic API client
        
    Returns:
        QueryAnalysis with intent, entities, and routing suggestions
    """
    # Build context for Claude
    conversation_history = ""
    if context and context.messages:
        recent_messages = context.messages[-3:]  # Last 3 messages
        conversation_history = "\n".join(
            f"{msg.role.value if hasattr(msg.role, 'value') else str(msg.role)}: {msg.content}" 
            for msg in recent_messages
        )
    
    conversation_context = f"Recent conversation:\n{conversation_history}\n" if conversation_history else ""
    
    prompt = f"""Analyze this query about a FastAPI codebase and provide structured information.

Query: {query}

{conversation_context}

Determine:
1. Query intent (one of: simple_lookup, relationship_query, code_analysis, pattern_detection, complex_synthesis, indexing)
2. Entities mentioned (class names, function names, module names, etc.)
3. Complexity score (0.0 to 1.0, where 1.0 is most complex)
4. Whether synthesis of multiple sources is needed

Respond in this exact JSON format:
{{
    "intent": "intent_name",
    "entities": ["entity1", "entity2"],
    "complexity_score": 0.5,
    "needs_synthesis": false,
    "reasoning": "Brief explanation of classification"
}}"""

    try:
        message = anthropic_client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}],
        )
        
        response_text = message.content[0].text
        
        # Parse JSON response
        import json
        response_text = response_text.strip()
        if response_text.startswith("```json"):
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif response_text.startswith("```"):
            response_text = response_text.split("```")[1].split("```")[0].strip()
        
        analysis_data = json.loads(response_text)
        
        # Determine required agents based on intent and complexity
        intent = QueryIntent(analysis_data["intent"])
        complexity = analysis_data["complexity_score"]
        needs_synthesis = analysis_data["needs_synthesis"]
        
        required_agents = _determine_required_agents(intent, complexity, needs_synthesis)
        suggested_tools = _suggest_tools_for_agents(intent, analysis_data["entities"])
        
        return QueryAnalysis(
            intent=intent,
            entities=analysis_data["entities"],
            required_agents=required_agents,
            complexity_score=complexity,
            needs_synthesis=needs_synthesis,
            suggested_tools=suggested_tools,
            reasoning=analysis_data.get("reasoning"),
        )
    
    except Exception as e:
        logger.error("Query analysis failed: %s", e, exc_info=True)
        # Fallback to simple classification
        return _fallback_analysis(query)


def _determine_required_agents(
    intent: QueryIntent,
    complexity: float,
    needs_synthesis: bool,
) -> List[AgentType]:
    """Determine which agents are needed based on query characteristics.
    
    Args:
        intent: Classified query intent
        complexity: Complexity score
        needs_synthesis: Whether synthesis is needed
        
    Returns:
        List of required agent types
    """
    agents = [AgentType.ORCHESTRATOR]  # Always include orchestrator
    
    if intent == QueryIntent.SIMPLE_LOOKUP:
        agents.extend([AgentType.GRAPH_QUERY])
    
    elif intent == QueryIntent.RELATIONSHIP_QUERY:
        agents.extend([AgentType.GRAPH_QUERY])
        if complexity > 0.5:
            agents.append(AgentType.CODE_ANALYST)
    
    elif intent == QueryIntent.CODE_ANALYSIS:
        agents.extend([AgentType.CODE_ANALYST, AgentType.GRAPH_QUERY])
    
    elif intent == QueryIntent.PATTERN_DETECTION:
        agents.extend([AgentType.CODE_ANALYST, AgentType.GRAPH_QUERY])
    
    elif intent == QueryIntent.COMPLEX_SYNTHESIS:
        agents.extend([
            AgentType.GRAPH_QUERY,
            AgentType.CODE_ANALYST,
        ])
    
    elif intent == QueryIntent.INDEXING:
        agents.append(AgentType.INDEXER)
    
    return list(set(agents))  # Remove duplicates


def _suggest_tools_for_agents(
    intent: QueryIntent,
    entities: List[str],
) -> Dict[AgentType, List[str]]:
    """Suggest specific tools for each agent based on intent.
    
    Args:
        intent: Query intent
        entities: Extracted entities
        
    Returns:
        Dictionary mapping agent types to suggested tools
    """
    suggestions: Dict[AgentType, List[str]] = {}
    
    if intent == QueryIntent.SIMPLE_LOOKUP:
        suggestions[AgentType.GRAPH_QUERY] = ["find_entity"]
    
    elif intent == QueryIntent.RELATIONSHIP_QUERY:
        suggestions[AgentType.GRAPH_QUERY] = [
            "get_dependencies",
            "get_dependents",
            "find_related",
        ]
    
    elif intent == QueryIntent.CODE_ANALYSIS:
        if any("class" in e.lower() for e in entities):
            suggestions[AgentType.CODE_ANALYST] = ["analyze_class"]
        else:
            suggestions[AgentType.CODE_ANALYST] = ["analyze_function"]
        suggestions[AgentType.GRAPH_QUERY] = ["find_entity"]
    
    elif intent == QueryIntent.PATTERN_DETECTION:
        suggestions[AgentType.CODE_ANALYST] = ["find_patterns"]
        suggestions[AgentType.GRAPH_QUERY] = ["execute_query"]
    
    elif intent == QueryIntent.COMPLEX_SYNTHESIS:
        suggestions[AgentType.GRAPH_QUERY] = ["find_entity", "trace_imports"]
        suggestions[AgentType.CODE_ANALYST] = ["analyze_function", "explain_implementation"]
    
    return suggestions


def _fallback_analysis(query: str) -> QueryAnalysis:
    """Provide fallback analysis when Claude analysis fails.
    
    Args:
        query: User query
        
    Returns:
        Basic QueryAnalysis
    """
    query_lower = query.lower()
    
    # Simple keyword-based classification
    if any(word in query_lower for word in ["what is", "show", "get", "find"]):
        intent = QueryIntent.SIMPLE_LOOKUP
        complexity = 0.3
    elif any(word in query_lower for word in ["how does", "explain", "why"]):
        intent = QueryIntent.CODE_ANALYSIS
        complexity = 0.6
    elif any(word in query_lower for word in ["pattern", "design", "architecture"]):
        intent = QueryIntent.PATTERN_DETECTION
        complexity = 0.8
    elif any(word in query_lower for word in ["compare", "difference", "versus"]):
        intent = QueryIntent.COMPLEX_SYNTHESIS
        complexity = 0.7
    else:
        intent = QueryIntent.SIMPLE_LOOKUP
        complexity = 0.4
    
    # Extract potential entities (capitalized words)
    words = query.split()
    entities = [w.strip(".,?!") for w in words if w[0].isupper() and len(w) > 2]
    
    required_agents = _determine_required_agents(intent, complexity, complexity > 0.6)
    suggested_tools = _suggest_tools_for_agents(intent, entities)
    
    return QueryAnalysis(
        intent=intent,
        entities=entities,
        required_agents=required_agents,
        complexity_score=complexity,
        needs_synthesis=complexity > 0.6,
        suggested_tools=suggested_tools,
    )


def determine_agent_routing(analysis: QueryAnalysis) -> Dict[str, List[str]]:
    """Determine routing plan for agents.
    
    Args:
        analysis: Query analysis result
        
    Returns:
        Dictionary mapping agent names to lists of tools to invoke
    """
    routing: Dict[str, List[str]] = {}
    
    for agent_type in analysis.required_agents:
        # Handle both enum and string values
        if isinstance(agent_type, str):
            agent_type_enum = AgentType(agent_type)
            agent_name = agent_type
        else:
            agent_type_enum = agent_type
            agent_name = agent_type.value if hasattr(agent_type, 'value') else str(agent_type)
        
        # Skip orchestrator
        if agent_type_enum == AgentType.ORCHESTRATOR or agent_name == "orchestrator":
            continue
        
        # Get tools from suggested_tools (need to check with enum key)
        tools = analysis.suggested_tools.get(agent_type_enum, [])
        
        if tools:
            routing[agent_name] = tools
        else:
            # Default tool based on agent type
            default_tools = {
                AgentType.INDEXER: ["get_index_status"],
                AgentType.GRAPH_QUERY: ["find_entity"],
                AgentType.CODE_ANALYST: ["analyze_function"],
            }
            routing[agent_name] = default_tools.get(agent_type_enum, [])
    
    return routing


async def synthesize_agent_responses(
    query: str,
    responses: List[Dict[str, Any]],
    anthropic_client: Anthropic,
) -> str:
    """Synthesize multiple agent responses into coherent answer.
    
    Args:
        query: Original user query
        responses: List of agent responses
        anthropic_client: Anthropic API client
        
    Returns:
        Synthesized response text
    """
    if not responses:
        return "I couldn't find any information to answer your query."
    
    # Format agent responses for Claude
    responses_text = "\n\n".join(
        f"Agent: {resp.get('agent', 'unknown')}\n"
        f"Tool: {resp.get('tool', 'unknown')}\n"
        f"Result: {resp.get('result', 'N/A')}"
        for resp in responses
    )
    
    prompt = f"""You are synthesizing information from multiple specialized agents analyzing a FastAPI codebase.

User Query: {query}

Agent Responses:
{responses_text}

Provide a clear, comprehensive answer that:
1. Directly answers the user's question
2. Integrates information from all relevant agents
3. Uses specific examples from the codebase
4. Is well-structured and easy to understand
5. Cites which agents provided which information when relevant

Keep the response concise but informative."""

    try:
        message = anthropic_client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2000,
            messages=[{"role": "user", "content": prompt}],
        )
        
        return message.content[0].text
    
    except Exception as e:
        logger.error("Response synthesis failed: %s", e, exc_info=True)
        # Fallback: concatenate responses
        return _fallback_synthesis(query, responses)


def _fallback_synthesis(query: str, responses: List[Dict[str, Any]]) -> str:
    """Fallback synthesis when Claude synthesis fails.
    
    Args:
        query: Original query
        responses: Agent responses
        
    Returns:
        Basic synthesized response
    """
    parts = [f"Based on analysis of the FastAPI codebase:\n"]
    
    for resp in responses:
        agent = resp.get("agent", "unknown")
        result = resp.get("result", "N/A")
        parts.append(f"\n{agent.title()} Agent: {result}")
    
    return "\n".join(parts)
