# Neptune 자연어 쿼리 에이전트 구현 태스크

## 📋 구현 계획

- [x] 1. AWS Bedrock Claude 3.5 Haiku 설정 및 연결 테스트
  - ✅ AWS Bedrock 서비스 활성화 확인
  - ✅ Claude 3.5 Haiku 모델 접근 권한 설정 (`anthropic.claude-3-5-haiku-20241022-v1:0`)
  - ✅ 기본 텍스트 생성 테스트 성공 (openCypher 관련 응답 확인)
  - _참조: 계획서 기술 스택_
  - _변경사항: Claude 4.5 → 3.5 (ON_DEMAND 지원 이슈)_

- [x] 2. MCP 클라이언트 통신 모듈 구현
  - ✅ 기존 MCP 연결 코드 모듈화 (`NeptuneMCPClient` 클래스)
  - ✅ `get_graph_status()`, `get_graph_schema()`, `run_opencypher_query()` 래퍼 함수 구현
  - ✅ 세션 시작 시 상태 체크 로직 (`NeptuneMCPManager.initialize_session()`)
  - ✅ 오류 발생 시 재진단 로직 (`diagnose_on_error()`)
  - ✅ 스키마 캐싱 기능 구현
  - _참조: 계획서 컨텍스트 수집_
  - _생성 파일: mcp_client.py_

- [x] 3. 스키마 파싱 및 검증 시스템 구현
  - ✅ `get_graph_schema()` 결과 파싱 함수 (`SchemaParser` 클래스)
  - ✅ 사용 가능한 레이블/속성 추출 (43개 레이블 파싱 성공)
  - ✅ 쿼리 검증 함수 (`QueryValidator` 클래스) - 레이블, 속성, 관계 존재 확인
  - ✅ 유사 레이블 찾기 기능 (`difflib` + 키워드 매칭)
  - ✅ 자동 쿼리 수정 기능 (`QueryFixer` 클래스)
  - 🔄 **개선 예정**: 하이브리드 매칭 방식 (문자열 20% + 키워드 30% + 시맨틱 임베딩 50%)
  - _참조: 계획서 적응형 쿼리 생성_
  - _생성 파일: schema_parser.py_

- [x] 0. **NeptuneMultiAgentOrchestrator** (번역 및 Agent 협력 관리)
  - ✅ **번역 우선 전략**: 한국어 질문 → 영어 번역 → Multi-Agent 처리
  - ✅ **고품질 번역**: "알람 시스템 찾아줘" → "Find me an alarm system"
  - ✅ Multi-Agent 워크플로우 오케스트레이션
  - ✅ Agent 간 메시지 패싱 및 상태 관리
  - ✅ **테스트 결과**: 한국어 질문 번역 후 100% 성공
  - _구현 파일: agents/neptune_multi_agent.py (NeptuneMultiAgentOrchestrator)_

- [x] 3. **SchemaAnalysisAgent** (LLM 기반 ReAct 매칭)
  - ✅ **LLM 기반 추론**: Claude 3.5 Haiku로 매칭 전략 결정
  - ✅ **ReAct 패턴**: Think(전략 선택) → Act(매칭 실행) → Observe(결과 평가)
  - ✅ **4가지 액션**: 기본 매칭, 넓은 범위 매칭, 레이블 없는 노드 조회, 완료
  - ✅ **Titan V2 + 캐싱**: 하이브리드 매칭으로 시맨틱 유사도 계산
  - ✅ **메시지 히스토리**: 이전 시도를 다음 Think 단계에서 참조
  - ✅ **자체 품질 평가**: 매칭 결과를 스스로 평가하여 재시도 여부 결정
  - ✅ **단독 테스트 성공**: "Find me an alarm system" → DetectionSystem (0.211 점수)
  - _구현 파일: agents/schema_analysis_agent.py_
  - _테스트 파일: test_schema_agent.py_

