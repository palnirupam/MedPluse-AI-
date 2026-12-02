import json
import os
import sys
from importlib import import_module
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.environ['GRADIO_ANALYTICS_ENABLED'] = 'False'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'

import_module('pydantic.v1')

from starlette.middleware import Middleware

from app import create_app
from clinical_app import LocalBrowserContent, create_clinical_app

app = create_clinical_app(warm_ai=False)
callbacks = []
for index, fn in app.fns.items():
    callbacks.append({'index': index,
                      'inputs': [getattr(x, 'label', None) for x in fn.inputs],
                      'outputs': [getattr(x, 'label', None) for x in fn.outputs],
                      'targets': fn.targets})
(ROOT / 'eval/clinical/final_e2e_20261202/callbacks.json').write_text(
    json.dumps(callbacks, ensure_ascii=False, indent=2), encoding='utf-8')
app.queue(default_concurrency_limit=1, max_size=16).launch(
    server_name='127.0.0.1', server_port=7887, share=False, show_error=False,
    pwa=False, prevent_thread_lock=True,
    app_kwargs={'middleware': [Middleware(LocalBrowserContent)]})
otc = create_app()
otc.queue(default_concurrency_limit=1, max_size=16).launch(
    server_name='127.0.0.1', server_port=7888, share=False, show_error=False,
    pwa=False, app_kwargs={'middleware': [Middleware(LocalBrowserContent)]})
