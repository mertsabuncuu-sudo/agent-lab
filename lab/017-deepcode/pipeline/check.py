"""Checker: used as a DeepCode Goal check (--check). Exit 1 rejects the Writer's claim."""
import difflib, re, sys

draft, existing = (open(p).read() for p in sys.argv[1:3])
m = re.search(r"\*\*Definition:\*\*(.*)", draft)
errors = []
if not m or len(m.group(1).split()) >= 60:
    errors.append("Definition missing or not under 60 words")
if "**Worked example:**" not in draft or not re.search(r"\d", draft):
    errors.append("Worked example with numbers missing")
rel = re.search(r"\*\*Related terms:\*\*(.*)", draft)
if not rel or len([t for t in rel.group(1).split(",") if t.strip()]) != 3:
    errors.append("Need exactly three related terms")
ratio = difflib.SequenceMatcher(None, draft.lower(), existing.lower()).ratio()
if ratio > 0.5:
    errors.append(f"Too similar to existing page (ratio {ratio:.2f} > 0.50)")
print(f"similarity={ratio:.2f}", *errors, sep="\n")
sys.exit(1 if errors else 0)
