"""Quick start-wait-check-stop to see if ASR is being called."""
import sys
import time
import urllib.request
import json

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BASE = 'http://127.0.0.1:18080'

def post(path):
    req = urllib.request.Request(f'{BASE}{path}', method='POST', data=b'', headers={'Content-Type':'application/json'})
    try:
        r = urllib.request.urlopen(req, timeout=10)
        return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())

def get(path):
    r = urllib.request.urlopen(f'{BASE}{path}', timeout=5)
    return json.loads(r.read())

# 1. Start
print("Starting session...")
result = post('/api/session/start')
print(f"  State: {result.get('state', result.get('error', {}).get('developer_message'))}")
print(f"  Session: {result.get('session_id')}")

# 2. Wait with status checks
for i in range(8):
    time.sleep(1)
    audio = get('/api/audio/status')
    entries = get('/api/session/entries?since_entry_id=0&limit=5')
    print(f"  [{i+1}s] audio_active={audio.get('activity_level', 0):.4f} peak={audio.get('peak_level', 0):.4f} entries={entries.get('count', 0)}")
    if entries.get('count', 0) > 0:
        for e in entries['entries'][:2]:
            print(f"    src: {e.get('source_text', '')[:80]}")
            print(f"    dst: {e.get('translated_text', '')[:80]}")
        break

# 3. Stop
print("\nStopping...")
stop = post('/api/session/stop')
print(f"  Result: state={stop.get('state')}, journal_entries={stop.get('journal_entries')}")
print("Done.")