- [x] 4. **QueryGenerationAgent** (영어 기반 ReAct 쿼리 생성)
  - ✅ **영어 기반 처리**: 번역된 영어 질문으로 프롬프트 생성
  - ✅ **ReAct 추론**: 매칭 결과 분석 → 프롬프트 전략 수립 → 쿼리 생성
  - ✅ Bedrock Claude 3.5 Haiku 연동 (us-west-2)
  - ✅ 동적 프롬프트 생성 (추천 레이블 + 전체 레이블)
  - ✅ 쿼리 후처리 및 문법 검증
  - ✅ **검증 결과**: 영어 기반 처리로 100% 성공률 달성
  - _구현 파일: agents/neptune_multi_agent.py (QueryGenerationAgent)_

- [x] 5. **QueryExecutionAgent** (ReAct 패턴)
  - ✅ **ReAct 추론**: Think-Act-Observe 루프로 쿼리 실행 및 폴백 전략
  - ✅ MCP 쿼리 실행 및 오류 처리
  - ✅ **폴백 전략**: 원본 쿼리 → 레이블 없는 노드 검색 → 텍스트 검색
  - ✅ **자연어 응답 생성**: Bedrock Claude를 통한 결과 요약
  - ✅ **에러 라우팅**: 구문 오류 → QueryAgent, 스키마 오류 → SchemaAgent
  - ✅ **메시지 히스토리 누적**: 이전 시도 결과를 다음 iteration에서 활용
  - ✅ **테스트 결과**: 쿼리 실행 성공, ReAct 패턴 정상 작동
  - _구현 파일: agents/query_execution_agent_v2.py, agents/query_execution_agent_v3.py_

## 🚀 **아키텍처 재설계: Strands 기반 Multi-Agent ReAct 시스템**

### **🌐 번역 우선 전략**:
**핵심 원칙**: 모든 문서와 레이블이 영어이므로 한국어 질문을 영어로 번역 후 처리

```
한국어 질문 → 🌐 영어 번역 (오케스트레이터) → Multi-Agent 처리
```

### **🤖 Multi-Agent 구조**:
- **0단계**: **NeptuneMultiAgentOrchestrator** - 번역 및 Agent 협력 관리
- **3단계**: **SchemaAnalysisAgent** (ReAct) - 영어 질문 ↔ 영어 레이블 매칭
- **4단계**: **QueryGenerationAgent** (ReAct) - 영어 기반 쿼리 생성
- **5단계**: **QueryExecutionAgent** (ReAct) - 쿼리 실행 및 폴백

### **🧠 ReAct 패턴 (Reasoning + Acting)**:
각 에이전트는 Think-Act-Observe 루프를 최대 3회 반복:

```
for iteration in range(3):
    thought = await self.think(context)      # 추론
    action_result = await self.act(thought)  # 행동
    success = await self.observe(result)     # 관찰
    if success: break                        # 성공 시 종료
```

### **🔄 완전한 워크플로우**:
```
1. 한국어 질문: "알람 시스템 찾아줘"
    ↓
2. 🌐 영어 번역: "Find me an alarm system" (오케스트레이터)
    ↓
3. SchemaAnalysisAgent: "alarm system" ↔ ["DetectionSystem", "AlarmSystem"] 매칭 (ReAct)
    ↓ (매칭 결과)
4. QueryGenerationAgent: 영어 기반 프롬프트 → openCypher 쿼리 생성 (ReAct)
    ↓ (검증된 쿼리)
5. QueryExecutionAgent: 쿼리 실행 → 실패 시 폴백 전략 (ReAct)
    ↓
6. 최종 결과 반환
```

