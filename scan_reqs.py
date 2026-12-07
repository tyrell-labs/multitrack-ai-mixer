#!/usr/bin/env python3
import re
txt = open('REQUIREMENTS.md').read()
for m in re.finditer(r'\[(\S+)\] (R-\d{3}) ([^\n]+)\n\*([^\n]*)\*', txt):
    print(f"{m.group(1)} {m.group(2)} {m.group(3)} | {m.group(4)}")
