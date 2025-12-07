"""
간단한 사이드바 UI 컴포넌트
"""
import streamlit as st
import uuid

class SimpleSidebar:
    """간단한 사이드바 관리 클래스"""
    
    def __init__(self):
        pass
    
    def render_sidebar(self):
        """사이드바 전체 렌더링"""
        selected_agent, selected_kb_id = self._render_agent_selector()
        st.markdown("---")
        selected_kb_id = self._render_kb_selector()
        st.markdown("---")
        self._render_session_controls()
        
        return selected_agent, selected_kb_id
    
    def _render_agent_selector(self):
        """에이전트 선택"""
        st.markdown("### 🤖 에이전트 선택")
        
        agent_options = [
            "🔥 Plan-Execute Agent (스트리밍)"
        ]
        
        selected_agent = st.radio(
            "에이전트:",
            options=agent_options,
            index=0,
            key="agent_radio"
        )
        
        return "plan_execute", None  # 현재는 하나만 있음
    
    def _render_kb_selector(self):
        """Knowledge Base 선택"""
        st.markdown("### 🧠 Knowledge Base")
        
        kb_options = [
            "🔥 GraphRAG\n(claude+neptune)",
            "📚 GraphRAG\n(bda+neptune)"
        ]
        
        kb_ids = ["PWRU19RDNE", "CDPB5AI6BH"]
        
        # 현재 선택된 KB (세션 상태에서 가져오기)
        current_kb_id = st.session_state.get('selected_kb_id', 'PWRU19RDNE')
        try:
            current_kb_index = kb_ids.index(current_kb_id)
        except ValueError:
            current_kb_index = 0
        
        selected_kb = st.radio(
            "KB 선택:",
            options=kb_options,
            index=current_kb_index,
            key="kb_radio"
        )
        
        # KB ID 매핑
        kb_index = kb_options.index(selected_kb)
        selected_kb_id = kb_ids[kb_index]
        
        # 세션 상태 업데이트
        if st.session_state.get('selected_kb_id') != selected_kb_id:
            st.session_state.selected_kb_id = selected_kb_id
        
        return selected_kb_id
    
    def _render_session_controls(self):
        """세션 제어"""
        st.markdown("### 📋 세션")
        
        if st.button("🔄 새 세션", use_container_width=True):
            st.session_state.messages = []
            st.session_state.session_id = str(uuid.uuid4())
            st.rerun()