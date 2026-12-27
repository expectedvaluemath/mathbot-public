import json, os, sys
sys.path.insert(0, os.getcwd())
import yaml
from pipeline import followups, scriptgen
cfg, state = yaml.safe_load(open("config.yaml")), json.load(open("state.json"))
topics = yaml.safe_load(open("topics.yaml"))
followups.add(cfg["follow_ups"], state, topics, cfg["model"])
s, issues = scriptgen.write_script(topics[0], [v["title"] for v in state["videos"]], cfg["model"])
json.dump({"topics": topics, "script": s, "issues": issues}, open("trial/out.json", "w"), indent=1)
# rerun
