"""
수정된 쿼리 생성 에이전트 테스트 - 화재 알람 대응 시간 질문
"""
import asyncio
import boto3
from mcp_client import NeptuneMCPClient
from schema_parser import SchemaParser, HybridMatcher
from agents.query_generation_agent import QueryGenerationAgent

async def test_fire_alarm_question():
    """화재 알람 대응 시간 질문 테스트"""
    
    # 클라이언트 초기화
    bedrock = boto3.client('bedrock-runtime', region_name='us-east-1')
    mcp_client = NeptuneMCPClient()
    
    # 스키마 파서 및 HybridMatcher 초기화
    schema_parser = SchemaParser(mcp_client)
    hybrid_matcher = HybridMatcher(schema_parser, bedrock)
    
    # 쿼리 생성 에이전트 초기화
    query_agent = QueryGenerationAgent(bedrock, schema_parser, hybrid_matcher)
    
    # 테스트 질문
    question = "화재 알람 시 몇 분 내에 대응해야 하나요?"
    
    print(f"🔥 테스트 질문: {question}")
    print("=" * 60)
    
    try:
        # 쿼리 생성 에이전트 실행
        context = {"question": question}
        
        # Think 단계
        thought = await query_agent.think(context)
        print(f"💭 Think: {thought}")
        
        # Act 단계 (단계별 처리)
        result = await query_agent.act(thought, context)
        print(f"🎯 Act 결과:")
        print(f"  - 성공: {result.get('success')}")
        print(f"  - 추출된 키워드: {result.get('extracted_keywords')}")
        print(f"  - 매칭된 레이블: {result.get('matched_labels')}")
        print(f"  - 생성된 쿼리: {result.get('query')}")
        print(f"  - 설명: {result.get('explanation')}")
        
        # Observe 단계
        observation = await query_agent.observe(result)
        print(f"👁️ Observe: {observation.get('message')}")
        
        return result
        
    except Exception as e:
        print(f"❌ 테스트 실패: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    asyncio.run(test_fire_alarm_question())
