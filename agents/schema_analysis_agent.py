"""
SchemaAnalysisAgent - LLM 기반 ReAct 스키마 분석 에이전트
"""
import json
from typing import Dict
from .base_react_agent import BaseReActAgent

class SchemaAnalysisAgent(BaseReActAgent):
    """3단계: 스키마 분석 및 매칭 에이전트 (LLM 기반 ReAct)"""
    
    def __init__(self, schema_parser, hybrid_matcher, bedrock_client):
        super().__init__("SchemaAnalysisAgent")
        self.schema_parser = schema_parser
        self.hybrid_matcher = hybrid_matcher  # Titan V2 + 캐싱
        self.bedrock = bedrock_client         # Claude 추론
    
    async def think(self, context: Dict) -> str:
        # 최근 메시지 히스토리 포함
        history = "\n".join(self.messages[-6:]) if self.messages else "없음"
        
        prompt = f"""질문: "{context['question']}"
이전 시도들:
{history}

다음 중 어떤 액션을 할까요?
1. 기본 매칭 (top_k=5)
2. 넓은 범위 매칭 (top_k=10, 낮은 임계값)
3. 레이블 없는 노드 조회
4. 완료

"ACTION: 1" 형식으로 답하세요."""
        
        return await self._call_llm(prompt)
    
    async def act(self, thought: str, context: Dict) -> Dict:
        question = context['question']
        
        if "ACTION: 1" in thought:
            matches = self.hybrid_matcher.find_best_matches(question, top_k=5)
            return {"matches": matches, "best_score": matches[0][1] if matches else 0.0, "suggested_labels": [m[0] for m in matches]}
        elif "ACTION: 2" in thought:
            matches = self.hybrid_matcher.find_best_matches(question, top_k=10)
            return {"matches": matches, "best_score": matches[0][1] if matches else 0.0, "suggested_labels": [m[0] for m in matches]}
        elif "ACTION: 3" in thought:
            matches = self.hybrid_matcher.find_best_matches(question, top_k=10, include_unlabeled=True)
            return {"matches": matches, "best_score": matches[0][1] if matches else 0.0, "unlabeled_search": True}
        else:  # ACTION: 4 또는 완료
            return {"action": "complete", "matches": []}
    
    async def observe(self, action_result: Dict) -> Dict:
        if action_result.get("action") == "complete":
            return {"decision": "complete", "continue": False}
        
        matches = action_result.get("matches", [])
        best_score = matches[0][1] if matches else 0
        
        prompt = f"""결과: {len(matches)}개, 최고 점수: {best_score}
이 결과로 충분한가요? 아니면 다른 액션을 시도해야 하나요?"""
        
        result = await self._call_llm(prompt)
        return {
            "decision": "complete" if "충분" in result else "retry",
            "continue": "충분" not in result
        }
    
    async def _call_llm(self, prompt: str) -> str:
        try:
            response = self.bedrock.invoke_model(
                modelId="anthropic.claude-3-5-sonnet-20240620-v1:0",
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 200,
                    "messages": [{"role": "user", "content": prompt}]
                })
            )
            result = json.loads(response['body'].read())
            return result['content'][0]['text'].strip()
        except Exception as e:
            print(f"LLM 호출 오류: {e}")
            return "ACTION: 1"  # 기본값 반환
    
    async def _query_unlabeled_nodes(self, question: str) -> Dict:
        """레이블 없는 노드 조회 - 이제 HybridMatcher에서 처리"""
        # 이 메서드는 더 이상 사용되지 않음
        return {"matches": [], "unlabeled_search": True}
