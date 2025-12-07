"""
확장 가능한 멀티 에이전트 Streamlit 애플리케이션
새로운 아키텍처로 리팩토링된 메인 앱
"""
import warnings

# OpenTelemetry context 경고 무시 (기능은 정상 작동함)
warnings.filterwarnings('ignore', message='.*Failed to detach context.*')

import streamlit as st
import uuid
import asyncio
import threading
import traceback
import logging
from core.agent_manager import AgentManager
from ui.agent_selector import AgentSelector
from ui.chat_interface import ChatInterface
from ui.reference_display import ReferenceDisplay
from ui.sidebar import Sidebar

# 간단한 로깅 설정
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

# 파일 핸들러 추가
file_handler = logging.FileHandler('chat.log')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(logging.Formatter('%(message)s'))
logger.addHandler(file_handler)

# 페이지 설정
st.set_page_config(
    page_title="선박 규정 전문가 시스템",
    page_icon="🚢",
    layout="wide"
)

# 전역 매니저 초기화 (캐시 비활성화)
def get_agent_manager():
    return AgentManager(debug=True)

def get_ui_components(_agent_manager):
    return {
        'agent_selector': AgentSelector(_agent_manager),
        'chat_interface': ChatInterface(_agent_manager),
        'reference_display': ReferenceDisplay(),
        'sidebar': Sidebar(_agent_manager)
    }

# 세션 상태 초기화
def initialize_session():
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "selected_agent" not in st.session_state:
        st.session_state.selected_agent = 'plan_execute'  # Plan-Execute Agent를 기본값으로
    if "selected_kb_id" not in st.session_state:
        st.session_state.selected_kb_id = 'CDPB5AI6BH'  # 기본 KB
    if "previous_agent" not in st.session_state:
        st.session_state.previous_agent = None
    if "previous_kb_id" not in st.session_state:
        st.session_state.previous_kb_id = None

