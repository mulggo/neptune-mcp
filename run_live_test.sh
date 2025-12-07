#!/bin/bash
# 실시간 스트리밍 테스트 실행 스크립트

echo "🔴 실시간 스트리밍 테스트 시작"
echo "================================"

# venv 활성화
source venv/bin/activate

# Python 환경 확인
echo "✅ Python 환경: $(which python)"
echo "✅ 현재 디렉토리: $(pwd)"

# 로그 파일 초기화
echo "📝 로그 파일 초기화..."
echo "=== 스트리밍 테스트 로그 시작: $(date) ===" > streaming_test.log

echo ""
echo "🚀 실시간 모니터링 시작"
echo "================================"
echo "💡 다른 터미널에서 다음 명령어로 실시간 로그 확인:"
echo "   tail -f /home/ec2-user/workshops/shi-graphrag-chatbot/streaming_test.log"
echo ""

# 실시간 테스트 실행
python live_test_monitor.py