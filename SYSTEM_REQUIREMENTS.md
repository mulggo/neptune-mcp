# 시스템 요구사항 및 유지사항

## 🔒 반드시 유지되어야 하는 기존 시스템

### 1. 아키텍처 구조
- **멀티 에이전트 시스템**: `core/agent_manager.py` 기반
- **설정 파일 기반 관리**: `config/agents.yaml`
- **UI 컴포넌트 분리**: `ui/` 디렉토리 구조
- **모듈화된 에이전트**: `agents/` 디렉토리 구조

### 2. 기존 에이전트 호환성
- **Plan-Execute Agent**: `agents/plan_execute_agent/agent.py` (기존 동기 버전)
- **AgentManager 라우팅**: `route_message()` 메서드
- **에이전트 동적 로딩**: `_load_agent_instance()` 메커니즘
- **설정 기반 에이전트 활성화/비활성화**

### 3. 핵심 기능들
- **Knowledge Base 검색**: `_execute_neptune_search()`
- **Cohere Reranking**: `_cohere_rerank()`
- **참조 문서 표시**: `ui/reference_display.py`
- **지식 그래프 시각화**: FSS 온톨로지, GraphRAG
- **프롬프트 시스템**: `prompts/` 디렉토리 (YAML 기반) - **현재 누락**

### 4. UI/UX 요소
- **Streamlit 기반 웹 인터페이스**
- **사이드바**: 에이전트 선택, KB 선택, 지식 그래프 토글
- **채팅 인터페이스**: 메시지 히스토리, 사용자 입력
- **참조 문서 섹션**: OCR 텍스트, 이미지, 점수 표시

### 5. 설정 및 환경
- **환경변수**: `.env` 파일 기반
- **AWS 서비스**: Bedrock, Knowledge Base, Neptune
- **가상환경**: `venv/` 디렉토리

### 6. AWS 리소스
- **Bedrock Agent**: `WT3ZJ25XCL` (Alias: `3RWZZLJDY1`)
- **Knowledge Base**: `CDPB5AI6BH` (기본), `PWRU19RDNE` (대체)
- **Neptune Analytics**: 
  - BDA Graph: `g-goxs5d7fi3`
  - Claude Graph: `g-ryb6suoa69`
- **Bedrock Models**:
  - Claude 3.5 Sonnet: `anthropic.claude-3-5-sonnet-20240620-v1:0`
  - Cohere Rerank: `cohere.rerank-v3-5:0`
- **Region**: `us-west-2` (Bedrock), `ap-northeast-2` (Neptune)

---

## 🎯 새로 추가되어야 하는 기능

### 1. 스트리밍 기능
- **3단계 실시간 스트리밍**:
  - 📋 1단계: 문서 분석 및 검색 계획 수립
  - 🔍 2단계: Knowledge Base 검색 (진행상황 표시)
  - 🤖 3단계: 최종 답변 생성 (타이핑 효과)

### 2. 스트리밍 에이전트
- **StreamingPlanExecuteAgent**: 기존 에이전트와 병행 운영
- **비동기 스트리밍**: `process_message_stream()` 메서드
- **strands 라이브러리 활용**: Agent, BedrockModel

### 3. 스트리밍 라우팅
- **AgentManager 확장**: `route_message_stream()` 메서드 추가
- **폴백 메커니즘**: 스트리밍 실패 시 기존 동기 방식으로 전환
- **에러 처리**: 네트워크 오류, 타임아웃 처리

### 4. UI 스트리밍 연동
- **Streamlit 스트리밍**: `st.write_stream()` 활용
- **비동기-동기 변환**: Thread-safe 방식
- **실시간 진행상황 표시**

### 5. 프롬프트 시스템 구축
- **prompts/ 디렉토리 생성**: user-webapp에서 복사
- **YAML 기반 프롬프트**: 선박 소방 규정 전용
- **PromptLoader 클래스**: 프롬프트 로딩 시스템

---

## ⚠️ 제약사항 및 고려사항

### 1. 기술 제약사항
- **strands 라이브러리 필수 사용**
- **기존 시스템과 100% 호환성 유지**
- **AWS IAM 역할 기반 자격증명**

### 2. 호환성 요구사항
- **기존 동기 방식 완전 보존**
- **설정 파일 구조 유지**
- **UI 컴포넌트 재사용**
- **에이전트 선택 기능 유지**

### 3. 성능 고려사항
- **스트리밍 중단 시 복구 가능**
- **메모리 효율적인 청크 처리**
- **Event loop 충돌 방지**

---

## 🔧 현재 상태 및 이슈

### ✅ 완료된 부분
- strands 패키지 설치 및 import 확인
- 기본 스트리밍 에이전트 구조 구현
- AgentManager 스트리밍 라우팅 추가
- UI 스트리밍 연동 기본 구조

### ❌ 해결해야 할 이슈
- **strands BedrockModel AWS 자격증명 문제**
  - EC2 IAM 역할을 strands가 인식하지 못함
  - boto3는 정상 작동하지만 strands만 실패
  - "The security token included in the request is invalid" 에러
  - **반드시 strands로 해결해야 함** (다른 방법 불허)

---

## 📋 다음 단계

1. **strands 자격증명 문제 해결** (필수 - strands 사용 의무)
2. **strands 기반 스트리밍 워크플로우 구현**
3. **기존 시스템과의 통합 테스트**
4. **에러 처리 및 폴백 메커니즘 완성**
5. **최종 사용자 테스트 및 검증**