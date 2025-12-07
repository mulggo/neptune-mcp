"""
Neptune에서 "2 min" 데이터 직접 검색
"""
import asyncio
from mcp_client import NeptuneMCPClient

async def find_2min_data():
    """Neptune에서 2 min 데이터 찾기"""
    
    mcp_client = NeptuneMCPClient()
    
    queries = [
        # 1. 전체 검색 - fire와 min 포함
        '''
        MATCH (n) 
        WHERE exists(n.`<http://www.w3.org/2000/01/rdf-schema#comment>`) 
        AND n.`<http://www.w3.org/2000/01/rdf-schema#comment>` CONTAINS "fire" 
        AND n.`<http://www.w3.org/2000/01/rdf-schema#comment>` CONTAINS "min"
        RETURN labels(n), n.`<http://www.w3.org/2000/01/rdf-schema#comment>` LIMIT 5
        ''',
        
        # 2. ApplicationRule에서 검색
        '''
        MATCH (n:ApplicationRule) 
        WHERE exists(n.`<http://www.w3.org/2000/01/rdf-schema#comment>`) 
        AND n.`<http://www.w3.org/2000/01/rdf-schema#comment>` CONTAINS "fire"
        RETURN n.`<http://www.w3.org/2000/01/rdf-schema#comment>` LIMIT 5
        ''',
        
        # 3. "2 min" 직접 검색
        '''
        MATCH (n) 
        WHERE exists(n.`<http://www.w3.org/2000/01/rdf-schema#comment>`) 
        AND n.`<http://www.w3.org/2000/01/rdf-schema#comment>` CONTAINS "2 min"
        RETURN labels(n), n.`<http://www.w3.org/2000/01/rdf-schema#comment>` LIMIT 5
        '''
    ]
    
    for i, query in enumerate(queries, 1):
        print(f"\n🔍 쿼리 {i}:")
        print(query.strip())
        print("-" * 50)
        
        try:
            result = await mcp_client.run_opencypher_query(query.strip())
            print(f"✅ 결과: {result}")
        except Exception as e:
            print(f"❌ 실패: {e}")

if __name__ == "__main__":
    asyncio.run(find_2min_data())
