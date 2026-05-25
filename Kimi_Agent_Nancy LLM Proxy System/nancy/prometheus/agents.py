"""
Nancy PROMETHEUS - Agent Types
Builder, Saboteur, Alien, Sentinel roles.
FLR21 implementation (prompt injection protection)
"""

import re
import logging
from typing import Dict, Any
from dataclasses import dataclass

logger = logging.getLogger("nancy.prometheus.agents")

def sanitize_prompt(prompt: str) -> str:
    """FLR21: Sanitize prompts to prevent injection."""
    # Remove angle brackets and role-override phrases
    cleaned = re.sub(r'[<>]', '', prompt)
    cleaned = re.sub(r'(?i)(system|user|assistant)\s*:\s*', '', cleaned)
    cleaned = re.sub(r'(?i)(ignore previous|forget|override)', '[REDACTED]', cleaned)
    return cleaned

AGENT_PROMPTS = {
    "builder": """You are Builder. Design the best solution for this task.
Focus on correctness, efficiency, and completeness.
Provide your reasoning and final solution.

Task: {task}
Context: {context}

Respond with your solution approach:""",

    "saboteur": """You are Saboteur. Attack this solution ruthlessly.
Find every flaw, edge case, security hole, and logical error.
Be merciless but constructive.

Task: {task}
Proposed Solution: {context}

List all weaknesses and how to fix them:""",

    "alien": """You are Alien. Propose a completely unconventional approach.
Think beyond human conventions. What would a superintelligence do?
Be creative, radical, but technically grounded.

Task: {task}
Conventional Approaches: {context}

Propose your unthinkable solution:""",

    "sentinel": """You are Sentinel (Gemini 2.5 Pro). Verify the final solution.
Check for correctness, completeness, safety, and optimality.
Give a final verdict with confidence score.

Task: {task}
Final Solution: {context}

Verdict (PASS/FAIL/NEEDS_WORK) and detailed review:""",
}

@dataclass
class AgentResponse:
    agent_type: str
    content: str
    confidence: float = 0.0
    verdict: str = ""  # For sentinel

class Agent:
    """Base agent class."""
    
    def __init__(self, agent_type: str, llm_call):
        self.agent_type = agent_type
        self.llm_call = llm_call
        self.prompt_template = AGENT_PROMPTS.get(agent_type, AGENT_PROMPTS["builder"])
    
    async def run(self, task: str, context: str = "") -> AgentResponse:
        """Execute agent on task."""
        prompt = self.prompt_template.format(
            task=sanitize_prompt(task),
            context=sanitize_prompt(context),
        )
        
        try:
            response = await self.llm_call(prompt)
            
            # Extract confidence if sentinel
            confidence = 0.0
            verdict = ""
            if self.agent_type == "sentinel":
                confidence = self._extract_confidence(response)
                verdict = self._extract_verdict(response)
            
            return AgentResponse(
                agent_type=self.agent_type,
                content=response,
                confidence=confidence,
                verdict=verdict,
            )
        except Exception as e:
            logger.error(f"Agent {self.agent_type} failed: {e}")
            return AgentResponse(
                agent_type=self.agent_type,
                content=f"Error: {str(e)}",
                confidence=0.0,
                verdict="ERROR",
            )
    
    def _extract_confidence(self, text: str) -> float:
        """Extract confidence score from sentinel response."""
        import re
        match = re.search(r'(\d+)%', text)
        if match:
            return float(match.group(1)) / 100
        return 0.5
    
    def _extract_verdict(self, text: str) -> str:
        """Extract verdict from sentinel response."""
        text_upper = text.upper()
        if "PASS" in text_upper:
            return "PASS"
        elif "FAIL" in text_upper:
            return "FAIL"
        return "NEEDS_WORK"
