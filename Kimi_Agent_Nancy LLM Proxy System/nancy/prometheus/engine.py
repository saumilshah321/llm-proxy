"""
Nancy PROMETHEUS - Main Orchestrator
Coordinates decomposer -> agents -> aggregator -> output
"""

import logging
from typing import Dict, Any, Optional, Callable
from dataclasses import asdict

from config import PrometheusConfig
from prometheus.decomposer import TaskDecomposer
from prometheus.agents import Agent
from prometheus.aggregator import GraphAggregator, ConvergedSolution

logger = logging.getLogger("nancy.prometheus")

class PrometheusEngine:
    """
    PROMETHEUS Intelligence Ceiling Breaker.
    Decompose -> Parallel Council -> Debate -> Converge -> Verify
    """
    
    def __init__(self, config: Optional[PrometheusConfig] = None):
        self.config = config or PrometheusConfig()
        self.decomposer = TaskDecomposer()
        self.aggregator = None  # Created per-run
    
    async def solve(self, task: str, llm_call: Callable) -> Dict[str, Any]:
        """
        Main entry: solve a complex task using multi-agent debate.
        
        Args:
            task: The task description
            llm_call: Async callable(prompt) -> response_string
            
        Returns:
            Converged solution package with reasoning graph
        """
        if not self.config.enabled:
            # Direct pass-through
            response = await llm_call(task)
            return {
                "final_answer": response,
                "reasoning_graph": {"direct": True},
                "alien_hypotheses": [],
                "confidence": 1.0,
                "rounds_conducted": 0,
                "prometheus_enabled": False,
            }
        
        logger.info(f"PROMETHEUS solving: {task[:100]}...")
        
        # Step 1: Decompose task into subtask graph
        task_graph = await self.decomposer.decompose(task, llm_call)
        logger.info(f"Decomposed into {len(task_graph.subtasks)} subtasks")
        
        # Step 2: Create agents
        agents = {
            "builder": Agent("builder", llm_call),
            "saboteur": Agent("saboteur", llm_call),
            "alien": Agent("alien", llm_call),
            "sentinel": Agent("sentinel", llm_call),
        }
        
        # Step 3: Run debate rounds
        self.aggregator = GraphAggregator(self.config)
        solution = await self.aggregator.run_debate(task, agents, llm_call)
        
        # Step 4: Build response
        result = {
            "final_answer": solution.final_answer,
            "reasoning_graph": solution.reasoning_graph,
            "alien_hypotheses": solution.alien_hypotheses,
            "confidence": solution.confidence,
            "rounds_conducted": solution.rounds_conducted,
            "prometheus_enabled": True,
            "task_graph": task_graph.to_dict(),
        }
        
        logger.info(f"PROMETHEUS complete. Confidence: {solution.confidence:.2f}")
        return result
    
    async def quick_solve(self, task: str, llm_call: Callable) -> str:
        """Quick single-pass solve without full debate."""
        response = await llm_call(task)
        return response