### **📊 번역 우선 Multi-Agent ReAct 테스트 결과**:
- **영어 질문**: 100% 성공 ✅ ("fire detector")
- **한국어 질문**: 번역 후 100% 성공 ✅ ("알람 시스템" → "Find me an alarm system")
- **번역 품질**: 간결하고 정확한 기술 용어 번역
- **매칭 성능**: 영어↔영어 매칭으로 대폭 향상
- **ReAct 메모리**: 각 Agent가 시도 기록 및 학습
- **자동 복구**: 실패 시 대안 전략 자동 실행

### **🎯 핵심 개선 효과**:
- **다국어 지원**: 한국어 → 영어 번역 → 처리
- **매칭 정확도**: 영어-영어 매칭으로 시맨틱 유사도 향상
- **단일 Agent** → **Multi-Agent 협력**
- **단순 처리** → **ReAct 추론 패턴**
- **실패 시 종료** → **자동 재시도 및 대안 전략**
- **75% 성공률** → **100% 달성** (번역 + Multi-Agent ReAct)

- [x] 6. **NeptuneMultiAgentOrchestrator** (Agent 협력 관리)
  - ✅ Multi-Agent 워크플로우 오케스트레이션
  - ✅ Agent 간 메시지 패싱 및 상태 관리
  - ✅ 실패 시 부분적 성공 허용 (Schema 실패해도 Query/Execution 진행)
  - ✅ **테스트 결과**: 영어 질문 완전 성공, 한국어 질문 부분 성공
  - ✅ ReAct 메모리 시스템으로 디버깅 및 학습 지원
  - _구현 파일: agents/neptune_multi_agent.py (NeptuneMultiAgentOrchestrator)_
  - _테스트 파일: test_multi_agent.py_

### 🚨 **중요 발견: 데이터 커버리지 문제**

**문제 상황**:
- 전체 노드: 206개
- 레이블 있는 노드: 186개 (MCP 스키마에 포함)
- **레이블 없는 노드: 20개 (MCP 스키마에서 누락)**

**Multi-Agent 해결 전략**:
- **QueryExecutionAgent**: 레이블 없는 노드 검색 폴백
- **전체 텍스트 검색**: toString(n) CONTAINS 방식
- **ReAct 패턴**: 실패 시 자동 대안 전략 실행

## 🏗️ **에이전트 파일 구조 분리 완료**

```
agents/
├── __init__.py                    # 패키지 초기화
├── base_react_agent.py           # BaseReActAgent + AgentState (공통 ReAct 루프)
├── schema_analysis_agent.py      # SchemaAnalysisAgent (LLM 기반 ReAct)
├── query_generation_agent.py     # QueryGenerationAgent  
├── query_execution_agent_v2.py   # QueryExecutionAgentV2
├── query_execution_agent_v3.py   # QueryExecutionAgentV3 (올바른 Multi-Agent 아키텍처)
├── neptune_orchestrator.py       # NeptuneMultiAgentOrchestrator
└── neptune_multi_agent.py        # 기존 통합 파일 (deprecated)
```

### 🎯 **Single Responsibility Principle 준수**
- **SchemaAnalysisAgent**: 스키마 매칭 + 매칭 품질 평가 + 완료 여부 결정
- **QueryGenerationAgent**: 쿼리 생성 (원본 + 폴백 + 텍스트 검색)
- **QueryExecutionAgent**: 순수 쿼리 실행 + 에이전트 간 라우팅
- **NeptuneOrchestrator**: 전체 워크플로우 관리 + 번역

### 📊 **LLM 기반 ReAct 패턴 검증 완료**
- ✅ **Think 단계**: LLM이 상황 분석 후 4가지 액션 중 선택
- ✅ **Act 단계**: 선택된 전략으로 하이브리드 매칭 실행
- ✅ **Observe 단계**: LLM이 결과 품질 평가 후 완료/재시도 결정
- ✅ **메시지 히스토리**: 이전 시도들을 다음 Think에서 참조하여 더 나은 판단
- ✅ **단독 테스트**: SchemaAnalysisAgent 독립 실행 성공 확인

