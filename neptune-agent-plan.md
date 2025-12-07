# Neptune 자연어 쿼리 에이전트 계획서

## 📋 프로젝트 개요

**목표:** 자연어로 Neptune FSS 온톨로지에 질의할 수 있는 에이전트 개발

**배경:** 
- 기존 계획: Kiro MCP 클라이언트 사용
- 문제점: MCP 서버는 자연어 변환 기능 없음 (연결 프로토콜 역할만)
- 해결책: 자연어 변환 기능을 포함한 독립 에이전트 개발

## 🎯 에이전트 역할 정의

### 1. 컨텍스트 수집
- MCP `get_graph_schema()` 호출로 FSS 온톨로지 구조 파악
- 사용 가능한 노드 레이블, 속성, 관계 타입 수집
- **MCP `get_graph_status()` 활용:**
  - **세션 시작 시**: Neptune 연결 상태 확인 및 가용성 검증
  - **문제 발생 시**: 쿼리 실패 시 Neptune 상태 재확인으로 원인 진단

### 2. 스키마 기반 자연어 이해
- 사용자 자연어 + 실시간 스키마 정보 결합
- 정확한 레이블명으로 openCypher 쿼리 생성
- 예: "성능" → `<http://www.semanticweb.org/fss#Performance>` 매핑

### 3. 적응형 쿼리 생성
- **스키마 변경 적응**: 매번 쿼리 생성 전에 MCP `get_graph_schema()` 호출
- **존재하지 않는 레이블/속성 사전 검증**: 스키마 파싱 방식으로 로컬 검증
- **오류 방지를 위한 쿼리 검증**: 실행 전 다단계 검증

#### 구체적 구현 방법:

**스키마 기반 검증 (옵션 2 - 추천)**
```python
# 1. 스키마 정보 수집 및 파싱
schema = mcp_client.get_graph_schema()
available_labels = parse_labels_from_schema(schema)
available_properties = parse_properties_from_schema(schema)

# 2. 로컬에서 검증 (MCP 호출 없이)
if target_label in available_labels:
    # 존재함 - 쿼리 사용
else:
    # 유사한 것 찾기
    from difflib import get_close_matches
    similar = get_close_matches("FireDetector", available_labels, n=3)
    # 대안 레이블로 쿼리 수정
```

#### 쿼리 검증 단계:

**1. 스키마 기반 사전 검증**
- **레이블 존재 확인**: 생성된 쿼리의 레이블이 `get_graph_schema()` 결과에 있는지 확인
- **속성 존재 확인**: 사용된 속성명이 해당 노드 타입에 실제 존재하는지 확인
- **관계 유효성**: 노드 간 관계가 스키마에 정의된 패턴과 일치하는지 확인

**2. 구문 검증**
- **openCypher 문법**: 기본적인 MATCH, WHERE, RETURN 구문 검증
- **괄호/따옴표**: 문법 오류 사전 체크

**3. 실행 전 테스트 쿼리**
- **LIMIT 1 테스트**: 실제 쿼리 실행 전 `LIMIT 1` 추가해서 문법 오류 확인
- **COUNT 쿼리**: 결과가 예상 범위 내인지 확인

**4. MCP 오류 처리**
- **ValidationException 캐치**: MCP에서 오류 반환 시 쿼리 수정 시도
- **재시도 로직**: 실패한 쿼리를 단순화해서 재실행

**검증 흐름:**
```
쿼리 생성 → 스키마 검증 → 구문 검증 → 테스트 실행 → 본 실행
     ↓ 실패 시
쿼리 수정 → 재검증 → 재실행
```

**장점:**
- MCP 호출 횟수 최소화
- 빠른 검증 속도
- 오프라인 처리 가능

### 4. MCP 통신 및 결과 처리
- 생성된 쿼리를 MCP `run_opencypher_query()` 실행
- 결과를 자연어로 변환하여 응답

## 🏗️ 에이전트 아키텍처

```
사용자 자연어 → 에이전트 → MCP 서버 → Neptune
                ↓
사용자 자연어 ← 에이전트 ← MCP 서버 ← Neptune
```

### 에이전트 워크플로우:
```
세션 시작 → get_graph_status() → get_graph_schema() → 사용자 대화
                ↓ 실패 시                              ↓ 쿼리 실패 시
            연결 오류 알림                        get_graph_status() 재확인
```

### 검증 흐름:
```
쿼리 생성 → 스키마 검증 → 구문 검증 → 테스트 실행 → 본 실행
     ↓ 실패 시
쿼리 수정 → 재검증 → 재실행
```

## 🤖 프롬프트 설계

### 기본 프롬프트 구성:

**1. 역할 정의**
```
당신은 Neptune FSS 온톨로지 전문 쿼리 에이전트입니다.
사용자의 자연어 질문을 정확한 openCypher 쿼리로 변환합니다.
```

**2. 스키마 컨텍스트 (동적 삽입)**
```
현재 그래프 스키마:
{실시간 get_graph_schema() 결과}

사용 가능한 노드 레이블:
- <http://www.semanticweb.org/fss#Performance>
- <http://www.semanticweb.org/fss#Regulation>
- ...

사용 가능한 속성:
- <http://www.w3.org/2000/01/rdf-schema#comment>
- <http://www.semanticweb.org/fss#hasDuration>
- ...
```

**3. 쿼리 생성 규칙**
```
규칙:
1. 반드시 스키마에 존재하는 레이블만 사용
2. URI 형태의 레이블은 정확한 형식으로 사용
3. 존재하지 않는 레이블 발견 시 유사한 것으로 대체
4. 결과는 JSON 형태로 반환되도록 구성
```

**4. 예시 (Few-shot)**
```
예시:
Q: "성능 요구사항이 몇 개야?"
A: MATCH (n) WHERE "<http://www.semanticweb.org/fss#Performance>" IN labels(n) RETURN count(n) as performance_count

Q: "알람 관련 요구사항 보여줘"
A: MATCH (n) WHERE "<http://www.semanticweb.org/fss#Performance>" IN labels(n) AND n.`<http://www.w3.org/2000/01/rdf-schema#comment>` CONTAINS "alarm" RETURN n LIMIT 5
```

## 🛠️ 기술 스택

### 필요 구성요소:
- **LLM API**: AWS Bedrock Claude 3.5 Haiku (자연어 이해 및 쿼리 생성)
- **MCP 클라이언트**: Neptune MCP 서버와 통신
- **FSS 온톨로지 스키마**: 실시간 스키마 정보 활용
- **대화형 인터페이스**: 사용자와의 자연어 대화

### 핵심 변화:
- **정적 쿼리 변환** → **동적 스키마 기반 변환**
- **고정된 레이블 사용** → **실시간 스키마 조회 후 매핑**
- **단순 번역** → **컨텍스트 인식 쿼리 생성**

## 📝 다음 단계

1. [x] AWS Bedrock Claude 3.5 Haiku 설정 및 연결 테스트
2. [x] MCP 클라이언트 통신 모듈 구현
3. [x] 스키마 파싱 및 검증 시스템 구현
4. [x] 하이브리드 매칭 시스템 구현 (개선)
5. [ ] 에이전트 기본 구조 설계
6. [ ] 자연어-쿼리 변환 로직 개발 (Bedrock 연동)
7. [ ] 쿼리 검증 시스템 구현
8. [ ] 대화형 인터페이스 개발
9. [ ] 테스트 및 최적화

---

**작성일**: 2024-12-06  
**상태**: 계획 수립 완료
