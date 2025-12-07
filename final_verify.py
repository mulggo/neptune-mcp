#!/usr/bin/env python3
import json
import codecs

def normalize_all_encoding(text):
    """모든 인코딩 문제 정규화"""
    # 이스케이프된 유니코드를 실제 문자로 변환
    try:
        text = codecs.decode(text, 'unicode_escape')
    except:
        pass
    
    # 잘못된 UTF-8 인코딩 패턴 수정
    text = text.replace('Â°', '°')
    text = text.replace('Â²', '²') 
    text = text.replace('Â³', '³')
    text = text.replace('Âº', 'º')
    
    # 유니코드 정규화
    import unicodedata
    text = unicodedata.normalize('NFC', text)
    
    return text

def extract_content_only(triple):
    """트리플에서 실제 내용만 추출 (인코딩 무시)"""
    # 특수문자를 일반 문자로 변환해서 내용만 비교
    content = triple
    content = content.replace('°', 'DEGREE')
    content = content.replace('²', 'SQUARE') 
    content = content.replace('³', 'CUBE')
    content = content.replace('º', 'ORDINAL')
    content = content.replace('\\u00B0', 'DEGREE')
    content = content.replace('\\u00B2', 'SQUARE')
    content = content.replace('\\u00B3', 'CUBE')
    content = content.replace('\\u00BA', 'ORDINAL')
    return content

def parse_neptune_json(filename):
    with open(filename, 'r') as f:
        data = json.load(f)
    
    triples = set()
    for binding in data['results']['bindings']:
        s = f"<{binding['subject']['value']}>"
        p = f"<{binding['predicate']['value']}>"
        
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
        triple = extract_content_only(triple)
        triples.add(triple)
    
    return triples

def parse_ntriples_file(filename):
    triples = set()
    with open(filename, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                line = extract_content_only(line)
                triples.add(line)
    return triples

def final_verify():
    print("최종 내용 검증 중 (모든 인코딩 차이 무시)...")
    neptune_triples = parse_neptune_json('neptune_ordered.json')
    local_triples = parse_ntriples_file('neptune_data.nt')
    
    print(f"\nNeptune 트리플 수: {len(neptune_triples)}")
    print(f"로컬 파일 트리플 수: {len(local_triples)}")
    
    only_in_neptune = neptune_triples - local_triples
    only_in_local = local_triples - neptune_triples
    common = neptune_triples & local_triples
    
    print(f"\n=== 최종 내용 비교 결과 ===")
    print(f"공통 트리플: {len(common)}")
    print(f"Neptune에만 있는 트리플: {len(only_in_neptune)}")
    print(f"로컬에만 있는 트리플: {len(only_in_local)}")
    
    if len(only_in_neptune) == 0 and len(only_in_local) == 0:
        print("\n✅ 완벽히 일치! 데이터 내용은 100% 동일 (인코딩 문제만 존재)")
        return True
    else:
        print(f"\n❌ 실제 데이터 내용 차이 발견!")
        if only_in_neptune:
            print("Neptune에만 있는 내용:")
            for triple in list(only_in_neptune)[:3]:
                print(f"  {triple}")
        if only_in_local:
            print("로컬에만 있는 내용:")
            for triple in list(only_in_local)[:3]:
                print(f"  {triple}")
        return False

if __name__ == "__main__":
    final_verify()
