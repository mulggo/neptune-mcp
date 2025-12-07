"""
Neptune MCP 클라이언트 통신 모듈
"""
import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import json


class NeptuneMCPClient:
    def __init__(self):
        self.server_params = StdioServerParameters(
            command='uvx',
            args=['awslabs.amazon-neptune-mcp-server@latest'],
            env={
                'NEPTUNE_ENDPOINT': 'neptune-graph://g-l2f02pvwp2',
                'AWS_REGION': 'us-west-2',
                'AWS_PROFILE': 'default'
            }
        )
    
    async def get_graph_status(self):
        """Neptune 그래프 상태 확인"""
        try:
            async with stdio_client(self.server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool('get_graph_status', {})
                    return result.content[0].text
        except Exception as e:
            print(f"상태 확인 실패: {e}")
            return None
    
    async def get_graph_schema(self):
        """Neptune 그래프 스키마 조회"""
        try:
            async with stdio_client(self.server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool('get_graph_schema', {})
                    return result.content[0].text
        except Exception as e:
            print(f"스키마 조회 실패: {e}")
            return None
    
    async def run_opencypher_query(self, query):
        """openCypher 쿼리 실행"""
        try:
            async with stdio_client(self.server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool('run_opencypher_query', {'query': query})
                    return result.content[0].text
        except Exception as e:
            print(f"쿼리 실행 실패: {e}")
            return None


class NeptuneMCPManager:
    """세션 시작 시 상태 체크 및 오류 발생 시 재진단 로직"""
    
    def __init__(self):
        self.client = NeptuneMCPClient()
        self.is_connected = False
        self.schema_cache = None
    
    async def initialize_session(self):
        """세션 시작 시 상태 체크"""
        print("🔄 Neptune MCP 세션 초기화 중...")
        
        # 1. Neptune 상태 확인
        status = await self.client.get_graph_status()
        if status != "Available":
            print(f"❌ Neptune 상태 불량: {status}")
            return False
        
        print("✅ Neptune 상태: Available")
        
        # 2. 스키마 정보 캐싱
        self.schema_cache = await self.client.get_graph_schema()
        if not self.schema_cache:
            print("❌ 스키마 조회 실패")
            return False
        
        print("✅ 스키마 정보 로드 완료")
        self.is_connected = True
        return True
    
    async def diagnose_on_error(self):
        """오류 발생 시 Neptune 상태 재확인"""
        print("🔍 오류 진단 중...")
        
        status = await self.client.get_graph_status()
        if status != "Available":
            print(f"❌ Neptune 연결 문제 발견: {status}")
            return False
        
        print("✅ Neptune 상태 정상 - 쿼리 문제로 판단")
        return True
    
    async def execute_query_with_diagnosis(self, query):
        """쿼리 실행 및 오류 시 진단"""
        result = await self.client.run_opencypher_query(query)
        
        if result is None:
            # 오류 발생 시 진단
            if await self.diagnose_on_error():
                print("쿼리 재검토 필요")
            else:
                print("Neptune 연결 문제")
        
        return result
    
    async def get_cached_schema(self):
        """캐시된 스키마 반환"""
        return self.schema_cache


# 테스트 함수
async def test_mcp_client():
    """MCP 클라이언트 테스트"""
    manager = NeptuneMCPManager()
    
    # 세션 초기화
    if await manager.initialize_session():
        print("\n🎉 MCP 클라이언트 모듈 테스트 성공!")
        
        # 간단한 쿼리 테스트
        result = await manager.execute_query_with_diagnosis(
            'MATCH (n) RETURN count(n) as total_nodes'
        )
        print(f"테스트 쿼리 결과: {result}")


if __name__ == "__main__":
    asyncio.run(test_mcp_client())
