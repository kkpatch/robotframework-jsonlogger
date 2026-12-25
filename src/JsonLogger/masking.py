"""Hides the values of the fields the user names. Nothing is guessed."""
import json
import re

HIDDEN = "***"
# The parts of a path: .name, ["name"], ['name'], [0], [*] or .*
STEP = re.compile(r"""\.(\*|[^\W\d][\w-]*)|\[(?:(\d+)|(\*)|("(?:[^"\\]|\\.)*")|'([^']*)')\]""")
# Commas inside brackets or quotes are part of a name
ITEM = re.compile(r"""(?:\[(?:"(?:[^"\\]|\\.)*"|'[^']*'|[^\]"'])*\]|[^,])+""")
ANY = object()


def simple(name):
    """Case, dashes, underscores and spaces are ignored, so citizen_id matches citizenId"""
    return re.sub(r"[-_\s]", "", name).casefold()


class Mask:
    """Field names, such as password, and paths, such as $.data.orders[*].id"""

    def __init__(self, fields=None):
        self.names, self.paths = set(), []
        if fields is None or fields is False or (isinstance(fields, str) and fields.strip().lower() == "false"):
            return
        if isinstance(fields, str):
            fields = ITEM.findall(fields)
        elif not isinstance(fields, (list, tuple, set)):
            fields = [fields]
        for field in fields:
            field = str(field).strip()
            if field.lower() == "true":
                raise ValueError("mask needs the names of the fields to hide, for example mask=password,otp")
            if field.startswith("$"):
                self.paths.append(_parse_path(field))
            elif simple(field):
                self.names.add(simple(field))

    def __bool__(self):
        return bool(self.names or self.paths)

    def __add__(self, other):
        both = Mask()
        both.names, both.paths = self.names | other.names, self.paths + other.paths
        return both

    def apply(self, value):
        """Returns a masked copy of the value and the number of masked fields"""
        self.count = 0
        return self._walk(value, self.paths), self.count

    def _walk(self, value, paths):
        if isinstance(value, dict):
            return {key: self._child(key, item, paths) for key, item in value.items()}
        if isinstance(value, list):
            return [self._child(index, item, paths) for index, item in enumerate(value)]
        if self.names and isinstance(value, str) and value.lstrip()[:1] in ("{", "["):   # JSON stored as text inside JSON
            before = self.count
            try:
                masked = self._walk(json.loads(value), [])
            except (ValueError, RecursionError):
                return value
            if self.count > before:
                return json.dumps(masked, ensure_ascii=False)
        return value

    def _child(self, step, value, paths):
        rest = [path[1:] for path in paths if path[0] is ANY or path[0] == step]
        if [] in rest or (isinstance(step, str) and simple(step) in self.names):
            self.count += 1
            return HIDDEN
        return self._walk(value, rest)


def _parse_path(path):
    steps, at = [], 1
    while at < len(path):
        match = STEP.match(path, at)
        if not match:
            break
        name, index, star, double, single = match.groups()
        if star or name == "*":
            steps.append(ANY)
        elif index:
            steps.append(int(index))
        else:
            steps.append(name or (json.loads(double) if double else single))
        at = match.end()
    if not steps or at < len(path):
        raise ValueError(f"Invalid path in mask: {path}. Use a path such as $.data.orders[0].id or $.data.orders[*].id")
    return steps
