#!/usr/bin/env python3
"""Switches drive and commands on or off in THIS folder's bridge.yaml (nothing else is touched):  set_control.py on|off"""
import re, sys
from pathlib import Path
import yaml
value = {"on": "true", "off": "false"}.get(sys.argv[1] if len(sys.argv) > 1 else "")
if value is None:
    sys.exit("set_control.py on|off")
p = Path(__file__).resolve().parent / "bridge.yaml"; s = p.read_text()
s, n = re.subn(r"(?m)^(drive:\n(?:.*\n)*?  enabled: )(true|false)", r"\g<1>" + value, s)
s, m = re.subn(r"(?m)^(commands:\n  enabled: )(true|false)", r"\g<1>" + value, s)
c = yaml.safe_load(s)
assert n == 1 and m == 1 and c["drive"]["enabled"] is (value == "true") and c["commands"]["enabled"] is (value == "true"), "configuration not as expected: nothing changed"
p.write_text(s); print("drive and commands: " + sys.argv[1])
