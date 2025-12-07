# 🚢 선박 소방 규정 챗봇 (GraphRAG + 스트리밍)

AWS Bedrock과 Neptune을 활용한 선박 소방 시스템 및 SOLAS 규정 전문 챗봇입니다.

## ✨ 주요 기능

### 🔥 3단계 실시간 스트리밍
- **1단계**: 📋 문서 분석 및 검색 계획 수립
- **2단계**: 🔍 Knowledge Base 검색 (진행상황 표시)
- **3단계**: 🤖 최종 답변 생성 (타이핑 효과)

### 🧠 GraphRAG 아키텍처
- **Knowledge Base**: AWS Bedrock Knowledge Base (벡터 검색)
- **Reranking**: Cohere Rerank v3.5 (관련성 재정렬)
- **LLM**: Claude 3.5 Sonnet (답변 생성)
- **Graph DB**: Neptune Analytics (지식 그래프)

### 🎯 멀티 에이전트 시스템
- Plan-Execute Agent (스트리밍 지원)
- 확장 가능한 에이전트 아키텍처
- 설정 파일 기반 에이전트 관리

## 🚀 빠른 시작

### 1. 환경 설정
```bash
# 의존성 설치
pip install -r requirements.txt

# 환경변수 설정
cp .env.example .env
# .env 파일에서 AWS 자격증명 설정
```

### 2. 실행
```bash
streamlit run app.py
```

## 📁 프로젝트 구조

```
shi-graphrag-chatbot/
├── agents/                    # 에이전트 모듈
│   └── plan_execute_agent/
│       ├── agent.py          # 기존 동기 버전
│       └── streaming_agent.py # 새로운 스트리밍 버전
├── config/
│   └── agents.yaml           # 에이전트 설정
├── core/
│   └── agent_manager.py      # 에이전트 관리자
├── ui/                       # UI 컴포넌트
│   ├── chat_interface.py
│   ├── reference_display.py
│   └── sidebar.py
└── app.py                    # 메인 애플리케이션
```

## 🔧 기술 스택

### AWS 서비스
- **Bedrock**: Claude 3.5 Sonnet, Cohere Rerank
- **Knowledge Base**: 문서 임베딩 및 벡터 검색
- **Neptune**: 지식 그래프 저장소

### Python 라이브러리
- **Streamlit**: 웹 UI 프레임워크
- **strands**: 스트리밍 에이전트 프레임워크
- **boto3**: AWS SDK
- **asyncio**: 비동기 처리

## ⚙️ 설정

### agents.yaml 설정 예시
```yaml
agents:
  plan_execute:
    display_name: "Plan-Execute Agent (스트리밍)"
    streaming_enabled: true
    streaming_config:
      chunk_size: 50
      timeout: 30
      fallback_to_sync: true
    bedrock_model_id: "anthropic.claude-3-5-sonnet-20240620-v1:0"
```

## 🎮 사용법

1. **질문 입력**: 선박 소방 규정 관련 질문 입력
2. **실시간 추론**: 3단계 추론 과정을 실시간으로 확인
3. **참조 문서**: 답변 근거가 된 문서들을 하단에서 확인
4. **지식 그래프**: 사이드바에서 FSS 온톨로지 시각화

## 🔄 스트리밍 워크플로우

```mermaid
graph TD
    A[사용자 질문] --> B[1단계: 계획 수립]
    B --> C[2단계: KB 검색]
    C --> D[3단계: 답변 생성]
    D --> E[참조 문서 표시]
    
    B -.-> F[실시간 스트리밍]
    C -.-> F
    D -.-> F
```

## 🛠️ 개발자 가이드

### 새로운 에이전트 추가
1. `agents/` 디렉토리에 새 모듈 생성
2. `config/agents.yaml`에 설정 추가
3. 스트리밍 지원 시 `process_message_stream()` 메서드 구현

### 스트리밍 에이전트 개발
```python
async def process_message_stream(self, message: str, session_id: str):
    """스트리밍 메서드 구현"""
    yield "### 1단계: 처리 시작\n\n"
    # 처리 로직...
    async for chunk in self._stream_process():
        yield chunk
```

## 🧪 테스트

```bash
# 기본 테스트
python test_simple.py

# 스트리밍 테스트
python test_streaming.py

# 실시간 모니터링
python live_test_monitor.py
```

## 📊 성능 최적화

- **비동기 처리**: asyncio 기반 스트리밍
- **Thread-safe**: 멀티스레드 환경 지원
- **폴백 메커니즘**: 스트리밍 실패 시 동기 방식으로 자동 전환
- **캐싱**: Streamlit 캐시를 활용한 성능 향상

## 🔍 모니터링

- 실시간 스트리밍 상태 모니터링
- 에러 처리 및 복구 메커니즘
- 성능 메트릭 수집

## 📝 라이센스

이 프로젝트는 MIT 라이센스 하에 배포됩니다.

## 🤝 기여하기

1. Fork the Project
2. Create your Feature Branch
3. Commit your Changes
4. Push to the Branch
5. Open a Pull Request

---

**개발 완료일**: 2024-12-03  
**주요 기능**: 3단계 실시간 스트리밍, GraphRAG, 멀티 에이전트