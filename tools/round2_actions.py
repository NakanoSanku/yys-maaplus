"""Extract this session's action evidence from ignored native traces."""
import json
from pathlib import Path

records = []
for path in Path('.maaplus/runs').glob('*/run.jsonl'):
    events = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line]
    if not events or not '2026-11-12T08:43' <= events[0]['timestamp'] < '2026-11-12T09:00':
        continue
    actions = [{key: event[key] for key in ('timestamp', 'action', 'point', 'points', 'duration_ms') if key in event}
               for event in events if event['event'] == 'controller.action']
    tasks = sorted({event['task'] for event in events if event['event'] == 'task.requested'})
    lifecycle = [{key: event[key] for key in ('timestamp', 'event', 'task', 'error', 'result') if key in event}
                 for event in events if event['event'].startswith('task.')
                 and (event['event'] != 'task.tick' or event.get('result') == 'DONE')]
    records.append({'run_id': path.parent.name, 'start': events[0]['timestamp'],
                    'tasks': tasks, 'actions': actions, 'lifecycle': lifecycle})
records.sort(key=lambda item: item['start'])
Path('docs/ROUND2_ACTIONS.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
for record in records:
    if record['tasks']:
        print(record['run_id'], record['tasks'], len(record['actions']), record['lifecycle'][-1])
print('live commands', len(records), 'actions', sum(len(record['actions']) for record in records))
