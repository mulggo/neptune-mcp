#!/usr/bin/env python3
"""
간단한 스트리밍 선박 소방 규정 챗봇
AgentManager 없이 직접 strands 사용
"""
import warnings
warnings.filterwarnings('ignore', message='.*Failed to detach context.*')

import streamlit as st
import uuid
import asyncio
import threading
import boto3
from agents.plan_execute_agent.streaming_agent_v2 import StreamingPlanExecuteAgent
from ui.sidebar_simple import SimpleSidebar

def get_s3_image(s3_uri):
    """S3에서 이미지 다운로드 (ReferenceDisplay 방식)"""
    if not s3_uri or not s3_uri.startswith('s3://'):
        return None
    
    try:
        s3_client = boto3.client('s3', region_name='us-west-2')
        parts = s3_uri[5:].split('/', 1)
        bucket = parts[0]
        key = parts[1] if len(parts) > 1 else ''
        
        response = s3_client.get_object(Bucket=bucket, Key=key)
        return response['Body'].read()
    except Exception as e:
        return None

# 페이지 설정
st.set_page_config(
    page_title="선박 규정 전문가 시스템",
    page_icon="🚢",
    layout="wide"
)

# 캐시 비활성화
if hasattr(st, 'cache_data'):
    st.cache_data.clear()
if hasattr(st, 'cache_resource'):
    st.cache_resource.clear()

# 세션 상태 초기화
def initialize_session():
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "selected_kb_id" not in st.session_state:
        st.session_state.selected_kb_id = 'PWRU19RDNE'  # 기본값

def async_to_sync_generator(async_gen):
    """user-webapp 방식 그대로 복사"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        while True:
            try:
                yield loop.run_until_complete(anext(async_gen))
            except StopAsyncIteration:
                break
    finally:
        loop.close()

def main():
    initialize_session()
    
    # 메인 제목
    st.title("🚢 선박 소방 규정 챗봇")
    st.markdown("선박 소방 시스템 및 SOLAS 규정에 대해 질문하세요")
    
    # 사이드바
    sidebar = SimpleSidebar()
    with st.sidebar:
        selected_agent, selected_kb_id = sidebar.render_sidebar()
    
    # 선택된 KB ID 사용
    current_kb_id = st.session_state.get('selected_kb_id', 'PWRU19RDNE')
    
    # 채팅 히스토리 표시
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant" and "references" in message:
                if message["references"]:
                    st.markdown("### 📚 참조 문서")
                    for i, ref in enumerate(message["references"][:3]):
                        with st.expander(f"📄 {ref['source_file']} (페이지 {ref['page_number']}) - 점수: {ref['score']:.3f}"):
                            # 이미지가 있으면 표시
                            if ref.get('image_uri'):
                                image_data = get_s3_image(ref['image_uri'])
                                if image_data:
                                    st.image(image_data, caption=f"{ref['source_file']} - 페이지 {ref['page_number']}")
                                else:
                                    st.warning("이미지를 로드할 수 없습니다.")
                            
                            # OCR 텍스트 표시
                            if ref.get('ocr_text'):
                                st.markdown("**OCR 텍스트:**")
                                st.markdown(ref['ocr_text'])
                            else:
                                st.markdown(ref["content"])
    
    # 사용자 입력 처리
    if prompt := st.chat_input("질문을 입력하세요..."):
        # 사용자 메시지 추가
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        # 사용자 메시지 표시
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # AI 응답 생성 (스트리밍)
        with st.chat_message("assistant"):
            try:
                # 에이전트 초기화 (선택된 KB 사용)
                agent = StreamingPlanExecuteAgent(kb_id=current_kb_id)
                
                # 스트리밍 실행
                stream_gen = agent.process_message_stream(prompt, st.session_state.session_id)
                final_content = st.write_stream(async_to_sync_generator(stream_gen))
                
                # 참조 정보 가져오기
                result = agent.get_last_result()
                references = result.get("references", [])
                
                # 참조 문서 표시
                if references:
                    st.markdown("### 📚 참조 문서")
                    for i, ref in enumerate(references[:3]):
                        with st.expander(f"📄 {ref['source_file']} (페이지 {ref['page_number']}) - 점수: {ref['score']:.3f}"):
                            # 이미지가 있으면 표시
                            if ref.get('image_uri'):
                                image_data = get_s3_image(ref['image_uri'])
                                if image_data:
                                    st.image(image_data, caption=f"{ref['source_file']} - 페이지 {ref['page_number']}")
                                else:
                                    st.warning("이미지를 로드할 수 없습니다.")
                            
                            # OCR 텍스트 표시
                            if ref.get('ocr_text'):
                                st.markdown("**OCR 텍스트:**")
                                st.markdown(ref['ocr_text'])
                            else:
                                st.markdown(ref["content"])
                
                # 세션에 저장
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": final_content,
                    "references": references
                })
                
            except Exception as e:
                st.error(f"오류: {str(e)}")
                st.session_state.messages.append({
                    "role": "assistant", 
                    "content": f"오류가 발생했습니다: {str(e)}"
                })

if __name__ == "__main__":
    main()