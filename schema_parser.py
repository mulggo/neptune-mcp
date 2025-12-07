"""
Neptune 스키마 파싱 시스템
"""
import json
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Dict


class SchemaParser:
    """Neptune 스키마 정보 파싱"""
    
    def __init__(self, mcp_client):
        self.available_labels = []
        self.available_properties = {}
        self.available_relationships = []
        self.unlabeled_nodes = []
        self.mcp_client = mcp_client
        self._parse_schema()
    
    def _parse_schema(self):
        """MCP로 실제 라벨, 관계, 라벨없는 노드 수집"""
        if self.mcp_client:
            self._collect_real_labels()
            self._collect_real_relationships()
            self._collect_unlabeled_nodes()
    
    def _collect_real_labels(self):
        """MCP로 실제 Neptune 라벨 수집"""
        try:
            import asyncio
            import concurrent.futures
            import json
            
            query = '''
            MATCH (n) 
            WHERE size(labels(n)) > 0
            RETURN collect(distinct labels(n)[0]) as all_labels
            '''
            
            def sync_mcp_call():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(
                        self.mcp_client.run_opencypher_query(query)
                    )
                finally:
                    loop.close()
            
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(sync_mcp_call)
                result = future.result(timeout=10)
            
            if isinstance(result, str):
                result = json.loads(result)
            
            if result and isinstance(result, dict) and 'all_labels' in result:
                real_labels = result['all_labels']
                print(f"🔍 MCP에서 {len(real_labels)}개 실제 라벨 발견")
                
                # 기존 라벨 리스트를 실제 라벨로 교체
                self.available_labels = real_labels
                print(f"✅ 실제 라벨 수집 완료: {len(self.available_labels)}개")
                
        except Exception as e:
            print(f"❌ 실제 라벨 수집 실패: {e}")
    def _collect_real_relationships(self):
        """MCP로 실제 Neptune 관계 수집"""
        try:
            import asyncio
            import concurrent.futures
            import json
            
            query = '''
            MATCH ()-[r]->()
            RETURN collect(distinct type(r)) as all_relationships
            '''
            
            def sync_mcp_call():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(
                        self.mcp_client.run_opencypher_query(query)
                    )
                finally:
                    loop.close()
            
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(sync_mcp_call)
                result = future.result(timeout=10)
            
            if isinstance(result, str):
                result = json.loads(result)
            
            if result and isinstance(result, dict) and 'all_relationships' in result:
                real_relationships = result['all_relationships']
                print(f"🔍 MCP에서 {len(real_relationships)}개 실제 관계 발견")
                
                # 관계 리스트 업데이트
                self.available_relationships = real_relationships
                print(f"✅ 실제 관계 수집 완료: {len(self.available_relationships)}개")
                
        except Exception as e:
            print(f"❌ 실제 관계 수집 실패: {e}")
            # 실패해도 빈 리스트로 계속 진행
    
    
    def get_labels(self) -> List[str]:
        """사용 가능한 모든 레이블 반환"""
        return self.available_labels
    
    def get_properties(self, label: str = None) -> Dict[str, List[str]]:
        """레이블별 속성 반환 (레이블 미지정 시 전체)"""
        if label:
            return self.available_properties.get(label, [])
        return self.available_properties
    
    def get_relationships(self) -> List[str]:
        """사용 가능한 관계 타입 반환"""
        return self.available_relationships
    
    def _collect_unlabeled_nodes(self):
        """MCP로 라벨없는 노드 수집 - 이벤트 루프 문제 해결"""
        try:
            import asyncio
            import threading
            import concurrent.futures
            import json
            
            # 모든 라벨없는 노드를 collect()로 수집
            query = '''
            MATCH (n) 
            WHERE labels(n) = []
            RETURN collect({
                id: id(n), 
                desc: coalesce(n.`<http://www.w3.org/2000/01/rdf-schema#comment>`, "")
            }) as unlabeled_nodes
            '''
            
            def sync_mcp_call():
                """별도 스레드에서 새 이벤트 루프로 MCP 호출"""
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(
                        self.mcp_client.run_opencypher_query(query)
                    )
                finally:
                    loop.close()
            
            # 별도 스레드에서 실행 (기존 이벤트 루프와 충돌 방지)
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(sync_mcp_call)
                result = future.result(timeout=10)  # 10초 타임아웃
            
            # JSON 문자열인 경우 파싱
            if isinstance(result, str):
                result = json.loads(result)
            
            if result and isinstance(result, dict) and 'unlabeled_nodes' in result:
                nodes = result['unlabeled_nodes']
                print(f"🔍 MCP에서 {len(nodes)}개 라벨없는 노드 발견")
                
                for node in nodes:
                    node_id = node.get('id', '')
                    description = node.get('desc', '')
                    
                    if node_id:  # 빈 ID가 아닌 경우만 추가
                        self.unlabeled_nodes.append({
                            'id': node_id,
                            'searchable_text': self._extract_searchable_text(node_id, description),
                            'description': description
                        })
                
                print(f"✅ 라벨없는 노드 수집 완료: {len(self.unlabeled_nodes)}개")
                
        except Exception as e:
            print(f"❌ 라벨없는 노드 수집 실패: {e}")
            import traceback
            traceback.print_exc()
            # 실패해도 빈 리스트로 계속 진행
    
    def _extract_searchable_text(self, node_id: str, description: str) -> str:
        """노드 ID와 설명에서 검색 가능한 텍스트 추출"""
        # URI에서 마지막 부분 추출 (예: IdentificationLevel)
        if '#' in node_id:
            id_part = node_id.split('#')[-1]
        else:
            id_part = node_id.split('/')[-1]
        
        # CamelCase를 단어로 분리
        import re
        words = re.findall(r'[A-Z][a-z]*|[a-z]+', id_part)
        id_text = ' '.join(words)
        
        return f"{id_text} {description}".strip()
    
    def get_unlabeled_nodes(self) -> List[Dict]:
        """라벨없는 노드 정보 반환"""
        return self.unlabeled_nodes


