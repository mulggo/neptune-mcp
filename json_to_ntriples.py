#!/usr/bin/env python3
import json

def json_to_ntriples(json_file, output_file):
    with open(json_file, 'r') as f:
        data = json.load(f)
    
    with open(output_file, 'w') as f:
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
            
            f.write(f"{s} {p} {o} .\n")

if __name__ == "__main__":
    json_to_ntriples('neptune_current.json', 'neptune_data.nt')
    print("Neptune 데이터를 N-Triples 형식으로 변환 완료")
