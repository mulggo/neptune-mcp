#!/usr/bin/env python3
"""
유틸리티 함수들
"""

def s3_to_https_url(s3_url: str) -> str:
    """S3 URL을 HTTPS URL로 변환"""
    if not s3_url or not s3_url.startswith('s3://'):
        return s3_url
    
    # s3://bucket-name/path/to/file -> https://bucket-name.s3.us-west-2.amazonaws.com/path/to/file
    parts = s3_url[5:].split('/', 1)  # s3:// 제거
    bucket = parts[0]
    key = parts[1] if len(parts) > 1 else ''
    
    return f"https://{bucket}.s3.us-west-2.amazonaws.com/{key}"