class HybridMatcher:
    """하이브리드 매칭 시스템 (문자열 + 키워드 + 시맨틱)"""
    
    def __init__(self, schema_parser: SchemaParser, bedrock_client):
        if bedrock_client is None:
            raise ValueError("❌ Bedrock 클라이언트 필수! None 허용 안함")
        
        self.schema = schema_parser
        self.bedrock = bedrock_client
        self.embedding_cache = {}
        
        # 초기화 시 Bedrock 연결 테스트
        self._test_bedrock_connection()
    
    def _test_bedrock_connection(self):
        """Bedrock 연결 강제 검증"""
        try:
            test_embedding = self._get_embedding("test")
            if not test_embedding or len(test_embedding) != 1024:
                raise Exception("임베딩 생성 실패 또는 잘못된 차원")
        except Exception as e:
            raise RuntimeError(f"❌ Bedrock 연결 실패: {e}")
    
    def find_best_matches(self, user_term: str, top_k: int = 3, include_unlabeled: bool = False) -> List[tuple]:
        """하이브리드 방식으로 최적 매칭 찾기 - 시맨틱 매칭 필수"""
        schema_labels = self.schema.get_labels()
        scores = {}
        
        # 라벨있는 노드들 매칭
        for label in schema_labels:
            # 1. 문자열 유사도 (20%)
            string_score = self._calculate_string_similarity(user_term, label)
            
            # 2. 키워드 매칭 (30%)
            keyword_score = self._calculate_keyword_similarity(user_term, label)
            
            # 3. 시맨틱 임베딩 (50%) - 필수!
            semantic_score = self._calculate_semantic_similarity(user_term, label)
            if semantic_score is None:
                raise RuntimeError(f"❌ 시맨틱 매칭 실패: {label}")
            
            # 4. 가중 평균 계산
            final_score = (
                string_score * 0.2 +
                keyword_score * 0.3 +
                semantic_score * 0.5
            )
            
            scores[label] = final_score
        
        # 라벨없는 노드들도 포함
        if include_unlabeled:
            for node in self.schema.get_unlabeled_nodes():
                searchable_text = node['searchable_text']
                
                string_score = self._calculate_string_similarity(user_term, searchable_text)
                keyword_score = self._calculate_keyword_similarity(user_term, searchable_text)
                semantic_score = self._calculate_semantic_similarity(user_term, searchable_text)
                
                if semantic_score is None:
                    raise RuntimeError(f"❌ 시맨틱 매칭 실패: {node['id']}")
                
                final_score = (
                    string_score * 0.2 +
                    keyword_score * 0.3 +
                    semantic_score * 0.5
                )
                
                scores[node['id']] = final_score
        
        # 상위 K개 반환
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return sorted_scores[:top_k]
    
    def find_best_matches_with_keywords(self, extracted_keywords: List[str], top_k: int = 3, include_unlabeled: bool = False) -> List[tuple]:
        """추출된 키워드로 하이브리드 매칭"""
        schema_labels = self.schema.get_labels()
        scores = {}
        
        # 키워드들을 하나의 문자열로 결합
        keywords_text = " ".join(extracted_keywords)
        
        # 라벨있는 노드들 매칭
        for label in schema_labels:
            # 1. 키워드 직접 매칭 (40%)
            keyword_score = self._calculate_keywords_similarity(extracted_keywords, label)
            
            # 2. 시맨틱 임베딩 (60%) - 키워드 기반이므로 가중치 증가
            semantic_score = self._calculate_semantic_similarity(keywords_text, label)
            if semantic_score is None:
                raise RuntimeError(f"❌ 시맨틱 매칭 실패: {label}")
            
            # 3. 가중 평균 계산
            final_score = (
                keyword_score * 0.4 +
                semantic_score * 0.6
            )
            
            scores[label] = final_score
        
        # 라벨없는 노드들도 포함
        if include_unlabeled:
            for node in self.schema.get_unlabeled_nodes():
                searchable_text = node['searchable_text']
                
                keyword_score = self._calculate_keywords_similarity(extracted_keywords, searchable_text)
                semantic_score = self._calculate_semantic_similarity(keywords_text, searchable_text)
                
                if semantic_score is None:
                    raise RuntimeError(f"❌ 시맨틱 매칭 실패: {node['id']}")
                
                final_score = (
                    keyword_score * 0.4 +
                    semantic_score * 0.6
                )
                
                scores[node['id']] = final_score
        
        # 상위 K개 반환
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return sorted_scores[:top_k]
    
    def _calculate_string_similarity(self, term1: str, term2: str) -> float:
        """문자열 유사도 계산 (difflib 기반)"""
        from difflib import SequenceMatcher
        return SequenceMatcher(None, term1.lower(), term2.lower()).ratio()
    
    def _calculate_keywords_similarity(self, extracted_keywords: List[str], schema_label: str) -> float:
        """추출된 키워드 리스트와 스키마 레이블 매칭"""
        if not extracted_keywords:
            return 0.0
        
        # 스키마 레이블에서 의미있는 부분 추출
        if '#' in schema_label:
            label_part = schema_label.split('#')[-1]
        else:
            label_part = schema_label
        
        # CamelCase를 단어로 분리
        import re
        label_words = set(re.findall(r'[A-Z][a-z]*|[a-z]+', label_part))
        label_words = {word.lower() for word in label_words}
        
        # 추출된 키워드와 매칭
        extracted_set = {kw.lower() for kw in extracted_keywords}
        intersection = extracted_set.intersection(label_words)
        
        return len(intersection) / len(extracted_set)
    
    def _calculate_keyword_similarity(self, user_term: str, schema_label: str) -> float:
        """키워드 매칭 점수 계산"""
        # 사용자 입력을 단어로 분리
        user_words = set(user_term.lower().split())
        
        # 스키마 레이블에서 의미있는 부분 추출 (URI의 마지막 부분)
        if '#' in schema_label:
            label_part = schema_label.split('#')[-1]
        else:
            label_part = schema_label
        
        # CamelCase를 단어로 분리 (예: FireDetector -> fire, detector)
        import re
        label_words = set(re.findall(r'[A-Z][a-z]*|[a-z]+', label_part))
        label_words = {word.lower() for word in label_words}
        
        # 교집합 비율 계산
        if not user_words:
            return 0.0
        
        intersection = user_words.intersection(label_words)
        return len(intersection) / len(user_words)
    
    def _calculate_semantic_similarity(self, user_term: str, schema_label: str) -> float:
        """시맨틱 임베딩 유사도 계산 - 실패 시 예외 발생"""
        try:
            # 임베딩 벡터 가져오기 (캐싱 활용)
            user_embedding = self._get_cached_embedding(user_term)
            label_embedding = self._get_cached_embedding(schema_label)
            
            # 코사인 유사도 계산
            similarity = cosine_similarity([user_embedding], [label_embedding])[0][0]
            return max(0.0, similarity)  # 음수 방지
            
        except Exception as e:
            raise RuntimeError(f"임베딩 유사도 계산 실패: {e}")
    
    def _get_cached_embedding(self, text: str) -> List[float]:
        """캐싱된 임베딩 벡터 반환 - 실패 시 예외 발생"""
        if text not in self.embedding_cache:
            self.embedding_cache[text] = self._get_embedding(text)
        return self.embedding_cache[text]
    
    def _get_embedding(self, text: str) -> List[float]:
        """Bedrock Titan V2 1024차원 임베딩 - 실패 시 예외 발생"""
        if not text or not text.strip():
            raise ValueError("빈 텍스트는 임베딩 불가")
        
        try:
            response = self.bedrock.invoke_model(
                modelId='amazon.titan-embed-text-v2:0',
                body=json.dumps({
                    'inputText': text.strip()[:50000],
                    'dimensions': 1024,  # 최고 정확도
                    'normalize': True
                })
            )
            
            result = json.loads(response['body'].read())
            embedding = result['embedding']
            
            if len(embedding) != 1024:
                raise ValueError(f"잘못된 차원: {len(embedding)}, 예상: 1024")
                
            return embedding
            
        except Exception as e:
            raise RuntimeError(f"❌ Titan V2 임베딩 실패: {e}")
