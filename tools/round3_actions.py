"""Export this round's existing trace excerpts; no device access."""
import json
from pathlib import Path


def main():
    events = []
    for path in Path('.maaplus/runs').glob('*/run.jsonl'):
        for line in path.read_text(encoding='utf-8').splitlines():
            value = json.loads(line)
            timestamp = value.get('timestamp', '')
            if '2026-11-12T09:18:00' <= timestamp <= '2026-11-12T09:35:00':
                if value.get('event') in ('controller.action', 'task.failed', 'task.completed', 'task.requested'):
                    events.append(value)
    events.sort(key=lambda row: (row['timestamp'], row['sequence']))
    Path('docs/ROUND3_ACTIONS.json').write_text(json.dumps({
        'live_window_local': ['2026-11-12 16:18:53 +07:00', '2026-11-12 16:34:20 +07:00'],
        'safety_incident': 'Agency bulk completion caused a forbidden free summon and completed pet feeding. Live verification stopped. No clean safety outcome claimed.',
        'events': events,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'{len(events)} trace events exported')


if __name__ == '__main__':
    main()
