"""
QueryValidationAgent - 쿼리 오류 분석 및 복구 에이전트
"""
import json
from typing import Dict
from .base_react_agent import BaseReActAgent

class QueryValidationAgent(BaseReActAgent):
    """쿼리 실행 실패 시 오류 분석 및 복구 전략 결정 에이전트"""
    
    def __init__(self, schema_parser, bedrock_client):
        super().__init__("QueryValidationAgent")
        self.schema_parser = schema_parser
        self.bedrock = bedrock_client
    
    async def think(self, context: Dict) -> str:
        error = context.get('error', '')
        query = context.get('query', '')
        
        # 오류 유형 분석
        if 'ValidationException' in error or 'Invalid input' in error:
            return "ACTION: 1 - 문법 오류, 쿼리 재생성 필요"
        elif 'labels' in error or 'property' in error:
            return "ACTION: 2 - 스키마 오류, 스키마 재분석 필요"
        elif 'timeout' in error or 'connection' in error:
            return "ACTION: 3 - 연결 오류, 쿼리 단순화 필요"
        else:
            return "ACTION: 4 - 알 수 없는 오류, 전체 재시도"
    
    async def act(self, thought: str, context: Dict) -> Dict:
        error = context.get('error', '')
        query = context.get('query', '')
        
        if "ACTION: 1" in thought:
            return {
                "retry_agent": "QueryGenerationAgent",
                "reason": "문법 오류 발견",
                "suggestion": "더 간단한 쿼리 구조로 재생성",
                "error_type": "syntax"
            }
        elif "ACTION: 2" in thought:
            return {
                "retry_agent": "SchemaAnalysisAgent", 
                "reason": "스키마 매칭 오류",
                "suggestion": "다른 라벨로 재매칭 시도",
                "error_type": "schema"
            }
        elif "ACTION: 3" in thought:
            return {
                "retry_agent": "QueryGenerationAgent",
                "reason": "쿼리 복잡도 문제",
                "suggestion": "LIMIT 줄이고 단순화",
                "error_type": "performance"
            }
        else:
            return {
                "retry_agent": "SchemaAnalysisAgent",
                "reason": "전체 프로세스 재시작",
                "suggestion": "처음부터 다시 분석",
                "error_type": "unknown"
            }
    
    async def observe(self, action_result: Dict) -> Dict:
        return {"decision": "complete", "continue": False}
    
    async def analyze_error(self, error: str, query: str, question: str) -> Dict:
        """오류 분석 및 복구 전략 결정"""
        context = {
            "error": error,
            "query": query, 
            "question": question
        }
        
        return await self.process(context)
