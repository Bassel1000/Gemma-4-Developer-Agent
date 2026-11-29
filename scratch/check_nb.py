import json

with open('scratch/pulled_kernel/gemma-4-developer-agent-2.ipynb', 'r', encoding='utf-8') as f:
    nb = json.load(f)

for i, c in enumerate(nb['cells']):
    if c['cell_type'] == 'code':
        outs = c.get('outputs', [])
        print(f'Cell {i}: {len(outs)} outputs')
        for out in outs:
            if out.get('name') == 'stdout':
                txt = ''.join(out.get('text', []))
                lines = [line.strip() for line in txt.splitlines() if line.strip()]
                print(f'  [stdout] total lines: {len(lines)}')
                if lines:
                    print(f'    start: {lines[:3]}')
                    print(f'    end:   {lines[-3:]}')
            elif out.get('output_type') == 'error':
                print(f'  [ERROR]: {out.get("ename")}: {out.get("evalue")}')
