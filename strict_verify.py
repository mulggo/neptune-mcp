#!/usr/bin/env python3
import json
import re

def parse_triple_components(triple):
    """트리플을 subject, predicate, object로 분해"""
    # N-Triples 형식: <subject> <predicate> <object> .
    pattern = r'<([^>]+)>\s+<([^>]+)>\s+(.+?)\s+\.'
    match = re.match(pattern, triple.strip())
    if match:
        return match.group(1), match.group(2), match.group(3)
    return None, None, None

def normalize_object_value(obj_str):
    """객체 값만 정규화 (인코딩 차이 제거)"""
    # 따옴표 제거
    if obj_str.startswith('"') and obj_str.endswith('"'):
        obj_str = obj_str[1:-1]
    elif obj_str.startswith('"') and '"@' in obj_str:
        # 언어 태그 처리
        obj_str = obj_str.split('"@')[0][1:]
    elif obj_str.startswith('"') and '"^^' in obj_str:
        # 데이터타입 처리  
        obj_str = obj_str.split('"^^')[0][1:]
    elif obj_str.startswith('<') and obj_str.endswith('>'):
        # URI 객체
        obj_str = obj_str[1:-1]
    
    # 인코딩 차이 정규화
    obj_str = obj_str.replace('\\u00B0', '°')
    obj_str = obj_str.replace('\\u00B2', '²')
    obj_str = obj_str.replace('\\u00B3', '³')
    obj_str = obj_str.replace('\\u00BA', 'º')
    obj_str = obj_str.replace('Â°', '°')
    obj_str = obj_str.replace('Â²', '²')
    obj_str = obj_str.replace('Â³', '³')
    obj_str = obj_str.replace('Âº', 'º')
    
    return obj_str

def parse_neptune_json_detailed(filename):
    """Neptune 데이터를 상세 분석"""
    with open(filename, 'r') as f:
        data = json.load(f)
    
    triples_dict = {}
    for binding in data['results']['bindings']:
        s = binding['subject']['value']
        p = binding['predicate']['value']
        
        obj = binding['object']
        if obj['type'] == 'uri':
            o = obj['value']
        else:
            o = obj['value']
        
        key = (s, p)
        triples_dict[key] = normalize_object_value(o)
    
    return triples_dict

def parse_ntriples_detailed(filename):
    """로컬 N-Triples를 상세 분석"""
    triples_dict = {}
    with open(filename, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                s, p, o = parse_triple_components(line)
                if s and p and o:
                    key = (s, p)
                    triples_dict[key] = normalize_object_value(o)
    
    return triples_dict

def strict_verification():
    """엄격한 트리플별 검증"""
    print("엄격한 트리플별 매칭 검증 시작...")
    
    neptune_dict = parse_neptune_json_detailed('neptune_ordered.json')
    local_dict = parse_ntriples_detailed('neptune_data.nt')
    
    print(f"Neptune 트리플 수: {len(neptune_dict)}")
    print(f"로컬 파일 트리플 수: {len(local_dict)}")
    
    # Subject-Predicate 키 비교
    neptune_keys = set(neptune_dict.keys())
    local_keys = set(local_dict.keys())
    
    only_in_neptune_keys = neptune_keys - local_keys
    only_in_local_keys = local_keys - neptune_keys
    common_keys = neptune_keys & local_keys
    
    print(f"\n=== Subject-Predicate 쌍 비교 ===")
    print(f"공통 S-P 쌍: {len(common_keys)}")
    print(f"Neptune에만 있는 S-P 쌍: {len(only_in_neptune_keys)}")
    print(f"로컬에만 있는 S-P 쌍: {len(only_in_local_keys)}")
    
    if only_in_neptune_keys:
        print("\nNeptune에만 있는 S-P 쌍:")
        for s, p in list(only_in_neptune_keys)[:3]:
            print(f"  {s} -> {p}")
    
    if only_in_local_keys:
        print("\n로컬에만 있는 S-P 쌍:")
        for s, p in list(only_in_local_keys)[:3]:
            print(f"  {s} -> {p}")
    
    # 공통 키에 대해 객체 값 비교
    value_differences = 0
    print(f"\n=== 객체 값 비교 (공통 S-P 쌍) ===")
    
    for key in common_keys:
        neptune_val = neptune_dict[key]
        local_val = local_dict[key]
        
        if neptune_val != local_val:
            value_differences += 1
            if value_differences <= 5:  # 처음 5개만 출력
                print(f"값 차이 발견:")
                print(f"  S-P: {key[0]} -> {key[1]}")
                print(f"  Neptune: '{neptune_val}'")
                print(f"  Local:   '{local_val}'")
                print()
    
    print(f"객체 값 차이: {value_differences}개")
    
    # 최종 결론
    total_structural_diff = len(only_in_neptune_keys) + len(only_in_local_keys)
    
    if total_structural_diff == 0 and value_differences == 0:
        print("\n✅ 완벽히 일치! 구조와 내용 모두 100% 동일")
        return True
    elif total_structural_diff == 0:
        print(f"\n⚠️  구조는 동일하지만 {value_differences}개 값에 차이 있음 (인코딩 문제)")
        return False
    else:
        print(f"\n❌ 구조적 차이 발견! {total_structural_diff}개 트리플이 다름")
        return False

if __name__ == "__main__":
    strict_verification()
