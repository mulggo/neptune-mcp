"""
QueryExecutionAgent v3 - 올바른 Multi-Agent 아키텍처
순수하게 실행만 담당, 폴백 쿼리는 다른 에이전트가 생성
"""
import json
import asyncio
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, Optional
from datetime import datetime

class ErrorType(Enum):
    """에러 분류"""
    SYNTAX_ERROR = "syntax_error"
    SCHEMA_ERROR = "schema_error" 
    CONNECTION_ERROR = "connection_error"
    EMPTY_RESULT = "empty_result"
    UNKNOWN_ERROR = "unknown_error"

class ActionType(Enum):
    """실행 가능한 액션 타입"""
    EXECUTE_QUERY = "execute_query"
    ROUTE_TO_SCHEMA_AGENT = "route_to_schema_agent"
    ROUTE_TO_QUERY_AGENT = "route_to_query_agent"
    GENERATE_RESPONSE = "generate_response"

@dataclass
class ReActStep:
    """ReAct 단계 정보"""
    step_number: int
    thought: str
    action: ActionType
    action_input: Dict[str, Any]
    observation: str
    success: bool

class QueryExecutionAgentV3:
    """순수 실행 담당 에이전트 - Multi-Agent 아키텍처 준수"""
    
    def __init__(self, mcp_manager, bedrock_client, orchestrator=None):
        self.mcp_manager = mcp_manager
        self.bedrock = bedrock_client
        self.orchestrator = orchestrator
        
        # ReAct 상태
        self.steps: list[ReActStep] = []
        self.max_iterations = 3
        self.current_iteration = 0
        
        # 컨텍스트
        self.original_question = ""
        self.current_query = ""
    
    async def process(self, context: Dict) -> Dict:
        """메인 처리 함수 - ReAct 루프 실행"""
        
        # 초기화
        self.original_question = context.get('question', '')
        self.current_query = context.get('query', '')
        self.steps = []
        self.current_iteration = 0
        
        print(f"\n🤖 QueryExecutionAgent V3 시작")
        print(f"   질문: {self.original_question}")
        print(f"   쿼리: {self.current_query}")
        
        # ReAct 루프
        while self.current_iteration < self.max_iterations:
            step_result = await self._execute_react_step()
            
            # 성공 시 종료
            if step_result.get('success'):
                return await self._handle_success(step_result)
            
            # 라우팅 필요 시 종료
            if step_result.get('route_to_agent'):
                return step_result
            
            self.current_iteration += 1
        
        # 최대 반복 도달
        return {
            'success': False,
            'error': 'Max iterations reached',
            'steps_taken': len(self.steps),
            'final_response': '죄송합니다. 여러 시도 후에도 결과를 찾을 수 없습니다.'
        }
    
    async def _execute_react_step(self) -> Dict:
        """단일 ReAct 단계 실행"""
        
        # THINK: 현재 상황 분석 및 계획
        thought = await self._think()
        
        # ACT: 액션 결정 및 실행
        action, action_input = await self._decide_action()
        action_result = await self._act(action, action_input)
        
        # OBSERVE: 결과 관찰 및 다음 단계 결정
        observation, success = await self._observe(action_result)
        
        # 단계 기록
        step = ReActStep(
            step_number=self.current_iteration + 1,
            thought=thought,
            action=action,
            action_input=action_input,
            observation=observation,
            success=success
        )
        self.steps.append(step)
        
        print(f"\n   단계 {step.step_number}:")
        print(f"   💭 생각: {thought}")
        print(f"   🎯 액션: {action.value}")
        print(f"   👁️ 관찰: {observation}")
        
        return action_result
    
    async def _think(self) -> str:
        """현재 상황 분석 및 계획 수립"""
        
        if self.current_iteration == 0:
            return f"원본 쿼리를 실행하여 결과를 확인하겠습니다."
        
        last_step = self.steps[-1] if self.steps else None
        if last_step and not last_step.success:
            if self.current_iteration == 1:
                return "원본 쿼리가 실패했습니다. 스키마 에이전트에게 폴백 전략을 요청하겠습니다."
            elif self.current_iteration == 2:
                return "스키마 기반 접근도 실패했습니다. 쿼리 에이전트에게 텍스트 검색 쿼리를 요청하겠습니다."
        
        return "이전 시도들을 분석하여 최적의 전략을 결정하겠습니다."
    
    async def _decide_action(self) -> tuple[ActionType, Dict]:
        """다음 액션 결정"""
        
        # 첫 번째 시도: 원본 쿼리 실행
        if self.current_iteration == 0:
            return ActionType.EXECUTE_QUERY, {"query": self.current_query}
        
        # 두 번째 시도: 스키마 에이전트에게 폴백 전략 요청
        elif self.current_iteration == 1:
            return ActionType.ROUTE_TO_SCHEMA_AGENT, {
                "question": self.original_question,
                "reason": "Original query failed - need fallback strategy"
            }
        
        # 세 번째 시도: 쿼리 에이전트에게 텍스트 검색 쿼리 요청
        elif self.current_iteration == 2:
            return ActionType.ROUTE_TO_QUERY_AGENT, {
                "question": self.original_question,
                "strategy": "text_search",
                "reason": "Need text-based search query"
            }
        
        # 기본값
        return ActionType.EXECUTE_QUERY, {"query": self.current_query}
    
    async def _act(self, action: ActionType, action_input: Dict) -> Dict:
        """액션 실행"""
        
        try:
            if action == ActionType.EXECUTE_QUERY:
                return await self._execute_query(action_input["query"])
            
            elif action == ActionType.ROUTE_TO_SCHEMA_AGENT:
                return await self._route_to_schema_agent(action_input)
            
            elif action == ActionType.ROUTE_TO_QUERY_AGENT:
                return await self._route_to_query_agent(action_input)
            
            else:
                return {
                    'success': False,
                    'error': f'Unknown action: {action}',
                    'result': None
                }
                
        except Exception as e:
            return await self._handle_execution_error(e, action_input.get("query", ""))
    
    async def _observe(self, action_result: Dict) -> tuple[str, bool]:
        """결과 관찰 및 성공/실패 판단"""
        
        if action_result.get('success'):
            result = action_result.get('result')
            if result and self._is_meaningful_result(result):
                return f"성공: 의미있는 결과를 찾았습니다.", True
            else:
                return "결과가 비어있거나 의미가 없습니다. 다른 전략을 시도해야 합니다.", False
        
        elif action_result.get('route_to_agent'):
            return f"에러 분석 완료. {action_result['route_to_agent']} 에이전트로 라우팅합니다.", False
        
        else:
            error = action_result.get('error', 'Unknown error')
            return f"실행 실패: {error}. 다른 접근 방법을 시도해야 합니다.", False
    
    def _is_meaningful_result(self, result: Any) -> bool:
        """결과가 의미있는지 판단"""
        if result is None:
            return False
        
        if isinstance(result, str):
            return len(result.strip()) > 0 and result.strip() != "{}"
        
        if isinstance(result, (dict, list)):
            return len(result) > 0
        
        return True
    
    async def _execute_query(self, query: str) -> Dict:
        """순수 쿼리 실행 - 폴백 쿼리 생성 없음"""
        try:
            result = await self.mcp_manager.client.run_opencypher_query(query)
            
            return {
                'success': True,
                'result': result,
                'query': query,
                'strategy': 'execution_only'
            }
            
        except Exception as e:
            return await self._handle_execution_error(e, query)
    
    async def _route_to_schema_agent(self, action_input: Dict) -> Dict:
        """스키마 에이전트로 라우팅 - 폴백 전략 요청"""
        if not self.orchestrator:
            return {
                'success': False,
                'error': 'No orchestrator available for routing'
            }
        
        try:
            # 스키마 에이전트에게 폴백 전략 요청
            schema_result = await self.orchestrator.schema_agent.process({
                "question": action_input["question"],
                "fallback_mode": True,
                "reason": action_input.get("reason", "")
            })
            
            if schema_result.get("success"):
                # 스키마 결과를 쿼리 에이전트에게 전달
                query_result = await self.orchestrator.query_agent.process({
                    "question": action_input["question"],
                    "schema_matches": schema_result,
                    "strategy": "unlabeled_search"
                })
                
                if query_result.get("success"):
                    # 생성된 쿼리 실행
                    return await self._execute_query(query_result["query"])
            
            return {
                'success': False,
                'error': 'Schema agent routing failed'
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Schema routing error: {str(e)}'
            }
    
    async def _route_to_query_agent(self, action_input: Dict) -> Dict:
        """쿼리 에이전트로 라우팅 - 텍스트 검색 쿼리 요청"""
        if not self.orchestrator:
            return {
                'success': False,
                'error': 'No orchestrator available for routing'
            }
        
        try:
            # 쿼리 에이전트에게 텍스트 검색 쿼리 요청
            query_result = await self.orchestrator.query_agent.process({
                "question": action_input["question"],
                "strategy": action_input.get("strategy", "text_search"),
                "reason": action_input.get("reason", "")
            })
            
            if query_result.get("success"):
                # 생성된 쿼리 실행
                return await self._execute_query(query_result["query"])
            
            return {
                'success': False,
                'error': 'Query agent routing failed'
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Query routing error: {str(e)}'
            }
    
    async def _handle_execution_error(self, exception: Exception, query: str) -> Dict:
        """실행 에러 처리"""
        
        error_str = str(exception).lower()
        
        # 구문 오류 → QueryGenerationAgent
        if any(keyword in error_str for keyword in ["syntax", "invalid", "parse"]):
            return {
                'success': False,
                'route_to_agent': 'QueryGenerationAgent',
                'error': str(exception),
                'query': query,
                'reason': 'Syntax error detected'
            }
        
        # 스키마 오류 → SchemaAnalysisAgent  
        elif any(keyword in error_str for keyword in ["column", "field", "schema", "label"]):
            return {
                'success': False,
                'route_to_agent': 'SchemaAnalysisAgent',
                'error': str(exception),
                'query': query,
                'reason': 'Schema error detected'
            }
        
        # 일반 에러
        else:
            return {
                'success': False,
                'error': str(exception),
                'query': query
            }
    
    async def _handle_success(self, result: Dict) -> Dict:
        """성공 시 자연어 응답 생성"""
        
        natural_response = await self._generate_natural_response(
            self.original_question,
            result.get('query', ''),
            result.get('result')
        )
        
        return {
            'success': True,
            'final_response': natural_response,
            'raw_result': result.get('result'),
            'query_executed': result.get('query'),
            'strategy_used': result.get('strategy', 'unknown'),
            'steps_taken': len(self.steps)
        }
    
    async def _generate_natural_response(self, question: str, query: str, result: Any) -> str:
        """쿼리 결과를 자연어로 변환"""
        try:
            result_summary = self._summarize_result(result)
            
            response = self.bedrock.invoke_model(
                modelId="anthropic.claude-3-5-sonnet-20240620-v1:0",
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 300,
                    "messages": [{
                        "role": "user",
                        "content": f"""사용자 질문에 대한 쿼리 결과를 자연스러운 한국어로 답변해주세요.

**사용자 질문**: {question}
**실행된 쿼리**: {query}
**결과**: {result_summary}

간결하고 이해하기 쉬운 한국어로 답변해주세요."""
                    }]
                })
            )
            
            result_json = json.loads(response['body'].read())
            return result_json['content'][0]['text'].strip()
            
        except Exception as e:
            return f"쿼리 실행 결과: {self._summarize_result(result)}"
    
    def _summarize_result(self, result: Any) -> str:
        """결과 요약"""
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except:
                return str(result)[:200]
        
        if isinstance(result, dict):
            if 'count(n)' in result:
                return f"{result['count(n)']}개 항목"
            elif 'n' in result:
                return "데이터 항목들"
            else:
                return f"{len(result)}개 필드"
        
        if isinstance(result, list):
            return f"{len(result)}개 항목"
        
        return str(result)[:200]

    @property
    def memory(self) -> list[str]:
        """BaseReActAgent 호환성을 위한 memory 속성"""
        memory = []
        for step in self.steps:
            memory.append(f"Think {step.step_number}: {step.thought}")
            memory.append(f"Act {step.step_number}: {step.action.value}")
            memory.append(f"Observe {step.step_number}: {step.observation}")
        return memory
