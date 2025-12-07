"""
Plan-Execute Agent 모듈
AWS IDP 패턴 기반 단순화된 GraphRAG 에이전트
"""

try:
    from .streaming_agent import StreamingPlanExecuteAgent
    _streaming_available = True
except ImportError:
    _streaming_available = False
    from .agent import PlanExecuteAgent

class Agent:
    """
    AgentManager 호환성을 위한 래퍼 클래스
    기존 에이전트 인터페이스와 동일한 형태로 동작
    """
    
    def __init__(self, config):
        """
        에이전트 초기화
        
        Args:
            config: AgentConfig 객체 (agents.yaml에서 로드됨)
        """
        self.config = config
        if _streaming_available:
            self.agent = StreamingPlanExecuteAgent(config, kb_id=config.knowledge_base_id)
        else:
            from .agent import PlanExecuteAgent
            self.agent = PlanExecuteAgent(config, kb_id=config.knowledge_base_id)
    
    @property
    def kb_id(self):
        return self.agent.kb_id
    
    @kb_id.setter
    def kb_id(self, value):
        self.agent.kb_id = value
    
    def process_message(self, message: str, session_id: str) -> dict:
        """
        메시지 처리 (기존 인터페이스 호환)
        
        Args:
            message: 사용자 메시지
            session_id: 세션 ID
            
        Returns:
            dict: 응답 결과 (success, content, references 포함)
        """
        if hasattr(self.agent, 'process_message'):
            return self.agent.process_message(message, session_id)
        else:
            # 스트리밍 에이전트의 경우 동기 방식으로 폴백
            return {
                "success": True,
                "content": "스트리밍 에이전트가 로드되었습니다. 스트리밍 기능을 사용하세요.",
                "references": []
            }
    
    def process_message_stream(self, message: str, session_id: str):
        """
        스트리밍 메시지 처리
        
        Args:
            message: 사용자 메시지
            session_id: 세션 ID
            
        Returns:
            AsyncGenerator: 스트리밍 응답
        """
        if hasattr(self.agent, 'process_message_stream'):
            return self.agent.process_message_stream(message, session_id)
        else:
            # 폴백: 기존 방식
            async def fallback_stream():
                result = self.process_message(message, session_id)
                yield result.get('content', '스트리밍을 지원하지 않는 에이전트입니다.')
            return fallback_stream()
    
    def get_last_result(self):
        """
        마지막 결과 반환 (스트리밍 에이전트 호환)
        """
        if hasattr(self.agent, 'get_last_result'):
            return self.agent.get_last_result()
        else:
            return {
                "success": True,
                "content": "",
                "references": []
            }

# 모듈 레벨에서 Agent 클래스를 export
__all__ = ['Agent']