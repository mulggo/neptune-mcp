"""
QueryGenerationAgent - 쿼리 생성 에이전트
"""
import json
import yaml
from jinja2 import Template
from typing import Dict, List
from .base_react_agent import BaseReActAgent

class QueryGenerationAgent(BaseReActAgent):
    """4단계: 쿼리 생성 에이전트"""
    
    def __init__(self, bedrock_client, schema_parser, hybrid_matcher):
        super().__init__("QueryGenerationAgent")
        self.bedrock = bedrock_client
        self.schema_parser = schema_parser
        self.hybrid_matcher = hybrid_matcher
        self._load_prompt_template()
    
    def _load_prompt_template(self):
        """YAML 프롬프트 템플릿 로드"""
        with open('prompts/query_generation.yaml', 'r', encoding='utf-8') as f:
            self.prompt_config = yaml.safe_load(f)
    
    async def think(self, context: Dict) -> str:
        question = context['question']
        return f"단계별 처리: 의도분석+키워드추출 → 시맨틱매칭 → 쿼리생성: {question[:50]}..."
    
    async def act(self, thought: str, context: Dict) -> Dict:
        question = context['question']
        
        # 1단계: 키워드 추출
        keywords = await self._extract_keywords(question)
        
        # 2단계: HybridMatcher 시맨틱 매칭
        matches = self.hybrid_matcher.find_best_matches_with_keywords(
            keywords, top_k=5, include_unlabeled=True
        )
        matched_labels = [match[0] for match in matches]
        
        # 3단계: 쿼리 생성
        query_result = await self._generate_query(question, keywords, matched_labels)
        
        return {
            "success": True,
            "query": query_result.get("query", "MATCH (n) RETURN count(n)"),
            "explanation": query_result.get("explanation", "단계별 처리 완료"),
            "thought": thought,
            "extracted_keywords": keywords,
            "matched_labels": matched_labels
        }
    
    async def observe(self, action_result: Dict) -> Dict:
        """액션 결과 관찰"""
        if action_result.get("success"):
            query = action_result.get("query", "")
            return {
                "continue": False,
                "decision": "continue",
                "message": f"단계별 쿼리 생성 완료: {query[:100]}..."
            }
        else:
            return {
                "continue": False,
                "decision": "continue", 
                "message": "쿼리 생성 실패, 기본 쿼리 사용"
            }
    
    async def _extract_keywords(self, question: str) -> List[str]:
        """1단계: 키워드 추출"""
        prompt = self._build_step1_prompt(question)
        
        try:
            response = await self._call_bedrock(prompt)
            parsed = json.loads(response)
            return parsed.get("keywords", ["fire", "safety"])
        except Exception as e:
            print(f"키워드 추출 실패: {e}")
            return ["fire", "safety", "regulation"]
    
    async def _generate_query(self, question: str, keywords: List[str], matched_labels: List[str]) -> Dict:
        """3단계: 쿼리 생성"""
        prompt = self._build_step2_prompt(question, keywords, matched_labels)
        
        try:
            response = await self._call_bedrock(prompt)
            return json.loads(response)
        except Exception as e:
            print(f"쿼리 생성 실패: {e}")
            return {
                "query": "MATCH (n) RETURN count(n)",
                "explanation": f"쿼리 생성 실패: {e}"
            }
    
    def _build_step1_prompt(self, question: str) -> str:
        """1단계 프롬프트 생성"""
        template = Template(self.prompt_config['step1_keyword_extraction'])
        user_message = template.render(
            question=question,
            suggested_labels=self.schema_parser.get_labels()[:5],
            all_labels=self.schema_parser.get_labels(),
            relationships=self.schema_parser.get_relationships()
        )
        
        return f"{self.prompt_config['system_message']}\n\n{user_message}"
    
    def _build_step2_prompt(self, question: str, keywords: List[str], matched_labels: List[str]) -> str:
        """2단계 프롬프트 생성"""
        template = Template(self.prompt_config['step2_query_generation'])
        user_message = template.render(
            question=question,
            keywords=keywords,
            matched_labels=matched_labels,
            relationships=self.schema_parser.get_relationships()
        )
        
        return f"{self.prompt_config['system_message']}\n\n{user_message}"
    
    async def _call_bedrock(self, prompt: str) -> str:
        """Bedrock 호출"""
        try:
            response = self.bedrock.invoke_model(
                modelId="anthropic.claude-3-5-sonnet-20240620-v1:0",
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 800,
                    "messages": [{"role": "user", "content": prompt}]
                })
            )
            
            result = json.loads(response['body'].read())
            return result['content'][0]['text']
            
        except Exception as e:
            print(f"LLM 호출 오류: {e}")
            return '{"keywords": ["fire", "safety"]}' if "keywords" in prompt else '{"query": "MATCH (n) RETURN count(n)", "explanation": "기본 쿼리"}'
