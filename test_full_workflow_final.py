"""
전체 워크플로우 테스트 - 쿼리 생성부터 실행까지
"""
import asyncio
import boto3
from mcp_client import NeptuneMCPClient
from schema_parser import SchemaParser, HybridMatcher
from agents.neptune_orchestrator import NeptuneMultiAgentOrchestrator

async def test_full_workflow():
    """전체 워크플로우 테스트"""
    
    # 클라이언트 초기화
    bedrock = boto3.client('bedrock-runtime', region_name='us-east-1')
    mcp_client = NeptuneMCPClient()
    
    # 스키마 파서 및 HybridMatcher 초기화
    schema_parser = SchemaParser(mcp_client)
    hybrid_matcher = HybridMatcher(schema_parser, bedrock)
    
    # Neptune 오케스트레이터 초기화
    orchestrator = NeptuneMultiAgentOrchestrator(
        schema_parser=schema_parser,
        hybrid_matcher=hybrid_matcher, 
        bedrock_client=bedrock,
        mcp_manager=mcp_client
    )
    
    # 테스트 질문
    question = "화재 알람 시 몇 분 내에 대응해야 하나요?"
    
    print(f"🔥 전체 워크플로우 테스트")
    print(f"질문: {question}")
    print("=" * 80)
    
    try:
        # 전체 Multi-Agent 워크플로우 실행
        result = await orchestrator.process_question(question)
        
        print(f"\n📋 최종 결과:")
        print(f"  - 원본 질문: {result.get('original_question')}")
        print(f"  - 영어 번역: {result.get('english_question')}")
        
        print(f"\n🧠 스키마 분석 결과:")
        schema_result = result.get('schema_result', {})
        print(f"  - 성공: {schema_result.get('success')}")
        
        print(f"\n🔍 쿼리 생성 결과:")
        query_result = result.get('query_result', {})
        print(f"  - 성공: {query_result.get('success')}")
        print(f"  - 추출된 키워드: {query_result.get('extracted_keywords')}")
        print(f"  - 매칭된 레이블: {query_result.get('matched_labels')}")
        print(f"  - 생성된 쿼리: {query_result.get('query')}")
        print(f"  - 설명: {query_result.get('explanation')}")
        
        print(f"\n⚡ 쿼리 실행 결과:")
        execution_result = result.get('execution_result', {})
        print(f"  - 성공: {execution_result.get('success')}")
        print(f"  - 결과: {execution_result.get('result')}")
        print(f"  - 최종 응답: {execution_result.get('final_response')}")
        
        print(f"\n🎯 전체 결과:")
        final_result = result.get('final_result')
        print(f"  - {final_result}")
        
        print(f"\n🔄 재시도 여부: {result.get('retry_performed', False)}")
        
        return result
        
    except Exception as e:
        print(f"❌ 전체 워크플로우 실패: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    asyncio.run(test_full_workflow())
