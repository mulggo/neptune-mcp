# Neptune Export 가이드

## 개요
Neptune 클러스터에서 Neptune Analytics로 데이터 이전하기

**소스:** `shi-neptune-2.cluster-ct0is2emg3pe.us-west-2.neptune.amazonaws.com` (RDF)
**타겟:** `s3://shi-neptune-2-analytics/resource/`

## 1. 준비사항

### JDK 8 설치 확인
```bash
java -version
```

### neptune-export.jar 다운로드
```bash
wget https://s3.amazonaws.com/aws-neptune-customer-samples/neptune-export/bin/neptune-export.jar
```

### 환경변수 설정
```bash
export SERVICE_REGION=us-west-2
```

## 2. 실행 명령어

```bash
java -jar neptune-export.jar nesvc \
  --root-path /tmp/neptune-export \
  --json '{
    "command": "export-rdf",
    "outputS3Path": "s3://shi-neptune-2-analytics/resource/",
    "params": {
      "endpoint": "shi-neptune-2.cluster-ct0is2emg3pe.us-west-2.neptune.amazonaws.com",
      "format": "ntriples",
      "cloneCluster": true
    }
  }'
```

## 3. 필요한 권한

### IAM 권한
- **S3 권한:**
  - `s3:PutObject`
  - `s3:PutObjectTagging`
  - `s3:GetObject`

- **클론 생성 권한:**
  - `rds:AddTagsToResource`
  - `rds:DescribeDBClusters`
  - `rds:DescribeDBInstances`
  - `rds:ListTagsForResource`
  - `rds:RestoreDBClusterToPointInTime`
  - `rds:CreateDBInstance`
  - `rds:DeleteDBInstance`
  - `rds:DeleteDBCluster`

### 네트워크 접근
- Neptune VPC 내 EC2에서 실행 또는 VPC 피어링 설정
- Neptune 보안 그룹에서 접근 허용

## 4. 예상 결과

```
s3://shi-neptune-2-analytics/resource/
├── statements/      # N-Triples RDF 데이터 파일들
├── config.json      # 그래프 스키마 정보
└── lastEventId.json # Neptune 스트림 정보
```

## 5. Neptune Analytics 임포트

내보내기 완료 후 Neptune Analytics에서 임포트:

```bash
aws neptune-analytics create-graph-using-import-task \
  --source "s3://shi-neptune-2-analytics/resource/" \
  --format NTRIPLES \
  --graph-name "shi-analytics-graph" \
  --role-arn "arn:aws:iam::ACCOUNT:role/NeptuneAnalyticsRole"
```

## 6. 트러블슈팅

### 일반적인 오류
- **VPC 접근 오류:** EC2가 Neptune VPC에 있는지 확인
- **권한 오류:** IAM 역할에 필요한 권한이 있는지 확인
- **S3 오류:** 버킷이 같은 리전에 있는지 확인

### 로그 확인
```bash
# CloudWatch Logs에서 상세 로그 확인
aws logs describe-log-groups --log-group-name-prefix neptune-export
```

## 7. 참고사항

- **cloneCluster: true** 사용으로 데이터 일관성 보장
- **N-Triples 형식**이 Neptune Analytics 최적화
- 대용량 데이터의 경우 **Parquet 형식** 고려
- 내보내기 중 원본 클러스터 성능에 영향 없음 (클론 사용)
