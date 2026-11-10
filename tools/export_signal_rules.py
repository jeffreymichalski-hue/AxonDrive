"""Write the signal catalog (src/signals.py) as JSON for AxonFleet's page, so both programs group and name signals the same way.
    python tools/export_signal_rules.py [out.json]      default: ../axonfleet/axonfleet/web/signal_rules.json if that folder exists, else ./signal_rules.json
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import signals as SIG

out = sys.argv[1] if len(sys.argv) > 1 else None
if not out:
    sib = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "axonfleet", "axonfleet", "web", "signal_rules.json")
    out = sib if os.path.isdir(os.path.dirname(sib)) else "signal_rules.json"
json.dump(SIG.export_rules(), open(out, "w"), indent=1)
print("wrote", out)
