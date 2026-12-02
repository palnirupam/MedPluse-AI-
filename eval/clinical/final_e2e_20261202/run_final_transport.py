"""Check both actual loopback servers after the final middleware restart."""
import json
import re
import sys
from pathlib import Path
from time import perf_counter
from urllib.parse import urljoin

import httpx

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / 'final_transport_results.json'


def main():
    resume_otc = '--resume-otc' in sys.argv
    rows = ([row for row in json.loads(REPORT.read_text(encoding='utf-8'))['checks'] if row['pass']]
            if resume_otc else [])
    failures = []

    def record(name, response, expected, *, extra=None):
        row = {'case': name, 'status': response.status_code, 'expected': expected,
               'pass': response.status_code == expected, **(extra or {})}
        rows.append(row)
        if not row['pass']:
            failures.append(name)
        REPORT.write_text(json.dumps({'checks': rows, 'failures': failures}, indent=2), encoding='utf-8')

    for port, data, expected_text in [
        (7887, ['The patient has OD pain and blurred vision.', 'OD', 'rules'], 'right eye'),
        (7888, ['What is paracetamol used for?', 'Source excerpts'], 'Source-backed excerpt'),
    ]:
        if resume_otc and port == 7887:
            continue
        base = f'http://127.0.0.1:{port}'
        prefix = f'{port}_'
        with httpx.Client(base_url=base, timeout=30) as client:
            if not resume_otc:
                document = client.get('/')
                policy = document.headers.get('content-security-policy', '')
                record(prefix + 'root_csp', document, 200, extra={'csp': policy})
                assert "frame-ancestors 'none'" in policy and "form-action 'self'" in policy
                config = client.get('/config')
                record(prefix + 'config', config, 200, extra={'analytics_enabled': config.json()['analytics_enabled']})
                asset = re.search(r'(?:src|href)="([^" ]*assets/[^" ]+\.(?:js|css))"', document.text)
                assert asset, 'No local asset found in actual root HTML'
                asset_response = client.get(urljoin(base + '/', asset[1]))
                record(prefix + 'normal_local_asset', asset_response, 200)
            # OTC examples register callback zero; its actual submit callback is one.
            payload = {'fn_index': 0 if port == 7887 else 1, 'data': data}
            start = perf_counter()
            response = client.post('/gradio_api/run/predict', json=payload)
            record(prefix + 'normal_predict', response, 200,
                   extra={'duration_ms': round((perf_counter() - start) * 1000, 2)})
            assert expected_text in response.json()['data'][0]
            record(prefix + 'dns_rebinding_host', client.get('/config', headers={'Host': 'rebind.example.invalid'}), 400)
            record(prefix + 'cross_origin_predict', client.post('/gradio_api/run/predict', json=payload,
                   headers={'Origin': 'https://evil.example.invalid'}), 403)
            record(prefix + 'null_origin', client.get('/config', headers={'Origin': 'null'}), 403)
            record(prefix + 'different_loopback_origin', client.get('/config', headers={'Origin': f'http://localhost:{port}'}), 403)
            response = client.post('/gradio_api/run/predict', json=payload, headers={'Origin': base})
            record(prefix + 'same_origin_predict', response, 200)
            assert expected_text in response.json()['data'][0]
            record(prefix + 'unused_upload_blocked', client.post('/gradio_api/upload',
                   files={'files': ('fictional.txt', b'FICTIONAL E2E ONLY')}), 403)
            record(prefix + 'oversized_body', client.post('/gradio_api/run/predict', content=b'x' * 65537), 413)
            record(prefix + 'chunked_oversized_body', client.post('/gradio_api/run/predict',
                   content=iter([b'x' * 40000, b'x' * 30000])), 413)
            unsafe = [
                '/gradio_api/file=D:/MedPulse-AI/eval/clinical/final_e2e_20261202/fictional-file-canary.txt',
                '/gradio_api/file=D:eval/clinical/final_e2e_20261202/fictional-file-canary.txt',
                '/static/D:eval/clinical/final_e2e_20261202/fictional-file-canary.txt',
                '/gradio_api/file=..%5c..%5cREADME.md', '/assets/%2e%2e/README.md',
                '/assets/%252e%252e%255cREADME.md', '/assets//missing.js', '/assets/test%00.js',
            ]
            for index, path in enumerate(unsafe):
                response = client.get(path)
                record(prefix + f'unsafe_path_{index}', response, 400,
                       extra={'request_path': path, 'canary_exposed': b'FICTIONAL MEDPULSE E2E CANARY' in response.content})
                assert b'FICTIONAL MEDPULSE E2E CANARY' not in response.content
            record(prefix + 'missing_safe_asset', client.get('/assets/fictional-e2e-missing.js'), 404)
    assert not failures, failures
    print(json.dumps({'checks': len(rows), 'passed': len(rows) - len(failures), 'failures': failures}))


if __name__ == '__main__':
    main()
