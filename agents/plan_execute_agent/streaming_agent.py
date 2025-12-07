"""
Plan-Execute Agent - 스트리밍 버전
"""
import os
import boto3
import json
import time
from typing import Dict, Any

# strands 제거하고 기존 boto3만 사용

class StreamingPlanExecuteAgent:
    """스트리밍 지원 Plan-Execute 에이전트"""
    
    def __init__(self, config=None, kb_id=None):
        self.config = config
        self.kb_id = kb_id or "PWRU19RDNE"
        
        # 기본 자격증명 사용 (IAM 역할 또는 AWS CLI 설정)
        self.bedrock_client = boto3.client('bedrock-agent-runtime', region_name='us-west-2')
        self.bedrock_runtime = boto3.client('bedrock-runtime', region_name='us-west-2')
        
        # boto3만 사용
    
    async def process_message_stream(self, message: str, session_id: str):
        """3단계 스트리밍 워크플로우 - 오케스트레이터 메서드"""
        
        # 빈 메시지 검증
        if not message or not message.strip():
            yield "❌ 오류: 빈 질문입니다. 구체적인 질문을 입력해주세요.\n\n"
            return
        
        try:
            # 1단계: 계획 수립 스트리밍
            yield "### 📋 1단계: 문서 분석 및 검색 계획 수립\n\n"
            plan_text = ""
            try:
                async for chunk in self._plan_stream(message):
                    plan_text += chunk
                    yield chunk
            except Exception as e:
                yield f"❌ 계획 수립 중 오류: {str(e)}\n\n"
                return
            yield "\n\n---\n\n"
            
            # 2단계: 검색 실행 (진행상황 표시)
            yield "### 🔍 2단계: Knowledge Base 검색\n\n"
            try:
                async for status in self._search_step(message):
                    yield status
                # 검색 결과는 인스턴스 변수에서 가져오기
                reranked_docs = getattr(self, '_search_results', [])
            except Exception as e:
                yield f"❌ 검색 중 오류: {str(e)}\n\n"
                reranked_docs = []
            yield "\n\n---\n\n"
            
            # 3단계: 최종 답변 생성 스트리밍
            yield "### 🤖 3단계: 최종 답변 생성\n\n"
            final_answer = ""
            try:
                async for chunk in self._answer_stream(message, reranked_docs[:3]):
                    final_answer += chunk
                    yield chunk
            except Exception as e:
                yield f"❌ 답변 생성 중 오류: {str(e)}\n\n"
                return
            
            # 참조 정보 저장 (스트리밍 완료 후)
            self._last_references = self._format_references(reranked_docs[:5])
            self._last_final_answer = final_answer
            
        except Exception as e:
            yield f"❌ 전체 워크플로우 오류: {str(e)}\n\n"
    
    async def _plan_stream(self, message: str):
        """1단계: 계획 수립 스트리밍"""
        try:
            # 빈 메시지 검증
            if not message or not message.strip():
                yield "❌ 빈 질문으로는 계획을 수립할 수 없습니다."
                return
            plan_prompt = f"""
질문: {message}

선박 소방 규정 문서에서 이 질문과 관련된 문서들을 분석하고 검색 계획을 수립하세요.
관련 키워드와 검색 전략을 설명해주세요.
"""
            
            # boto3 converse_stream 직접 사용
            response = self.bedrock_runtime.converse_stream(
                modelId='anthropic.claude-3-5-sonnet-20240620-v1:0',
                messages=[{'role': 'user', 'content': [{'text': plan_prompt}]}],
                system=[{'text': '당신은 선박 소방 규정 전문가입니다.'}],
                inferenceConfig={'temperature': 0.0}
            )
            
            for event in response['stream']:
                if 'contentBlockDelta' in event:
                    delta = event['contentBlockDelta']['delta']
                    if 'text' in delta:
                        yield delta['text']
        except Exception as e:
            yield f"계획 수립 에이전트 오류: {str(e)}"
    
    async def _search_step(self, message: str):
        """2단계: 검색 실행 (진행상황 표시)"""
        # 쿼리 유효성 검증
        if not message or not message.strip():
            yield "❌ 빈 쿼리로 검색할 수 없습니다.\n\n"
            self._search_results = []
            return
        
        yield "검색 중..."
        
        search_results = self._execute_neptune_search(message)
        yield f" 완료! {len(search_results)}개 문서 발견\n\n"
        
        # Cohere Reranking
        yield "Cohere Reranking 실행 중..."
        reranked_docs = self._cohere_rerank(message, search_results)
        yield f" 완료! 상위 {len(reranked_docs)}개 문서 선별\n\n"
        
        # 검색 결과를 인스턴스 변수에 저장 (list 직접 yield 방지)
        self._search_results = reranked_docs
        yield "검색 완료!"
    
    async def _answer_stream(self, message: str, context_docs: list):
        """3단계: 답변 생성 스트리밍"""
        try:
            if not context_docs:
                yield "검색된 문서가 없어 일반적인 답변을 제공합니다.\n\n"
                context = "관련 문서를 찾을 수 없습니다."
            else:
                context = "\n\n".join([f"[문서 {i+1}] {doc['content'][:500]}..." 
                                      for i, doc in enumerate(context_docs)])
            
            answer_prompt = f"""
질문: {message}

관련 문서:
{context}

위 문서들을 바탕으로 질문에 대한 정확하고 상세한 한국어 답변을 작성하세요.
"""
            
            # boto3 converse_stream 직접 사용
            response = self.bedrock_runtime.converse_stream(
                modelId='anthropic.claude-3-5-sonnet-20240620-v1:0',
                messages=[{'role': 'user', 'content': [{'text': answer_prompt}]}],
                system=[{'text': '당신은 선박 소방 규정 전문가입니다. 제공된 문서를 바탕으로 정확한 답변을 제공하세요.'}],
                inferenceConfig={'temperature': 0.0}
            )
            
            for event in response['stream']:
                if 'contentBlockDelta' in event:
                    delta = event['contentBlockDelta']['delta']
                    if 'text' in delta:
                        yield delta['text']
        except Exception as e:
            yield f"답변 생성 에이전트 오류: {str(e)}"
    
    def get_last_result(self) -> Dict[str, Any]:
        """마지막 스트리밍 결과 반환"""
        return {
            "success": True,
            "content": getattr(self, '_last_final_answer', ''),
            "references": getattr(self, '_last_references', []),
            "agent_type": "streaming_plan_execute"
        }
    
    def _execute_neptune_search(self, query: str) -> list:
        """기존 검색 로직 유지"""
        try:
            # 빈 쿼리 처리
            if not query or query.strip() == "":
                return []
            
            response = self.bedrock_client.retrieve(
                knowledgeBaseId=self.kb_id,
                retrievalQuery={'text': query.strip()},
                retrievalConfiguration={
                    'vectorSearchConfiguration': {
                        'numberOfResults': 10
                    }
                }
            )
            
            results = []
            for result in response['retrievalResults']:
                metadata = result.get('metadata', {})
                content_text = result.get('content', {}).get('text', '')
                source_uri = metadata.get('x-amz-bedrock-kb-source-uri', '')
                source_file = source_uri.split('/')[-1] if source_uri else 'Unknown'
                
                results.append({
                    'content': content_text,
                    'source': source_file,
                    'score': result.get('score', 0.0),
                    'metadata': metadata
                })
            
            return results
        except Exception as e:
            return []
    
    def _cohere_rerank(self, query: str, documents: list) -> list:
        """AWS Bedrock Rerank API 사용 (올바른 방식)"""
        try:
            if len(documents) <= 3:
                return documents
            
            # Bedrock Agent Runtime 클라이언트 사용
            bedrock_agent_client = boto3.client('bedrock-agent-runtime', region_name='us-west-2')
            
            # AWS 공식 문서에 따른 올바른 형식
            sources = [
                {
                    "type": "INLINE",
                    "inlineDocumentSource": {
                        "type": "TEXT",
                        "textDocument": {
                            "text": doc["content"]
                        }
                    }
                } for doc in documents[:5]
            ]
            
            response = bedrock_agent_client.rerank(
                queries=[
                    {
                        "type": "TEXT",
                        "textQuery": {
                            "text": query
                        }
                    }
                ],
                sources=sources,
                rerankingConfiguration={
                    "type": "BEDROCK_RERANKING_MODEL",
                    "bedrockRerankingConfiguration": {
                        "numberOfResults": min(5, len(documents)),
                        "modelConfiguration": {
                            "modelArn": f"arn:aws:bedrock:us-west-2::foundation-model/cohere.rerank-v3-5:0"
                        }
                    }
                }
            )
            
            # 결과 처리
            reranked_results = []
            for result in response.get('results', []):
                import copy
                original_doc = copy.deepcopy(documents[result['index']])
                original_doc['rerank_score'] = result['relevanceScore']
                reranked_results.append(original_doc)
            
            return reranked_results
            
        except Exception as e:
            return documents[:5]
    
    def _format_references(self, documents: list) -> list:
        """참조 문서 포맷팅"""
        references = []
        for i, doc in enumerate(documents):
            references.append({
                "id": f"ref_{i+1}",
                "content": doc['content'][:500] + "..." if len(doc['content']) > 500 else doc['content'],
                "source": doc['source'],
                "score": doc.get('rerank_score', doc['score']),
                "source_file": doc['source'],
                "page_number": 1,
                "ocr_text": doc['content'],
                "image_uri": "",
                "metadata": doc.get('metadata', {})
            })
        return references