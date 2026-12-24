"""List plan files in one project directory without modifying them."""
import argparse
import re
from pathlib import Path

def index(folder):
    groups = {}
    for path in sorted(folder.iterdir()):
        match = re.fullmatch(r"plan(?:[ _-]?(\d+))?\.md", path.name, re.I)
        if match and path.is_file():
            groups.setdefault(int(match[1] or 1), []).append(path.name)
    return groups

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path.cwd())
    folder = parser.parse_args().directory.expanduser().resolve()
    if not folder.is_dir():
        parser.error(f"Not a directory: {folder}")
    print(folder)
    previous = 0
    for number, names in sorted(index(folder).items()):
        if number > previous + 1:
            print(f"Missing: {previous + 1}–{number - 1}")
        print(number, ", ".join(names) + (" DUPLICATE" if len(names) > 1 else ""))
        previous = number
    print(f"Next: plan{previous + 1}.md")
