import sys
sys.path.insert(0, r'j:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP')
import json
from local_builder import build
payload = json.loads(open(r'j:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.agents\tasks\mvp-output-rendering\test_payload.json').read())
result = build(payload)
print(json.dumps(result, indent=2))
