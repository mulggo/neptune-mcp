# 간단한 스트리밍 구현 Task

## 🎯 목표
기존 plan_execute 에이전트를 strands로 스트리밍 응답하게 만들기

---

## Task 1: strands 자격증명 해결
- [ ] user-webapp 방식 그대로 복사 (region_name="ap-northeast-2")
- [ ] 작동하면 us-west-2로 변경 시도
- [ ] Perplexity에 자격증명 해결 방법 문의

## Task 2: 간단한 스트리밍 에이전트 구현
- [ ] 기존 plan_execute 로직 유지
- [ ] strands Agent로 스트리밍 응답 생성
- [ ] 3단계 헤더만 추가

## Task 3: app.py 연동
- [ ] st.write_stream() 연동
- [ ] async_to_sync_generator (user-webapp 방식)
- [ ] 기존 참조 문서 표시 유지

## Task 4: 테스트
- [ ] 스트리밍 동작 확인
- [ ] 기존 기능 정상 작동 확인

**예상 시간**: 2-3시간