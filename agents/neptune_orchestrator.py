"""
NeptuneMultiAgentOrchestrator - Multi-Agent 오케스트레이터
"""
import json
from typing import Dict
from .schema_analysis_agent import SchemaAnalysisAgent
from .query_generation_agent import QueryGenerationAgent
from .query_validation_agent import QueryValidationAgent
from .query_execution_agent_v2 import QueryExecutionAgentV2

class NeptuneMultiAgentOrchestrator:
    """Multi-Agent 오케스트레이터"""
    
    def __init__(self, schema_parser, hybrid_matcher, bedrock_client, mcp_manager):
        self.schema_agent = SchemaAnalysisAgent(schema_parser, hybrid_matcher, bedrock_client)
        self.query_agent = QueryGenerationAgent(bedrock_client, schema_parser, hybrid_matcher)
        self.validation_agent = QueryValidationAgent(schema_parser, bedrock_client)
        self.execution_agent = QueryExecutionAgentV2(mcp_manager, bedrock_client)
        self.bedrock = bedrock_client
    
    async def _translate_to_english(self, question: str) -> str:
        """한국어 질문을 영어로 번역 (전체 시스템 레벨)"""
        # 한국어 문자 포함 여부 확인
        if not any(ord(char) > 127 for char in question):
            return question  # 이미 영어
        
        try:
            response = self.bedrock.invoke_model(
                modelId="anthropic.claude-3-5-sonnet-20240620-v1:0",
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 100,
                    "messages": [{
                        "role": "user", 
                        "content": f"""다음 한국어 질문을 간결한 영어로 번역해주세요.

**한국어 질문**: {question}

간결한 영어로만 답변하세요."""
                    }]
                })
            )
            
            result = json.loads(response['body'].read())
            translated = result['content'][0]['text'].strip()
            
            # 첫 번째 줄만 사용 (불필요한 설명 제거)
            lines = [line.strip() for line in translated.split('\n') if line.strip()]
            return lines[0].strip() if lines else question
            
        except Exception as e:
            print(f"번역 실패: {e}")
            return question  # 번역 실패 시 원본 반환
    
    async def process_question(self, question: str) -> Dict:
        """전체 Multi-Agent 워크플로우 실행 (번역 우선 처리)"""
        
        # 0. 한국어 질문 영어 번역 (최우선)
        english_question = await self._translate_to_english(question)
        if english_question != question:
            print(f"🌐 번역: '{question}' → '{english_question}'")
        
        # 1. Schema Analysis Agent (영어 질문으로)
        schema_result = await self.schema_agent.process({"question": english_question})
        if not schema_result.get("success", True):
            print(f"⚠️ Schema 분석 실패, 하지만 계속 진행...")
        
        # 2. Query Generation Agent (영어 질문 + 원본 질문)
        query_context = {
            "question": english_question,
            "original_question": question,
            "schema_matches": schema_result
        }
        query_result = await self.query_agent.process(query_context)
        
        # 3. Query Execution Agent (바로 실행)
        execution_context = {
            "question": english_question,
            "original_question": question,
            "query": query_result.get("query", ""),
            "explanation": query_result.get("explanation", ""),
            "schema_matches": schema_result,
            "query_info": query_result
        }
        execution_result = await self.execution_agent.process(execution_context)
        
        # 3.5. 실행 실패 시 오류 분석 및 재시도
        if not execution_result.get("success", False) and execution_result.get("error"):
            print(f"⚠️ 쿼리 실행 실패, 오류 분석 시작...")
            
            validation_result = await self.validation_agent.analyze_error(
                execution_result.get("error", ""),
                query_result.get("query", ""),
                english_question
            )
            
            retry_agent = validation_result.get("retry_agent")
            print(f"🔄 {retry_agent}로 재시도: {validation_result.get('reason')}")
            
            # 재시도 로직
            if retry_agent == "SchemaAnalysisAgent":
                schema_result = await self.schema_agent.process({"question": english_question})
                query_context["schema_matches"] = schema_result
                query_result = await self.query_agent.process(query_context)
            elif retry_agent == "QueryGenerationAgent":
                # 단순화 힌트 추가
                query_context["simplify"] = True
                query_context["suggestion"] = validation_result.get("suggestion")
                query_result = await self.query_agent.process(query_context)
            
            # 재실행
            execution_context["query"] = query_result.get("query", "")
            execution_result = await self.execution_agent.process(execution_context)
            
            return {
                "original_question": question,
                "english_question": english_question,
                "schema_result": schema_result,
                "query_result": query_result,
                "validation_result": validation_result,
                "execution_result": execution_result,
                "final_result": execution_result.get("final_response") or execution_result.get("result"),
                "retry_performed": True
            }
        
        # 4. 최종 결과 반환 (정상 실행)
        return {
            "original_question": question,
            "english_question": english_question,
            "schema_result": schema_result,
            "query_result": query_result,
            "execution_result": execution_result,
            "final_result": execution_result.get("final_response") or execution_result.get("result"),
            "retry_performed": False
        }