def main():
    initialize_session()
    
    # 매니저 및 UI 컴포넌트 초기화
    agent_manager = get_agent_manager()
    ui_components = get_ui_components(agent_manager)
    
    # 메인 제목
    st.title("🚢 선박 소방 규정 챗봇")
    st.markdown("선박 소방 시스템 및 SOLAS 규정에 대해 질문하세요")
    
    # 데이터 스키마 안내서 표시
    if st.session_state.get('show_data_schema', False):
        st.markdown("---")
        st.markdown("### 📊 데이터 구조 안내서")
        
        try:
            from data_structure_guide import schema_explorer
            schema_explorer.render_schema_explorer()
        except Exception as e:
            st.error(f"데이터 스키마 로드 실패: {e}")
    
    # 지식 그래프 표시
    elif st.session_state.get('show_knowledge_graph', False):
        selected_graph_type = st.session_state.get('selected_graph_type', '🕸️ GraphRAG')
        
        st.markdown("---")
        st.markdown(f"### {selected_graph_type}")
        
        # 그래프 타입별 설명 추가
        if selected_graph_type == "FSS 문서 GraphDB":
            st.markdown("""
            **Neptune SPARQL 기반 FSS 온톨로지 시각화**
            
            FSS(Fire Safety Systems) 규정의 구조화된 온톨로지를 보여주는 지식 그래프입니다.
            SPARQL 쿼리를 통해 실시간으로 데이터를 조회하여 시각화합니다.
            
            - 🔥 **FSS 챕터**: 17개 챕터별 구조화
            - 📋 **총 클래스**: 42개 온톨로지 클래스
            - 🏗️ **총 인스턴스**: 186개 구체적 인스턴스
            - ➡️ **방향성**: 화살표로 관계 방향 표시
            """)
        elif selected_graph_type == "📊 데이터 스키마 탐색기":
            st.markdown("""
            **Knowledge Base 및 Neptune DB 스키마 분석**
            
            이 도구는 시스템에서 사용하는 모든 데이터 소스의 내부 구조와 스키마를 탐색할 수 있게 해줍니다.
            개발자와 데이터 분석가를 위한 기술적 세부사항을 제공합니다.
            
            - 📚 **Knowledge Base**: 임베딩 벡터, 메타데이터 구조
            - 🕸️ **Neptune Analytics**: 그래프 스키마, 노드/엣지 타입
            - 🔗 **Neptune SPARQL**: RDF 온톨로지, 클래스 계층구조
            - 📋 **데이터 샘플**: 실제 데이터 구조 예시
            """)
        
        with st.spinner(f"{selected_graph_type}를 로드하고 있습니다..."):
            try:
                import streamlit.components.v1 as components
                
                if selected_graph_type == "📚 GraphRAG\n(bda+neptune)":
                    from knowledge_graph_bda import create_neptune_graph_bda
                    
                    # BDA Neptune Analytics 그래프
                    net = create_neptune_graph_bda()
                    html_string = net.generate_html()
                    components.html(html_string, height=900)
                    
                elif selected_graph_type == "⚡ GraphRAG\n(claude+neptune)":
                    from knowledge_graph_claude import create_neptune_graph_claude
                    
                    # Claude Neptune Analytics 그래프
                    net = create_neptune_graph_claude()
                    html_string = net.generate_html()
                    components.html(html_string, height=900)
                    
                elif selected_graph_type == "🔥 FSS GraphDB":
                    from fss_full_graph import get_full_ontology, create_full_graph
                    
                    # FSS 온톨로지 데이터 가져오기
                    data = get_full_ontology()
                    
                    if data and data['results']['bindings']:
                        st.success(f"✅ {len(data['results']['bindings'])}개 트리플 로드 완료")
                        
                        # FSS 그래프 생성
                        net, node_count, edge_count = create_full_graph(data)
                        st.info(f"📊 노드: {node_count}개, 엣지: {edge_count}개")
                        
                        # HTML 생성 및 표시 (GraphRAG와 동일한 방식)
                        html_string = net.generate_html()
                        components.html(html_string, height=900)  # 더 큰 높이
                    else:
                        st.error("❌ FSS 데이터를 가져올 수 없습니다.")
                        st.info("Neptune SPARQL 엔드포인트 연결을 확인해주세요.")
                

                
                # 닫기 버튼
                col1, col2, col3 = st.columns([1, 1, 1])
                with col2:
                    if st.button("❌ 지식 그래프 닫기", use_container_width=True):
                        st.session_state.show_knowledge_graph = False
                        st.session_state.selected_graph_type = None
                        st.rerun()
                        
            except Exception as e:
                st.error(f"지식 그래프 로드 실패: {e}")
                st.info("Neptune 연결을 확인해주세요.")
                if st.button("❌ 닫기"):
                    st.session_state.show_knowledge_graph = False
                    st.session_state.selected_graph_type = None
                    st.rerun()
    
    # 채팅 인터페이스 (지식 그래프나 데이터 스키마가 표시되지 않을 때만)
    else:
        # 사이드바에서 선택된 에이전트 사용 (기본값: firefighting)
        selected_agent = st.session_state.get('selected_agent', 'firefighting')
        selected_kb_id = st.session_state.get('selected_kb_id')
        
        # 에이전트나 KB 변경 감지 및 채팅 초기화
        if (st.session_state.previous_agent != selected_agent or 
            st.session_state.previous_kb_id != selected_kb_id):
            st.session_state.messages = []
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.previous_agent = selected_agent
            st.session_state.previous_kb_id = selected_kb_id
            st.rerun()
        
        # 채팅 인터페이스
        ui_components['chat_interface'].render_chat_history()
        
        # 사용자 입력 처리
        if prompt := st.chat_input("질문을 입력하세요..."):
            # 사용자 질문 로깅
            logger.info(f"\n👤 USER: {prompt}")
            logger.info(f"🤖 AGENT: {selected_agent}")
            
            # 사용자 메시지 추가
            st.session_state.messages.append({
                "role": "user", 
                "content": prompt,
                "agent": selected_agent
            })
            
            # 채팅 메시지 표시
            with st.chat_message("user"):
                st.markdown(prompt)
            
            # AI 응답 생성 (스트리밍)
            with st.chat_message("assistant"):
                # 에이전트 정보 표시
                agent_config = next((a for a in agent_manager.get_available_agents() if a.name == selected_agent), None)
                if agent_config:
                    icon = agent_config.ui_config.get('icon', '🤖') if agent_config.ui_config else '🤖'
                    st.caption(f"{icon} {agent_config.display_name} 사용 중")
                
                # 스트리밍 응답 생성
                
                class AsyncioThread(threading.Thread):
                    def __init__(self):
                        super().__init__(daemon=True)
                        self.loop = asyncio.new_event_loop()
                    
                    def run(self):
                        asyncio.set_event_loop(self.loop)
                        self.loop.run_forever()
                
                def get_worker_thread():
                    thread = AsyncioThread()
                    thread.start()
                    return thread
                
                def async_to_sync_generator(async_gen):
                    try:
                        worker = get_worker_thread()
                        
                        while True:
                            try:
                                future = asyncio.run_coroutine_threadsafe(
                                    anext(async_gen), 
                                    worker.loop
                                )
                                result = future.result(timeout=30)
                                yield result
                            except StopAsyncIteration:
                                break
                            except asyncio.CancelledError:
                                st.error("스트리밍이 취소되었습니다")
                                break
                            except TimeoutError:
                                st.error("작업 시간 초과 (30초)")
                                break
                            except Exception as e:
                                st.error(f"스트리밍 오류: {str(e)}")
                                yield f"오류: {str(e)}"
                                break
                    except Exception as e:
                        st.error(f"시스템 오류: {str(e)}")
                        yield f"시스템 오류: {str(e)}"
                
                # 스트리밍 실행
                logger.info("🔄 스트리밍 시작...")
                stream_gen = agent_manager.route_message_stream(
                    selected_agent, 
                    prompt, 
                    st.session_state.session_id,
                    kb_id=selected_kb_id
                )
                
                try:
                    final_content = st.write_stream(async_to_sync_generator(stream_gen))
                    logger.info(f"✅ 응답 완료 ({len(final_content) if final_content else 0}자)")
                    logger.info(f"📝 AI 응답: {final_content}")
                except Exception as e:
                    logger.error(f"❌ 스트리밍 오류: {str(e)}")
                    st.error(f"스트리밍 실행 오류: {str(e)}")
                    final_content = "스트리밍 중 오류가 발생했습니다. 기존 동기 방식으로 재시도합니다."
                    
                    # 폴백: 기존 동기 방식 사용
                    logger.info("🔄 폴백 모드...")
                    try:
                        result = agent_manager.route_message(
                            selected_agent, 
                            prompt, 
                            st.session_state.session_id,
                            kb_id=selected_kb_id
                        )
                        final_content = result.get('content', '동기 방식도 실패했습니다.')
                        logger.info(f"✅ 폴백 성공")
                        logger.info(f"📝 폴백 응답: {final_content}")
                        st.write(final_content)
                    except Exception as fallback_error:
                        logger.error(f"❌ 폴백 오류: {str(fallback_error)}")
                        st.error(f"폴백 실행 오류: {str(fallback_error)}")
                        final_content = "모든 방식이 실패했습니다."
                
                # 스트리밍 완료 후 참조 정보 가져오기
                agent = agent_manager.get_agent(selected_agent)
                if hasattr(agent, 'get_last_result'):
                    result = agent.get_last_result()
                    references = result.get("references", [])
                    
                    if references:
                        ui_components['reference_display'].render_references(references)
                    
                    # 세션에 저장
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": final_content,
                        "references": references,
                        "agent": selected_agent
                    })
                else:
                    # 폴백: 기존 방식
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": final_content,
                        "references": [],
                        "agent": selected_agent
                    })

    
    # 사이드바
    with st.sidebar:
        ui_components['sidebar'].render_sidebar()
        
        # 캐시 클리어 버튼
        st.markdown("---")
        if st.button("🗑️ 캐시 클리어", help="에이전트 캐시를 클리어합니다"):
            clear_all_caches()
            st.success("캐시가 클리어되었습니다!")
            st.rerun()

if __name__ == "__main__":
    main()