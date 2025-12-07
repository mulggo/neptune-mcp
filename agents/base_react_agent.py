"""
BaseReActAgent - ReAct 패턴 기반 베이스 에이전트
"""
import asyncio
from typing import Dict, Any
from dataclasses import dataclass
from enum import Enum

class AgentState(Enum):
    THINKING = "thinking"
    ACTING = "acting"
    OBSERVING = "observing"
    COMPLETED = "completed"
    FAILED = "failed"

@dataclass
class AgentMessage:
    timestamp: str
    sender: str
    receiver: str
    content: Dict[str, Any]
    message_type: str

class BaseReActAgent:
    """ReAct 패턴 기반 베이스 에이전트"""
    
    def __init__(self, name: str):
        self.name = name
        self.state = AgentState.THINKING
        self.messages = []  # 메시지 히스토리만 유지
        self.max_iterations = 3
    
    async def think(self, context: Dict) -> str:
        """추론 단계"""
        raise NotImplementedError
    
    async def act(self, thought: str, context: Dict) -> Dict:
        """행동 단계"""
        raise NotImplementedError
    
    async def observe(self, action_result: Dict) -> Dict:
        """관찰 단계 - 구조화된 결과 반환"""
        raise NotImplementedError
    
    async def process(self, input_data: Dict) -> Dict:
        """ReAct 루프 실행 - 메시지 히스토리 누적"""
        context = input_data.copy()
        
        for iteration in range(self.max_iterations):
            # Think
            self.state = AgentState.THINKING
            thought = await self.think(context)
            self.messages.append(f"Thought: {thought}")
            
            # Act
            self.state = AgentState.ACTING
            action_result = await self.act(thought, context)
            self.messages.append(f"Action: {action_result}")
            
            # Observe
            self.state = AgentState.OBSERVING
            observation = await self.observe(action_result)
            self.messages.append(f"Observation: {observation['decision']}")
            
            if not observation["continue"]:
                self.state = AgentState.COMPLETED
                return action_result
            
            # 실패 시 컨텍스트 업데이트
            context['previous_attempts'] = self.messages
            context['last_result'] = action_result
        
        self.state = AgentState.FAILED
        return {
            "success": False,
            "reason": "max_iterations_reached",
            "matches": [],
            "attempts": len(self.messages)
        }
