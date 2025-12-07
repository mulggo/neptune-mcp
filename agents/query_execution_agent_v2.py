"""
QueryExecutionAgent v2 - ReAct 패턴으로 완전히 재구현
"""
import json
import asyncio
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, Optional, Callable
from datetime import datetime

class ErrorType(Enum):
    """에러 분류"""
    SYNTAX_ERROR = "syntax_error"
    SCHEMA_ERROR = "schema_error" 
    LABEL_ERROR = "label_error"
    CONNECTION_ERROR = "connection_error"
    TIMEOUT_ERROR = "timeout_error"
    EMPTY_RESULT = "empty_result"
    UNKNOWN_ERROR = "unknown_error"

class ActionType(Enum):
    """실행 가능한 액션 타입"""
    EXECUTE_ORIGINAL = "execute_original"
    EXECUTE_UNLABELED = "execute_unlabeled"
    EXECUTE_TEXT_SEARCH = "execute_text_search"
    ROUTE_TO_QUERY_AGENT = "route_to_query_agent"
    ROUTE_TO_SCHEMA_AGENT = "route_to_schema_agent"
    RETRY_EXECUTION = "retry_execution"
    GENERATE_RESPONSE = "generate_response"

@dataclass
class ErrorContext:
    """에러 컨텍스트 정보"""
    error_type: ErrorType
    original_error: str
    query: str
    step_count: int
    message: str
    retryable: bool = False

@dataclass
class ReActStep:
    """ReAct 단계 정보"""
    step_number: int
    thought: str
    action: ActionType
    action_input: Dict[str, Any]
    observation: str
    success: bool

class ErrorClassifier:
    """에러 분류기"""
    
    def classify(self, exception: Exception, message: str = "") -> ErrorType:
        """예외를 에러 타입으로 분류"""
        error_str = str(exception).lower()
        msg_lower = message.lower()
        
        # 구문 오류
        if any(keyword in error_str for keyword in [
            "syntax", "invalid", "parse", "malformed", "unexpected token"
        ]):
            return ErrorType.SYNTAX_ERROR
        
        # 스키마/라벨 오류
        if any(keyword in error_str for keyword in [
            "column", "field", "schema", "attribute", "unknown field", "label"
        ]) or any(keyword in msg_lower for keyword in [
            "schema mismatch", "label not found", "undefined column"
        ]):
            return ErrorType.SCHEMA_ERROR
        
        # 연결 오류
        if any(keyword in error_str for keyword in [
            "connection", "network", "refused", "unreachable", "offline"
        ]):
            return ErrorType.CONNECTION_ERROR
        
        # 타임아웃 오류
        if any(keyword in error_str for keyword in [
            "timeout", "timed out", "deadline"
        ]):
            return ErrorType.TIMEOUT_ERROR
        
        return ErrorType.UNKNOWN_ERROR

