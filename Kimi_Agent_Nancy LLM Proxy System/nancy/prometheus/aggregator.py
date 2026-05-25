"""
Nancy PROMETHEUS - Graph Aggregator
Aggregates agent responses, manages debate rounds, converges to solution.
FLR22 implementation (context window management)
"""

import json
import logging
from typing import List, Dict, Any
from dataclasses import dataclass, field

from prometheus.agents import Agent, AgentResponse

logger = logging.getLogger("nancy.prometheus.aggregator")

@dataclass
class DebateRound:
    round_num: int
    responses: List[AgentResponse] = field(default_factory=list)
    consensus_score: float = 0.0
    
@dataclass
class ConvergedSolution:
    final_answer: str
    reasoning_graph: Dict[str, Any]
    alien_hypotheses: List[str] = field(default_factory=list)
    confidence: float = 0.0
    rounds_conducted: int = 0

class GraphAggregator:
    """Aggregates multi-agent debate into converged solution."""
    
    def __init__(self, config):
        self.config = config
        self.rounds: List[DebateRound] = []
    
    async def run_debate(self, task: str, agents: Dict[str, Agent], 
                        llm_call) -> ConvergedSolution:
        """
        Run debate rounds until convergence or max rounds.
        FLR22: Chunk graph into windows if >50 nodes.
        """
        context = ""
        max_rounds = self.config.debate_rounds
        
        for round_num in range(1, max_rounds + 1):
            logger.info(f"Debate round {round_num}/{max_rounds}")
            
            # Run all agents in parallel
            responses = []
            
            # Builder first
            builder_resp = await agents["builder"].run(task, context)
            responses.append(builder_resp)
            context = builder_resp.content
            
            # Saboteur attacks
            saboteur_resp = await agents["saboteur"].run(task, context)
            responses.append(saboteur_resp)
            
            # Alien proposes alternative (30% probability)
            import random
            if random.random() < self.config.alien_branch_probability:
                alien_resp = await agents["alien"].run(task, context)
                responses.append(alien_resp)
            
            # Calculate consensus
            consensus = self._calculate_consensus(responses)
            
            debate_round = DebateRound(
                round_num=round_num,
                responses=responses,
                consensus_score=consensus,
            )
            self.rounds.append(debate_round)
            
            # Check convergence
            if consensus >= self.config.convergence_threshold:
                logger.info(f"Converged at round {round_num} with score {consensus:.2f}")
                break
            
            # Update context for next round
            context = self._synthesize_round(debate_round)
        
        # Final sentinel verification
        sentinel_resp = await agents["sentinel"].run(task, context)
        
        return self._build_solution(sentinel_resp)
    
    def _calculate_consensus(self, responses: List[AgentResponse]) -> float:
        """Calculate consensus score from responses."""
        if not responses:
            return 0.0
        
        # Simple heuristic: average confidence
        confidences = [r.confidence for r in responses if r.confidence > 0]
        if not confidences:
            return 0.5
        return sum(confidences) / len(confidences)
    
    def _synthesize_round(self, debate_round: DebateRound) -> str:
        """Synthesize round responses into context for next round."""
        parts = [f"Round {debate_round.round_num} synthesis:"]
        for resp in debate_round.responses:
            parts.append(f"\n[{resp.agent_type.upper()}]:\n{resp.content[:500]}")
        return "\n".join(parts)
    
    def _build_solution(self, sentinel: AgentResponse) -> ConvergedSolution:
        """Build final converged solution package."""
        # Extract alien hypotheses from rounds
        alien_hypotheses = []
        for r in self.rounds:
            for resp in r.responses:
                if resp.agent_type == "alien":
                    alien_hypotheses.append(resp.content[:1000])
        
        # Build reasoning graph
        reasoning_graph = {
            "rounds": [
                {
                    "round": r.round_num,
                    "agents": [
                        {"type": resp.agent_type, "confidence": resp.confidence}
                        for resp in r.responses
                    ],
                    "consensus": r.consensus_score,
                }
                for r in self.rounds
            ],
            "final_verdict": {
                "verdict": sentinel.verdict,
                "confidence": sentinel.confidence,
            },
        }
        
        return ConvergedSolution(
            final_answer=sentinel.content,
            reasoning_graph=reasoning_graph,
            alien_hypotheses=alien_hypotheses,
            confidence=sentinel.confidence,
            rounds_conducted=len(self.rounds),
        )
    
    def chunk_graph(self, graph: Dict, max_nodes: int = 10) -> List[Dict]:
        """FLR22: Chunk large graphs into windows."""
        nodes = graph.get("subtasks", [])
        if len(nodes) <= max_nodes:
            return [graph]
        
        chunks = []
        for i in range(0, len(nodes), max_nodes):
            chunk = dict(graph)
            chunk["subtasks"] = nodes[i:i+max_nodes]
            chunk["chunk_index"] = i // max_nodes
            chunks.append(chunk)
        
        return chunks
