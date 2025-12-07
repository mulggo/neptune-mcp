#!/usr/bin/env python3
"""
Bedrock 디버깅 테스트
"""
import asyncio
import sys
import os
import boto3
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from schema_parser import SchemaParser, HybridMatcher
from mcp_client import NeptuneMCPClient

async def test_bedrock_debug():
    """Bedrock 디버깅"""
    print("🔍 Bedrock 디버깅 테스트")
    print("=" * 40)
    
    # 1. 스키마 정보 확인
    mcp_client = NeptuneMCPClient()
    schema_info = await mcp_client.get_graph_schema()
    parser = SchemaParser(schema_info, mcp_client)
    
    labels = parser.get_labels()
    print(f"라벨 수: {len(labels)}")
    print(f"첫 3개 라벨:")
    for i, label in enumerate(labels[:3], 1):
        print(f"  {i}. '{label}' (길이: {len(label)})")
    
    # 2. Bedrock 클라이언트 생성
    bedrock_client = boto3.client('bedrock-runtime', region_name='us-west-2')
    
    # 3. 직접 임베딩 테스트
    print(f"\n직접 임베딩 테스트:")
    try:
        matcher = HybridMatcher(parser, bedrock_client)
        
        # 간단한 텍스트로 임베딩 테스트
        test_embedding = matcher._get_embedding("fire")
        print(f"✅ 'fire' 임베딩 성공: {len(test_embedding)}차원")
        
        # 라벨로 임베딩 테스트
        first_label = labels[0]
        print(f"\n라벨 임베딩 테스트: '{first_label}'")
        label_embedding = matcher._get_embedding(first_label)
        print(f"✅ 라벨 임베딩 성공: {len(label_embedding)}차원")
        
        # 시맨틱 유사도 테스트
        print(f"\n시맨틱 유사도 테스트:")
        similarity = matcher._calculate_semantic_similarity("fire", first_label)
        print(f"✅ 유사도 계산 성공: {similarity:.3f}")
        
    except Exception as e:
        print(f"❌ 에러 발생: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_bedrock_debug())
