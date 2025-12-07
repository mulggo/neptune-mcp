#!/usr/bin/env python3
import json
import re
import unicodedata

def normalize_unicode(text):
    """유니코드 정규화"""
    # 이스케이프된 유니코드를 실제 문자로 변환
    text = text.encode().decode('unicode_escape')
    # NFC 정규화
    return unicodedata.normalize('NFC', text)

def parse_neptune_json(filename):
    """Neptune SPARQL JSON 결과를 트리플 집합으로 변환"""
    with open(filename, 'r') as f:
        data = json.load(f)
    
    triples = set()
    for binding in data['results']['bindings']:
        s = f"<{binding['subject']['value']}>"
        p = f"<{binding['predicate']['value']}>"
        
        # 객체 타입에 따른 처리
        obj = binding['object']
        if obj['type'] == 'uri':
            o = f"<{obj['value']}>"
        elif obj['type'] == 'literal':
            if 'xml:lang' in obj:
                o = f'"{obj["value"]}"@{obj["xml:lang"]}'
            elif 'datatype' in obj:
                o = f'"{obj["value"]}"^^<{obj["datatype"]}>'
            else:
                o = f'"{obj["value"]}"'
        else:
            o = obj['value']
        
        triple = f"{s} {p} {o} ."
        triple = normalize_unicode(triple)
        triples.add(triple)
    
    return triples

def parse_ntriples_file(filename):
    """N-Triples 파일을 트리플 집합으로 변환"""
    triples = set()
    with open(filename, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                line = normalize_unicode(line)
                triples.add(line)
    return triples

def compare_datasets():
    """두 데이터셋 비교"""
    print("Neptune 데이터 파싱 중...")
    neptune_triples = parse_neptune_json('neptune_ordered.json')
    
    print("로컬 N-Triples 파일 파싱 중...")
    local_triples = parse_ntriples_file('neptune_data.nt')
    
    print(f"\nNeptune 트리플 수: {len(neptune_triples)}")
    print(f"로컬 파일 트리플 수: {len(local_triples)}")
    
    # 집합 비교
    only_in_neptune = neptune_triples - local_triples
    only_in_local = local_triples - neptune_triples
    common = neptune_triples & local_triples
    
    print(f"\n=== 비교 결과 ===")
    print(f"공통 트리플: {len(common)}")
    print(f"Neptune에만 있는 트리플: {len(only_in_neptune)}")
    print(f"로컬에만 있는 트리플: {len(only_in_local)}")
    
    if only_in_neptune:
        print(f"\n--- Neptune에만 있는 트리플 (처음 5개) ---")
        for i, triple in enumerate(list(only_in_neptune)[:5]):
            print(f"{i+1}: {triple}")
    
    if only_in_local:
        print(f"\n--- 로컬에만 있는 트리플 (처음 5개) ---")
        for i, triple in enumerate(list(only_in_local)[:5]):
            print(f"{i+1}: {triple}")
    
    if len(only_in_neptune) == 0 and len(only_in_local) == 0:
        print("\n✅ 완벽히 일치! 데이터 무결성 검증 성공")
    else:
        print(f"\n❌ 차이점 발견! 총 {len(only_in_neptune) + len(only_in_local)}개 트리플이 다름")

if __name__ == "__main__":
    compare_datasets()
