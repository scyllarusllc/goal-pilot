"""List sequential plans without modifying them. Reserve YYYYMMDD for dates."""

import argparse
import re
from datetime import datetime
from pathlib import Path

PLAN = re.compile(r"(plan[ _-]?)([0-9]+)(\.md)", re.IGNORECASE)


def index(folder):
    groups = {}
    for path in sorted(folder.iterdir()):
        match = PLAN.fullmatch(path.name)
        if not path.is_file():
            continue
        if path.name.lower() == "plan.md":
            number = 1
        elif match:
            digits = match[2]
            if len(digits) == 8:
                try:
                    datetime.strptime(digits, "%Y%m%d")
                    continue
                except ValueError:
                    pass
            number = int(digits)
            if not number:
                continue
        else:
            continue
        groups.setdefault(number, []).append(path.name)
    return groups


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path.cwd())
    folder = parser.parse_args().directory.expanduser().resolve()
    if not folder.is_dir():
        parser.error(f"Not a directory: {folder}")
    print(folder)
    previous = 0
    template = None
    for number, names in sorted(index(folder).items()):
        if number > previous + 1:
            gap = str(previous + 1)
            if number > previous + 2:
                gap += f"–{number - 1}"
            print(f"Missing: {gap}")
        print(number, ", ".join(names) + (" DUPLICATE" if len(names) > 1 else ""))
        previous = number
        template = PLAN.fullmatch(names[0])
    name = f"plan{previous + 1}.md"
    if template:
        name = template[1] + str(previous + 1).zfill(len(template[2])) + template[3]
    print(f"Next: {name}")
