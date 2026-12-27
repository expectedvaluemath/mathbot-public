import json, os, sys
sys.path.insert(0, os.getcwd())
import anthropic, yaml
from pipeline import followups, youtube
cfg = yaml.safe_load(open("config.yaml"))
old = json.load(open("trial/out.json"))["topics"]
print(followups.check(anthropic.Anthropic(), cfg["model"], [old[4], old[6], old[8]]))
print(youtube.views(["v8m3xJc8__c", "1_evMQUuazg"]))
state, topics = json.load(open("state.json")), yaml.safe_load(open("topics.yaml"))
followups.add(cfg["follow_ups"], state, topics, cfg["model"])
