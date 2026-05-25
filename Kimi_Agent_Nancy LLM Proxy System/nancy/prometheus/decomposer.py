"""
Nancy PROMETHEUS - Task Decomposer
Breaks complex tasks into hypergraph subtasks.
"""

import json
import logging
from typing import List, Dict, Any
from dataclasses import dataclass, field

logger = logging.getLogger("nancy.prometheus.decomposer")

@dataclass
class Subtask:
    id: str
    description: str
    dependencies: List[str] = field(default_factory=list)
    estimated_difficulty: int = 3  # 1-10
    agent_type: str = "builder"    # builder | saboteur | alien

@dataclass
class TaskGraph:
    root_task: str
    subtasks: List[Subtask] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "root": self.root_task,
            "subtasks": [
                {
                    "id": s.id,
                    "description": s.description,
                    "dependencies": s.dependencies,
                    "difficulty": s.estimated_difficulty,
                    "agent": s.agent_type,
                }
                for s in self.subtasks
            ],
            "total_subtasks": len(self.subtasks),
        }

class TaskDecomposer:
    """Decomposes tasks into subtask hypergraphs."""
    
    async def decompose(self, task: str, llm_call) -> TaskGraph:
        """
        Decompose a task into subtasks using LLM.
        llm_call is a coroutine that takes prompt and returns response.
        """
        prompt = f"""Decompose this task into 3-7 subtasks. Respond ONLY with JSON:
{{
  "subtasks": [
    {{"id": "1", "description": "...", "dependencies": [], "difficulty": 3, "agent": "builder"}}
  ]
}}

Task: {task}
"""
        try:
            response = await llm_call(prompt)
            # Extract JSON from response
            json_match = self._extract_json(response)
            if json_match:
                data = json.loads(json_match)
                subtasks = [Subtask(**s) for s in data.get("subtasks", [])]
            else:
                # Fallback: create simple decomposition
                subtasks = self._fallback_decompose(task)
        except Exception as e:
            logger.error(f"Decomposition failed: {e}")
            subtasks = self._fallback_decompose(task)
        
        return TaskGraph(root_task=task, subtasks=subtasks)
    
    def _extract_json(self, text: str) -> str:
        """Extract JSON from LLM response."""
        # Try to find JSON between braces
        start = text.find('{')
        end = text.rfind('}')
        if start >= 0 and end > start:
            return text[start:end+1]
        return ""
    
    def _fallback_decompose(self, task: str) -> List[Subtask]:
        """Simple fallback decomposition."""
        return [
            Subtask(id="1", description=f"Analyze and understand: {task}", dependencies=[], difficulty=2),
            Subtask(id="2", description="Design solution approach", dependencies=["1"], difficulty=4),
            Subtask(id="3", description="Implement core logic", dependencies=["2"], difficulty=5),
            Subtask(id="4", description="Review and validate", dependencies=["3"], difficulty=3),
        ]