class QueryExecutionAgentV2:
    """ReAct 패턴 기반 쿼리 실행 에이전트"""
    
    def __init__(self, mcp_manager, bedrock_client, orchestrator=None):
        self.mcp_manager = mcp_manager
        self.bedrock = bedrock_client
        self.orchestrator = orchestrator
        self.error_classifier = ErrorClassifier()
        
        # ReAct 상태
        self.steps: list[ReActStep] = []
        self.max_iterations = 3
        self.current_iteration = 0
        
        # 컨텍스트
        self.original_question = ""
        self.current_query = ""
        self.fallback_strategies = [
            ActionType.EXECUTE_ORIGINAL,
            ActionType.EXECUTE_UNLABELED, 
            ActionType.EXECUTE_TEXT_SEARCH
        ]
    
    async def process(self, context: Dict) -> Dict:
        """메인 처리 함수 - ReAct 루프 실행"""
        
        # 초기화
        self.original_question = context.get('question', '')
        self.current_query = context.get('query', '')
        self.steps = []
        self.current_iteration = 0
        
        print(f"\n🤖 QueryExecutionAgent 시작")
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
            return f"원본 쿼리 '{self.current_query}'를 실행하여 결과를 확인하겠습니다."
        
        last_step = self.steps[-1] if self.steps else None
        if last_step and not last_step.success:
            if self.current_iteration == 1:
                return "원본 쿼리가 실패했습니다. 레이블 없는 노드 검색을 시도하겠습니다."
            elif self.current_iteration == 2:
                return "레이블 검색도 실패했습니다. 텍스트 기반 전체 검색을 시도하겠습니다."
        
        return "이전 시도들을 분석하여 최적의 전략을 결정하겠습니다."
    
    async def _decide_action(self) -> tuple[ActionType, Dict]:
        """다음 액션 결정"""
        
        # 첫 번째 시도: 원본 쿼리
        if self.current_iteration == 0:
            return ActionType.EXECUTE_ORIGINAL, {"query": self.current_query}
        
        # 두 번째 시도: 레이블 없는 검색
        elif self.current_iteration == 1:
            return ActionType.EXECUTE_UNLABELED, {"question": self.original_question}
        
        # 세 번째 시도: 텍스트 검색
        elif self.current_iteration == 2:
            return ActionType.EXECUTE_TEXT_SEARCH, {"question": self.original_question}
        
        # 기본값
        return ActionType.RETRY_EXECUTION, {"query": self.current_query}
    
    async def _act(self, action: ActionType, action_input: Dict) -> Dict:
        """액션 실행"""
        
        try:
            if action == ActionType.EXECUTE_ORIGINAL:
                return await self._execute_original_query(action_input["query"])
            
            elif action == ActionType.EXECUTE_UNLABELED:
                return await self._execute_unlabeled_search(action_input["question"])
            
            elif action == ActionType.EXECUTE_TEXT_SEARCH:
                return await self._execute_text_search(action_input["question"])
            
            elif action == ActionType.RETRY_EXECUTION:
                await asyncio.sleep(1)  # 1초 대기
                return await self._execute_original_query(action_input["query"])
            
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
                return f"성공: 의미있는 결과를 찾았습니다. 결과 타입: {type(result)}", True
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
    
    async def _execute_original_query(self, query: str) -> Dict:
        """원본 쿼리 실행"""
        try:
            result = await self.mcp_manager.client.run_opencypher_query(query)
            
            return {
                'success': True,
                'result': result,
                'query': query,
                'strategy': 'original'
            }
            
        except Exception as e:
            return await self._handle_execution_error(e, query)
    
    async def _execute_unlabeled_search(self, question: str) -> Dict:
        """레이블 없는 노드 검색"""
        keywords = question.split()[:3]  # 첫 3개 키워드
        
        fallback_query = f"""
        MATCH (n)
        WHERE toString(n) CONTAINS '{keywords[0]}' 
        {f"OR toString(n) CONTAINS '{keywords[1]}'" if len(keywords) > 1 else ""}
        RETURN n LIMIT 10
        """
        
        try:
            result = await self.mcp_manager.client.run_opencypher_query(fallback_query)
            
            return {
                'success': True,
                'result': result,
                'query': fallback_query,
                'strategy': 'unlabeled'
            }
            
        except Exception as e:
            return await self._handle_execution_error(e, fallback_query)
    
    async def _execute_text_search(self, question: str) -> Dict:
        """텍스트 기반 전체 검색"""
        main_keyword = question.split()[0] if question.split() else "system"
        
        text_query = f"""
        MATCH (n)
        WHERE toString(n) CONTAINS '{main_keyword}'
        RETURN n, labels(n) as node_labels LIMIT 5
        """
        
        try:
            result = await self.mcp_manager.client.run_opencypher_query(text_query)
            
            return {
                'success': True,
                'result': result,
                'query': text_query,
                'strategy': 'text_search'
            }
            
        except Exception as e:
            return await self._handle_execution_error(e, text_query)
    
    async def _handle_execution_error(self, exception: Exception, query: str) -> Dict:
        """실행 에러 처리 및 라우팅 결정"""
        
        error_type = self.error_classifier.classify(exception)
        error_context = ErrorContext(
            error_type=error_type,
            original_error=str(exception),
            query=query,
            step_count=self.current_iteration,
            message=str(exception)
        )
        
        # 에러 타입별 라우팅 결정
        if error_type in [ErrorType.SYNTAX_ERROR]:
            return {
                'success': False,
                'route_to_agent': 'QueryGenerationAgent',
                'error_context': error_context,
                'reason': 'Syntax error detected - routing to query generation'
            }
        
        elif error_type in [ErrorType.SCHEMA_ERROR, ErrorType.LABEL_ERROR]:
            return {
                'success': False,
                'route_to_agent': 'SchemaAnalysisAgent', 
                'error_context': error_context,
                'reason': 'Schema/label error detected - routing to schema analysis'
            }
        
        else:
            # 일반 에러는 다음 전략으로 계속
            return {
                'success': False,
                'error': str(exception),
                'error_type': error_type.value,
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
        """결과 요약 - 실제 규정 내용 우선"""
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except:
                return str(result)[:200]
        
        if isinstance(result, dict):
            # 규정 내용 우선 처리
            if 'regulation_content' in result:
                content = result['regulation_content']
                return f"규정 내용: {content}"
            
            # Neptune Analytics 노드 구조 처리
            elif 'n' in result and isinstance(result['n'], dict):
                node = result['n']
                node_id = node.get('~id', 'Unknown')
                properties = node.get('~properties', {})
                
                # 레이블 추출
                label_prop = properties.get('<http://www.w3.org/2000/01/rdf-schema#label>', node_id)
                
                return f"노드: {label_prop} (ID: {node_id})"
            
            elif 'count(n)' in result:
                return f"{result['count(n)']}개 항목"
            else:
                return f"데이터: {str(result)[:100]}..."
        
        if isinstance(result, list):
            return f"{len(result)}개 항목"
        
        return str(result)[:200]

    def get_memory(self) -> list[str]:
        """에이전트 메모리 반환 (디버깅용)"""
        memory = []
        for step in self.steps:
            memory.append(f"Think {step.step_number}: {step.thought}")
            memory.append(f"Act {step.step_number}: {step.action.value}")
            memory.append(f"Observe {step.step_number}: {step.observation}")
        return memory
    
    @property
    def memory(self) -> list[str]:
        """BaseReActAgent 호환성을 위한 memory 속성"""
        return self.get_memory()
