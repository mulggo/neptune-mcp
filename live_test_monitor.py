#!/usr/bin/env python3
"""
실시간 스트리밍 테스트 모니터
"""
import asyncio
import time
from datetime import datetime
from agents.plan_execute_agent.streaming_agent import StreamingPlanExecuteAgent

class LiveTestMonitor:
    def __init__(self):
        self.log_file = "streaming_test.log"
        self.agent = StreamingPlanExecuteAgent()
    
    def log(self, message, level="INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        log_entry = f"[{timestamp}] {level}: {message}"
        print(log_entry)
        
        # 파일에도 저장
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(log_entry + "\n")
    
    async def test_streaming_with_logs(self, question):
        self.log("=== 스트리밍 테스트 시작 ===", "START")
        self.log(f"질문: {question}")
        
        step_count = 0
        chunk_count = 0
        
        try:
            async for chunk in self.agent.process_message_stream(question, "live_test"):
                chunk_count += 1
                
                # 단계 감지
                if "### 📋 1단계:" in chunk:
                    step_count += 1
                    self.log("1단계 시작: 문서 분석 및 검색 계획 수립", "STEP")
                elif "### 🔍 2단계:" in chunk:
                    step_count += 1
                    self.log("2단계 시작: Knowledge Base 검색", "STEP")
                elif "### 🤖 3단계:" in chunk:
                    step_count += 1
                    self.log("3단계 시작: 최종 답변 생성", "STEP")
                
                # 검색 진행상황 감지
                if "검색 중..." in chunk:
                    self.log("Neptune 검색 시작", "SEARCH")
                elif "완료!" in chunk and "문서 발견" in chunk:
                    self.log(f"Neptune 검색 완료: {chunk.strip()}", "SEARCH")
                elif "Cohere Reranking 실행 중..." in chunk:
                    self.log("Cohere Reranking 시작", "RERANK")
                elif "완료!" in chunk and "문서 선별" in chunk:
                    self.log(f"Cohere Reranking 완료: {chunk.strip()}", "RERANK")
                
                # 청크 길이 로깅 (긴 청크만)
                if len(chunk) > 50:
                    self.log(f"청크 #{chunk_count}: {len(chunk)}자", "CHUNK")
                
                # 실시간 출력 (짧은 청크만)
                if len(chunk) < 100:
                    print(chunk, end="", flush=True)
        
        except Exception as e:
            self.log(f"오류 발생: {str(e)}", "ERROR")
        
        # 최종 결과
        result = self.agent.get_last_result()
        references = result.get("references", [])
        
        self.log(f"=== 테스트 완료 ===", "END")
        self.log(f"총 단계: {step_count}/3")
        self.log(f"총 청크: {chunk_count}개")
        self.log(f"참조 문서: {len(references)}개")
        
        if references:
            for i, ref in enumerate(references[:3]):
                score = ref.get('score', 'N/A')
                self.log(f"참조 {i+1}: {ref.get('source', 'Unknown')} (점수: {score})")

async def main():
    monitor = LiveTestMonitor()
    
    # 로그 파일 초기화
    with open(monitor.log_file, "w", encoding="utf-8") as f:
        f.write(f"=== 스트리밍 테스트 로그 시작: {datetime.now()} ===\n")
    
    print("🔴 실시간 스트리밍 테스트 시작")
    print(f"📝 로그 파일: {monitor.log_file}")
    print("=" * 60)
    
    # 테스트 실행
    await monitor.test_streaming_with_logs("선박 소방 시스템에 대해 알려주세요")
    
    print("\n" + "=" * 60)
    print(f"📋 상세 로그는 {monitor.log_file} 파일에서 확인하세요")

if __name__ == "__main__":
    asyncio.run(main())