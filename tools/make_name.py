"""
Write a name as big ASCII lettering into ascii.txt (the left side of the card).

  pip install pyfiglet
  python tools/make_name.py "Vraj" "Sensei"            # one word per line
  python tools/make_name.py "Vraj Sensei" --font doom
"""
import argparse, pyfiglet

p = argparse.ArgumentParser()
p.add_argument("lines", nargs="+")
p.add_argument("--font", default="colossal")
p.add_argument("--out", default="ascii.txt")
a = p.parse_args()

rows = []
for i, text in enumerate(a.lines):
    art = pyfiglet.figlet_format(text, font=a.font, width=400).rstrip("\n").split("\n")
    while art and not art[-1].strip():
        art.pop()
    if i:
        rows.append("")
    rows += [r.rstrip() for r in art]
open(a.out, "w").write("\n".join(rows) + "\n")
print("\n".join(rows))
