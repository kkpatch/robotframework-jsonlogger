"""Data that is hard to show or to write as a path"""


def get_odd_keys():
    return {"a]b": {"x  y": {"": {" p ": {"${v}": {"back\\slash": [{'q"': 7}]}}}}}}


def get_hostile_keys():
    parts = ["$", "{", "}", "[", "]", "\\", "@", "&", "%", "  ", " ", "\t", "\n", "\r", "\u2028", "\u2029", "\x85", "\x0b", "\x0c",
             "\x1c", "\x1e", "\xa0\xa0", "\u3000", "\ufeff", "\u202e", "#", "=", "'", '"', "n", "x41", "u0041", " | ", "${{1/0}}", "%{PATH}",
             "${x}", "...", "ก", "😀", "\u2028    Fail    injected", "\n    Fail    injected"]
    keys = parts + [a + b for a in parts for b in parts[::6]]
    return {key: number for number, key in enumerate(dict.fromkeys(keys))}


def get_hostile_html():
    image = "<img src=x onerror=window.pwned=1>"
    return {"</pre><script>window.pwned=1</script>": image, image: "</pre></div>" + image,
            "a": ["\"'><svg onload=window.pwned=1>", "{{html 1}}${1}"], "__proto__": {"polluted": 1}}


def get_long_lines():
    return {"first": "คีย์บอร์ด " * 60 + "the end", "rows": list(range(500)), "last": "漢字" * 200 + "the end"}


def get_user():
    return {"name": "Somchai", "password": "SECRETVAL"}


def get_tricky_values():
    return ["}", "{", '"k": 1,', "a,", [], {}, "\u2028x", "</pre><b>hi</b>"]