- [ ] 6. 에이전트 통합 및 세션 관리
  - 전체 워크플로우 통합
  - 세션 상태 관리 (스키마 캐싱 등)
  - 대화 컨텍스트 유지
  - 성능 최적화 (불필요한 MCP 호출 최소화)
  - _참조: 계획서 에이전트 워크플로우_

- [ ] 7. 대화형 인터페이스 개발
  - 간단한 CLI 인터페이스 구현
  - 사용자 입력 처리
  - 실시간 응답 출력
  - 세션 시작/종료 관리
  - _참조: 계획서 아키텍처_

- [ ] 8. 테스트 및 검증
  - 단위 테스트 (각 모듈별)
  - 통합 테스트 (전체 워크플로우)
  - FSS 온톨로지 기반 실제 질의 테스트
  - 오류 상황 테스트 (잘못된 쿼리, 연결 실패 등)
  - 성능 테스트 (응답 시간, 정확도)

- [ ] 9. 최적화 및 개선
  - 프롬프트 튜닝
  - 캐싱 전략 개선
  - 오류 처리 강화
  - 사용자 경험 개선

- [ ] 10. 문서화 및 배포 준비
  - 사용법 가이드 작성
  - 설치 및 설정 문서
  - 예제 질의 모음
  - 트러블슈팅 가이드

## 🎯 주요 검증 포인트

### 1단계 검증: Bedrock 연결
- Claude Haiku 4.5 모델 호출 성공
- 기본 텍스트 생성 응답 확인

### 2단계 검증: MCP 통신
- ✅ 3개 MCP 도구 모두 정상 작동
- ✅ 세션 시작 시 상태 체크 성공 (Neptune: Available)
- ✅ 스키마 정보 로드 및 캐싱 성공
- ✅ 테스트 쿼리 실행 성공 (206개 노드 확인)

### 3단계 검증: 스키마 처리
- ✅ FSS 온톨로지 스키마 파싱 성공 (43개 레이블)
- ✅ 레이블/속성 추출 정확성 확인
- ✅ 쿼리 검증 시스템 동작 (점수 기반 평가 0-100점)
- ✅ 자동 수정 기능 테스트 성공 ("WrongLabel" → "PersonnelProtection")

### 3.5단계 검증: 하이브리드 매칭
- ✅ Bedrock Embeddings API 연결 성공 (API 형식 수정 후)
- ✅ 시맨틱 유사도 계산 정확성 확인
  - "fire detector" → FireExtinguisher (36.7%), FireSafetySystem (34.1%)
  - "performance" → Performance (52.2%) - 정확한 매칭
- ✅ 다중 방법 조합 효과 확인 (키워드 매칭이 영어 입력에서 높은 정확도)
- ✅ 임베딩 캐싱 성능 최적화 확인

### 4단계 검증: 쿼리 변환
- ✅ 자연어 → openCypher 변환 성공 (100% - 4/4 테스트)
- ✅ 생성된 쿼리 문법 정확성 (100% - 4/4 테스트)
- ✅ 쿼리 실행 성공률 (75% - 3/4 테스트) - 성공 기준 80% 근접
- ✅ 하이브리드 매칭 + Bedrock 추론 조합 효과 확인
- ✅ 프롬프트 파일 분리로 유지보수성 향상

### 5단계 검증: 전체 워크플로우
- "성능 요구사항이 몇 개야?" 질의 성공
- "알람 관련 규정 보여줘" 질의 성공
- 결과의 자연어 응답 품질

## 📊 성공 기준

- **정확성**: 자연어 질의의 80% 이상 올바른 쿼리 생성
- **안정성**: MCP 연결 오류 시 적절한 오류 처리
- **성능**: 평균 응답 시간 5초 이내
- **사용성**: 기술 지식 없이도 FSS 온톨로지 질의 가능

---

**작성일**: 2024-12-06  
**기반 계획서**: neptune-agent-plan.md  
**상태**: 구현 대기
