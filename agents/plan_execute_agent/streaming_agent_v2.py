"""
간단한 스트리밍 Plan-Execute Agent
기존 로직 유지 + strands 스트리밍만 추가
"""
import boto3
import json
import time
from typing import Dict, Any
from strands import Agent
from strands.models import BedrockModel
from botocore.exceptions import ClientError

class StreamingPlanExecuteAgent:
    """간단한 스트리밍 Plan-Execute 에이전트"""
    
    def __init__(self, config=None, kb_id=None):
        self.config = config
        # config에서 kb_id 추출 시도, 없으면 기본값 사용
        if config and hasattr(config, 'knowledge_base_id'):
            self.kb_id = config.knowledge_base_id
        elif kb_id:
            self.kb_id = kb_id
        else:
            self.kb_id = "PWRU19RDNE"
        
        # 기존 boto3 클라이언트 (검색용)
        self.bedrock_client = boto3.client('bedrock-agent-runtime', region_name='us-west-2')
        self.bedrock_runtime = boto3.client('bedrock-runtime', region_name='us-west-2')
        self.dynamodb = boto3.resource('dynamodb', region_name='us-west-2')
        self.ocr_table_name = 'ship-firefighting-ocr'
        
        # strands 모델 (스트리밍용)
        self.model = BedrockModel(
            model_id="anthropic.claude-3-5-sonnet-20240620-v1:0",
            temperature=0.0,
            region_name="us-west-2"
        )
        
        # 기존 문서 목록
        self.SHIP_DOCUMENTS = [
            "DNV-RU-SHIP-Pt4 Ch6 (Fire Safety Systems)",
            "DNV-RU-SHIP-Pt6 Ch5 Sec4 (Safety Equipment)",
            "Design guidance - Spoolcutting",
            "Design guidance - Support Systems", 
            "Design guidance - Hull Penetration",
            "SOLAS Chapter II-2 (Fire Protection & Detection)",
            "FSS Code (Fire Safety Systems)",
            "IGC Code (Gas Carrier Safety)",
            "SOLAS Insulation Penetration Guidelines",
            "Piping Practice - Support Systems",
            "Piping Practice - Hull Penetration"
        ]
    
    async def process_message_stream(self, message: str, session_id: str):
        """3단계 스트리밍 워크플로우"""
        
        if not message or not message.strip():
            yield "❌ 오류: 빈 질문입니다.\n\n"
            return
        
        try:
            # 1단계: 계획 수립 스트리밍
            yield "### 📋 1단계: 문서 분석 및 검색 계획 수립\n\n"
            plan_text = ""
            async for chunk in self._plan_stream(message):
                plan_text += chunk
                yield chunk
            yield "\n\n---\n\n"
            
            # 1단계 결과에서 검색 키워드 추출
            search_query = self._extract_search_keywords(plan_text, message)
            
            # 2단계: 검색 실행
            yield "### 🔍 2단계: Knowledge Base 검색\n\n"
            yield f"**검색 쿼리**: {search_query}\n\n"
            yield "검색 중..."
            search_results = self._execute_neptune_search(search_query)
            yield f" 완료! {len(search_results)}개 문서 발견\n\n"
            
            # 검색된 문서 목록 표시
            if search_results:
                yield "**📋 발견된 문서들:**\n"
                for i, doc in enumerate(search_results[:10], 1):  # 최대 10개만 표시
                    score = doc.get('score', 0.0)
                    source = doc.get('source_file', doc.get('source', 'Unknown'))
                    page = doc.get('page_number', '?')
                    yield f"{i}. {source} (페이지 {page}) - 점수: {score:.3f}\n"
                yield "\n"
            
            yield "Cohere Reranking 실행 중..."
            reranked_docs = self._cohere_rerank(message, search_results)
            yield f" 완료!\n\n"
            
            # Reranking 결과 표시
            if reranked_docs:
                yield "**🎯 상위 선별된 문서들:**\n"
                for i, doc in enumerate(reranked_docs[:5], 1):  # 상위 5개
                    rerank_score = doc.get('rerank_score', doc.get('score', 0.0))
                    source = doc.get('source_file', doc.get('source', 'Unknown'))
                    page = doc.get('page_number', '?')
                    yield f"{i}. {source} (페이지 {page}) - Rerank 점수: {rerank_score:.3f}\n"
                yield "\n"
            
            yield "검색 완료!\n\n---\n\n"
            
            # 3단계: 답변 생성 스트리밍
            yield "### 🤖 3단계: 최종 답변 생성\n\n"
            final_answer = ""
            async for chunk in self._answer_stream(message, reranked_docs[:5]):
                final_answer += chunk
                yield chunk
            
            # 참조 정보 저장
            self._last_references = self._format_references(reranked_docs[:5])
            self._last_final_answer = final_answer
            
        except Exception as e:
            yield f"❌ 워크플로우 오류: {str(e)}\n\n"
    
    async def _plan_stream(self, message: str):
        """1단계: 계획 수립 스트리밍"""
        try:
            plan_prompt = f"""
질문: {message}

11개 선박 규정 문서:
{chr(10).join([f"{i+1}. {doc}" for i, doc in enumerate(self.SHIP_DOCUMENTS)])}

작업: 질문과 관련된 문서들을 선택하고 검색 계획을 수립하세요.
관련 키워드와 검색 전략을 설명해주세요.
"""
            
            agent = Agent(
                system_prompt="당신은 선박 소방 규정 전문가입니다.",
                model=self.model
            )
            
            async for event in agent.stream_async(plan_prompt):
                if "data" in event:
                    yield event["data"]
                    
        except Exception as e:
            yield f"계획 수립 오류: {str(e)}"
    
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
            
            agent = Agent(
                system_prompt="당신은 선박 소방 규정 전문가입니다. 제공된 문서를 바탕으로 정확한 답변을 제공하세요.",
                model=self.model
            )
            
            async for event in agent.stream_async(answer_prompt):
                if "data" in event:
                    yield event["data"]
                    
        except Exception as e:
            yield f"답변 생성 오류: {str(e)}"
    
    def get_last_result(self) -> Dict[str, Any]:
        """마지막 결과 반환"""
        return {
            "success": True,
            "content": getattr(self, '_last_final_answer', ''),
            "references": getattr(self, '_last_references', []),
            "agent_type": "streaming_plan_execute"
        }
    
    # 기존 검색 로직 그대로 유지
    def _execute_neptune_search(self, query: str) -> list:
        """기존 Neptune 검색 로직"""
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
                
                # OCR 텍스트 처리
                page_number = metadata.get('x-amz-bedrock-kb-document-page-number')
                document_id = self._extract_document_id_from_source(source_uri)
                ocr_text = self._get_ocr_from_dynamodb(document_id, str(int(page_number)) if page_number else '1')
                if not ocr_text:
                    ocr_text = content_text
                
                # 이미지 URI
                image_uri = self._get_image_url_from_dynamodb(document_id, str(int(page_number)) if page_number else '1')
                page_number = int(metadata.get('x-amz-bedrock-kb-document-page-number', 1))
                
                results.append({
                    'content': ocr_text,
                    'source': source_file,
                    'score': result.get('score', 0.0),
                    'source_file': source_file,
                    'page_number': page_number,
                    'ocr_text': ocr_text,
                    'image_uri': image_uri,
                    'has_multimodal': bool(image_uri),
                    'metadata': metadata
                })
            
            return results
            
        except Exception as e:
            return []
    
    def _cohere_rerank(self, query: str, documents: list) -> list:
        """기존 Cohere Reranking 로직"""
        try:
            if len(documents) <= 3:
                return documents
            
            docs_for_rerank = [{"text": doc["content"]} for doc in documents[:5]]
            
            response = self.bedrock_runtime.invoke_model(
                modelId='cohere.rerank-v3-5:0',
                body=json.dumps({
                    "query": query,
                    "documents": docs_for_rerank,
                    "top_k": min(5, len(docs_for_rerank)),
                    "return_documents": True
                })
            )
            
            result = json.loads(response['body'].read())
            reranked_results = []
            
            for item in result.get('results', []):
                import copy
                original_doc = copy.deepcopy(documents[item['index']])
                original_doc['rerank_score'] = item['relevance_score']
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
                "source_file": doc.get('source_file', doc['source']),
                "page_number": doc.get('page_number', 1),
                "ocr_text": doc.get('ocr_text', doc['content']),
                "image_uri": doc.get('image_uri', ''),
                "has_multimodal": doc.get('has_multimodal', False),
                "metadata": doc.get('metadata', {})
            })
        return references
    
    def _get_ocr_from_dynamodb(self, document_id: str, page_number: str) -> str:
        """DynamoDB OCR 조회"""
        try:
            table = self.dynamodb.Table(self.ocr_table_name)
            response = table.get_item(
                Key={'document_id': document_id, 'page_number': page_number}
            )
            if 'Item' in response:
                return response['Item'].get('ocr_text', '')
            return ''
        except Exception as e:
            return ''
    
    def _get_image_url_from_dynamodb(self, document_id: str, page_number: str) -> str:
        """DynamoDB 이미지 URL 조회"""
        try:
            table = self.dynamodb.Table(self.ocr_table_name)
            response = table.get_item(
                Key={'document_id': document_id, 'page_number': page_number}
            )
            if 'Item' in response:
                return response['Item'].get('page_image_url', '')
            return ''
        except Exception as e:
            return ''
    
    def _extract_search_keywords(self, plan_text: str, original_message: str) -> str:
        """계획 텍스트에서 검색 키워드 추출"""
        try:
            # 계획 텍스트에서 주요 키워드 추출 시도
            import re
            
            # 주요 키워드 패턴 찾기
            keywords = []
            
            # 영어 키워드 추출 (대문자 단어들)
            english_words = re.findall(r'\b[A-Z][A-Za-z]{2,}\b', plan_text)
            keywords.extend(english_words[:5])  # 상위 5개
            
            # 한글 주요 단어 추출
            korean_keywords = ['소화기', '소화', '화재', '안전', '방화', '감지', '시스템', '설비', '규정', '기준']
            for keyword in korean_keywords:
                if keyword in plan_text or keyword in original_message:
                    keywords.append(keyword)
            
            # 기본 검색어 생성
            if keywords:
                # 중복 제거 및 정리
                unique_keywords = list(dict.fromkeys(keywords))[:8]  # 상위 8개
                search_query = ' '.join(unique_keywords) + ' ' + original_message
            else:
                search_query = original_message
            
            return search_query
            
        except Exception as e:
            # 오류 시 원본 메시지 사용
            return original_message
    
    def _extract_document_id_from_source(self, source_uri: str) -> str:
        """문서 ID 추출"""
        if not source_uri:
            return 'default_document'
        
        filename = source_uri.split('/')[-1].replace('.pdf', '').replace('.PDF', '')
        
        if 'SOLAS' in filename:
            return 'solas_chapter2'
        elif 'DNV-RU-SHIP-Pt4' in filename:
            return 'dnv_pt4_ch6'
        elif 'DNV-RU-SHIP-Pt6' in filename:
            return 'dnv_pt6_ch5'
        elif 'FSS' in filename:
            return 'fss_code'
        elif 'IGC' in filename:
            return 'igc_code'
        elif 'Design guidance_Spoolcutting' in filename:
            return 'design_guidance_spoolcutting'
        elif 'Design guidance_Support' in filename:
            return 'design_guidance_support'
        elif 'Design_guidance_hull_penetration' in filename:
            return 'design_guidance_hull_penetration'
        elif 'Piping practice_Support' in filename:
            return 'piping_practice_support'
        elif 'Piping_practice_hull_penetration' in filename:
            return 'piping_practice_hull_penetration'
        else:
            return filename.lower().replace(' ', '_').replace('-', '_')