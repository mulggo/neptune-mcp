#!/usr/bin/env python3
"""
Streamlit 실시간 테스트 앱
"""
import streamlit as st
import asyncio
import time
from datetime import datetime
from agents.plan_execute_agent.streaming_agent import StreamingPlanExecuteAgent
from core.agent_manager import AgentManager

st.set_page_config(
    page_title="🔴 실시간 스트리밍 테스트",
    page_icon="🔴",
    layout="wide"
)

st.title("🔴 실시간 스트리밍 테스트")
st.markdown("**3단계 스트리밍 과정을 실시간으로 모니터링합니다**")

# 사이드바에 로그 표시
with st.sidebar:
    st.header("📋 실시간 로그")
    log_container = st.empty()

# 메인 영역
col1, col2 = st.columns([2, 1])

with col1:
    st.header("💬 스트리밍 결과")
    
    # 질문 입력
    if "test_question" not in st.session_state:
        st.session_state.test_question = "선박 소방 시스템에 대해 알려주세요"
    
    question = st.text_input("테스트 질문:", value=st.session_state.test_question)
    
    if st.button("🚀 스트리밍 테스트 시작", type="primary"):
        if question:
            # 로그 초기화
            if "logs" not in st.session_state:
                st.session_state.logs = []
            
            st.session_state.logs = [f"[{datetime.now().strftime('%H:%M:%S')}] 테스트 시작: {question}"]
            
            # 에이전트 매니저 초기화
            agent_manager = AgentManager()
            
            # 스트리밍 실행
            with st.chat_message("assistant"):
                st.caption("🤖 StreamingPlanExecuteAgent 사용 중")
                
                # 실시간 로그 업데이트 함수
                def update_log(message, level="INFO"):
                    timestamp = datetime.now().strftime("%H:%M:%S")
                    log_entry = f"[{timestamp}] {level}: {message}"
                    st.session_state.logs.append(log_entry)
                    
                    # 사이드바 로그 업데이트
                    with log_container.container():
                        for log in st.session_state.logs[-10:]:  # 최근 10개만 표시
                            if "ERROR" in log:
                                st.error(log)
                            elif "STEP" in log:
                                st.success(log)
                            elif "SEARCH" in log or "RERANK" in log:
                                st.info(log)
                            else:
                                st.text(log)
                
                # 비동기-동기 변환
                def async_to_sync_generator(async_gen):
                    import asyncio
                    if "event_loop" not in st.session_state:
                        st.session_state.event_loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(st.session_state.event_loop)
                    
                    loop = st.session_state.event_loop
                    step_count = 0
                    
                    try:
                        while True:
                            try:
                                chunk = loop.run_until_complete(anext(async_gen))
                                
                                # 단계 감지 및 로깅
                                if "### 📋 1단계:" in chunk:
                                    step_count += 1
                                    update_log("1단계 시작: 문서 분석 및 검색 계획 수립", "STEP")
                                elif "### 🔍 2단계:" in chunk:
                                    step_count += 1
                                    update_log("2단계 시작: Knowledge Base 검색", "STEP")
                                elif "### 🤖 3단계:" in chunk:
                                    step_count += 1
                                    update_log("3단계 시작: 최종 답변 생성", "STEP")
                                
                                # 검색 진행상황 로깅
                                if "검색 중..." in chunk:
                                    update_log("Neptune 검색 시작", "SEARCH")
                                elif "Cohere Reranking 실행 중..." in chunk:
                                    update_log("Cohere Reranking 시작", "RERANK")
                                
                                yield chunk
                                
                            except StopAsyncIteration:
                                update_log(f"스트리밍 완료 (총 {step_count}단계)", "END")
                                break
                    except Exception as e:
                        update_log(f"오류: {str(e)}", "ERROR")
                        yield f"오류: {str(e)}"
                
                # 스트리밍 실행
                stream_gen = agent_manager.route_message_stream(
                    "plan_execute", 
                    question, 
                    "streamlit_test"
                )
                
                final_content = st.write_stream(async_to_sync_generator(stream_gen))
                
                # 참조 문서 표시
                agent = agent_manager.get_agent("plan_execute")
                if hasattr(agent, 'get_last_result'):
                    result = agent.get_last_result()
                    references = result.get("references", [])
                    
                    if references:
                        st.markdown("---")
                        st.markdown("### 📚 참조 문서")
                        
                        for i, ref in enumerate(references[:3]):
                            with st.expander(f"📄 참조 {i+1}: {ref.get('source', 'Unknown')}"):
                                st.write(f"**점수**: {ref.get('score', 'N/A')}")
                                st.write(f"**내용**: {ref.get('content', '')[:200]}...")
                        
                        update_log(f"참조 문서 {len(references)}개 표시 완료", "REFS")

with col2:
    st.header("📊 테스트 상태")
    
    if "logs" in st.session_state and st.session_state.logs:
        st.metric("총 로그 수", len(st.session_state.logs))
        
        # 단계별 진행상황
        step_logs = [log for log in st.session_state.logs if "STEP" in log]
        st.metric("완료된 단계", f"{len(step_logs)}/3")
        
        # 최근 로그
        st.markdown("**최근 활동:**")
        for log in st.session_state.logs[-5:]:
            st.text(log.split("] ", 1)[-1])  # 타임스탬프 제거
    
    # 로그 다운로드
    if st.button("📥 로그 다운로드"):
        if "logs" in st.session_state:
            log_content = "\n".join(st.session_state.logs)
            st.download_button(
                "💾 streaming_test.log",
                log_content,
                file_name=f"streaming_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log",
                mime="text/plain"
            )

# 자동 새로고침 (선택사항)
if st.checkbox("🔄 자동 새로고침 (5초)"):
    time.sleep(5)
    st.rerun()