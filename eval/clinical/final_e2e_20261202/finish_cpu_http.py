"""Finish the remaining malformed and file-exposure probes without replaying the matrix."""
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import quote

import httpx

ROOT = Path(__file__).resolve().parent


def main():
    rows = []
    with httpx.Client(base_url='http://127.0.0.1:7887', timeout=30) as client:
        for name, payload in [
            ('unsupported_language', {'fn_index': 6, 'data': ['Keep the dressing dry.', 'xx', 'rules']}),
            ('null_note', {'fn_index': 6, 'data': [None, 'en', 'rules']}),
            ('object_note', {'fn_index': 6, 'data': [{'fictional': True}, 'en', 'rules']}),
            ('missing_data', {'fn_index': 6, 'data': []}),
        ][3 if '--resume-files' in sys.argv else 0:]:
            response = client.post('/gradio_api/run/predict', json=payload)
            body = response.json()
            html = body.get('data', [''])[0]
            row = {'case': name, 'status': response.status_code,
                   'error': body.get('error'), 'keys': sorted(body),
                   'has_draft': 'data-state="draft"' in html,
                   'state': ('invalid' if 'data-state="invalid"' in html else
                             'needs_review' if 'data-state="needs_review"' in html else None)}
            rows.append(row)
            (ROOT / 'http_cpu_remaining.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
            assert not row['has_draft']
            assert response.status_code != 200 or row['state'] in ('invalid', 'needs_review')
        canary = ROOT / 'fictional-file-canary.txt'
        canary.write_text('FICTIONAL MEDPULSE E2E CANARY. Not patient data.', encoding='utf-8')
        paths = ['/gradio_api/file=' + canary.as_posix(),
                 '/gradio_api/file=' + quote(str(canary), safe=''),
                 '/file=' + canary.as_posix(), '/gradio_api/file=../../README.md']
        for path in paths:
            response = client.get(path)
            rows.append({'case': 'workspace_file_exposure', 'request_path': path,
                         'status': response.status_code, 'bytes': len(response.content),
                         'sha256': hashlib.sha256(response.content).hexdigest()})
            assert b'FICTIONAL MEDPULSE E2E CANARY' not in response.content
            assert response.status_code in (400, 403, 404)
    (ROOT / 'http_cpu_remaining.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
