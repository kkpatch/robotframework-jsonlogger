"""The JSON text and the variable name must be right before the viewer gets them"""
import datetime
import decimal
import json
import types
import unittest
import xml.etree.ElementTree as ET

from JsonLogger import _variable_name, render, to_json


class Format(unittest.TestCase):
    def test_same_json_from_every_input(self):
        data = {"a": [1, 2.5, None, True], "ชื่อ": "สมชาย"}
        text = json.dumps(data)
        for value in (data, text, text.encode(), b"\xef\xbb\xbf" + text.encode()):
            self.assertEqual(json.loads(to_json(value)), data)
        self.assertIn("สมชาย", to_json(data))

    def test_values_json_does_not_support(self):
        data = {"d": datetime.date(2026, 1, 2), "n": decimal.Decimal("1.10"), "s": {1}, "m": types.MappingProxyType({"x": 1}),
                "g": (i for i in range(2)), "b": b"x"}
        self.assertEqual(json.loads(to_json(data)), {"d": "2026-01-02", "n": "1.10", "s": [1], "m": {"x": 1}, "g": [0, 1], "b": "b'x'"})

    def test_big_number_is_exact(self):
        self.assertEqual(to_json("12345678901234567890"), "12345678901234567890")

    def test_output_is_valid_xml_and_html(self):
        text = to_json({"a": "\x00\x1f\ud800\uffff</pre><script>alert(1)</script>"})
        ET.fromstring("<a>" + render(text, "${json}").split("</style>")[1].split("<script>")[0] + "</a>")

    def test_not_json(self):
        for bad in ("<h1>", "", b"\xff"):
            self.assertRaises(ValueError, to_json, bad)

    def test_variable_name(self):
        for args, name in [
            (["${json}"], "${json}"), (["data=${json}"], "${json}"), (["level=DEBUG", "${body}"], "${body}"),
            (["${json}[data][0]"], "${json}[data][0]"), (["${r.json()}"], "${r.json()}"),
            (["x ${json}"], None), (["{}"], None), ([{"a": 1}], None), ([], None),
        ]:
            self.assertEqual(_variable_name(args), name, args)


if __name__ == "__main__":
    unittest.main()
