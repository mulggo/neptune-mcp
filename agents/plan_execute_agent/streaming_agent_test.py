"""
Plan-Execute Agent - 테스트용 boto3 버전
"""
import boto3
import json
import time
from typing import Dict, Any

class StreamingPlanExecuteAgent:
    """테스트용: boto3만 사용하는 스트리밍 에이전트"""
    
    def __init__(self, config=None, kb_id=None):
        self.config = config
        self.kb_id = kb_id or "PWRU19RDNE"
        
        # 기본 자격증명 사용 (IAM 역할 또는 AWS CLI 설정)
        self.bedrock_client = boto3.client('bedrock-agent-runtime', region_name='us-west-2')
        self.bedrock_runtime = boto3.client('bedrock-runtime', region_name='us-west-2')
    
    async def process_message_stream(self, message: str, session_id: str):
        """3단계 스트리밍 워크플로우"""
        
        if not message or not message.strip():
            yield "❌ 오류: 빈 질문입니다.\n\n"
            return
        
        try:
            # 1단계: 계획 수립
            yield "### 📋 1단계: 문서 분석 및 검색 계획 수립\n\n"
            async for chunk in self._plan_stream(message):
                yield chunk
            yield "\n\n---\n\n"
            
            # 2단계: 검색
            yield "### 🔍 2단계: Knowledge Base 검색\n\n"
            async for status in self._search_step(message):
                yield status
            yield "\n\n---\n\n"
            
            # 3단계: 답변 생성
            yield "### 🤖 3단계: 최종 답변 생성\n\n"
            reranked_docs = getattr(self, '_search_results', [])
            async for chunk in self._answer_stream(message, reranked_docs[:3]):
                yield chunk
            
        except Exception as e:
            yield f"❌ 워크플로우 오류: {str(e)}\n\n"
    
    async def _plan_stream(self, message: str):
        """1단계: 계획 수립 스트리밍"""
        try:
            plan_prompt = f"""
질문: {message}

선박 소방 규정 문서에서 이 질문과 관련된 문서들을 분석하고 검색 계획을 수립하세요.
관련 키워드와 검색 전략을 설명해주세요.
"""
            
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
            yield f"계획 수립 오류: {str(e)}"
    
    async def _search_step(self, message: str):
        """2단계: 검색 실행"""
        yield "검색 중..."
        
        search_results = self._execute_neptune_search(message)
        yield f" 완료! {len(search_results)}개 문서 발견\n\n"
        
        yield "Cohere Reranking 실행 중..."
        reranked_docs = self._cohere_rerank(message, search_results)
        yield f" 완료! 상위 {len(reranked_docs)}개 문서 선별\n\n"
        
        self._search_results = reranked_docs
        yield "검색 완료!"
    
    async def _answer_stream(self, message: str, context_docs: list):
        """3단계: 답변 생성 스트리밍"""
        try:
            if not context_docs:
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
            yield f"답변 생성 오류: {str(e)}"
    
    def get_last_result(self) -> Dict[str, Any]:
        """마지막 결과 반환"""
        return {
            "success": True,
            "content": "테스트 완료",
            "references": getattr(self, '_last_references', []),
            "agent_type": "test_streaming"
        }
    
    def _execute_neptune_search(self, query: str) -> list:
        """Neptune 검색"""
        try:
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
        """Cohere Reranking"""
        try:
            if len(documents) <= 3:
                return documents
            
            bedrock_agent_client = boto3.client('bedrock-agent-runtime', region_name='us-west-2')
            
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
            
            reranked_results = []
            for result in response.get('results', []):
                import copy
                original_doc = copy.deepcopy(documents[result['index']])
                original_doc['rerank_score'] = result['relevanceScore']
                reranked_results.append(original_doc)
            
            return reranked_results
            
        except Exception as e:
            return documents[:5]