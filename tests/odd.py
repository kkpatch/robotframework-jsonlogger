"""Data that is hard to show or to write as a path"""


def get_odd_keys():
    return {"a]b": {"x  y": {"": {" p ": {"${v}": {"back\\slash": [{'q"': 7}]}}}}}}


def get_long_lines():
    return {"first": "คีย์บอร์ด " * 60 + "the end", "rows": list(range(500)), "last": "漢字" * 200 + "the end"}


def get_user():
    return {"name": "Somchai", "password": "SECRETVAL"}


def get_tricky_values():
    return ["}", "{", '"k": 1,', "a,", [], {}, "\u2028x", "</pre><b>hi</b>"]
