"""Open this file in VS Code and press Run Python File, or select the F5 task."""
from pathlib import Path
from src.main import main

if __name__ == '__main__':
    root=Path(__file__).resolve().parent
    local=root/'config/offline_pipeline.local.json'
    config=local if local.is_file() else root/'config/offline_pipeline.json'
    args=['run','--config',str(config)]
    import json
    settings=json.loads(config.read_text(encoding='utf-8-sig'))
    if settings.get('mode','full')=='full' and not settings.get('private_labels'):
        args.append('--choose-labels')
    raise SystemExit(main(args))
