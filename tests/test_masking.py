"""Only the named fields are hidden, and they never reach the log"""
import json
import unittest
from unittest.mock import patch

from JsonLogger import JsonLogger
from JsonLogger.masking import Mask

DATA = {"password": "p1", "tokenCount": 5, "ชื่อ": "สมชาย", "user": {"id": 7, "Citizen_ID": 1234567890123, "a,b": 1},
        "orders": [{"id": 1, "orderId": "ORD-2026-000001"}, {"id": 2, "password": {"old": "p2"}}]}


class Fields(unittest.TestCase):
    def check(self, fields, count, **changed):
        expected = json.loads(json.dumps(DATA))
        expected.update(changed)
        self.assertEqual(Mask(fields).apply(DATA), (expected, count))

    def test_names(self):
        orders = [DATA["orders"][0], {"id": 2, "password": "***"}]
        self.check("password", 2, password="***", orders=orders)
        self.check(["PASS-word"], 2, password="***", orders=orders)
        self.check("citizenId, ชื่อ", 2, user={**DATA["user"], "Citizen_ID": "***"}, **{"ชื่อ": "***"})
        self.check("token,pass,1", 0)

    def test_paths(self):
        first, second = DATA["orders"]
        self.check("$.orders[0].id", 1, orders=[{**first, "id": "***"}, second])
        self.check("$.orders[*].id", 2, orders=[{**first, "id": "***"}, {**second, "id": "***"}])
        self.check("$.user", 1, user="***")
        self.check('$.user["a,b"],$[\'password\']', 2, password="***", user={**DATA["user"], "a,b": "***"})
        self.check("$.id,$.orders.id,$.orders[9].id", 0)

    def test_nothing(self):
        for fields in (None, False, "False", "", " , ", []):
            self.assertFalse(Mask(fields), fields)

    def test_wrong_values(self):
        for fields in (True, "True", "password,true", "$", "$.a[", "$a", "$.a b", "$..a"):
            with self.subTest(fields):
                self.assertRaises(ValueError, Mask, fields)

    def test_json_inside_text(self):
        data = {"body": '{"password": "p", "n": 1}', "other": '{"n":1}'}
        self.assertEqual(Mask("password").apply(data), ({"body": '{"password": "***", "n": 1}', "other": '{"n":1}'}, 1))


class Keyword(unittest.TestCase):
    def log(self, data, library=None, **options):
        with patch("JsonLogger.logger.write") as write:
            JsonLogger(mask=library).log_json(data, **options)
        write.assert_called_once()
        return write.call_args[0][0].split("<script>")[0]

    def test_nothing_is_masked_by_default(self):
        text = self.log(DATA)
        for value in ("p1", "p2", "1234567890123", "ORD-2026-000001"):
            self.assertIn(value, text)
        self.assertNotIn("***", text)
        self.assertNotIn("data-masked", text)

    def test_library_and_keyword_names_are_added(self):
        data = {"a": "AAA", "b": "BBB"}
        for library, mask, shown in [("a", None, "b"), (None, "b", "a"), ("a", "b", ""), ("a", False, "ab"), ("a", "False", "ab"), ("a", "", "b")]:
            with self.subTest(library=library, mask=mask):
                text = self.log(data, library, mask=mask)
                self.assertEqual("".join(k for k in "ab" if k.upper() * 3 in text), shown)
        self.assertEqual(data, {"a": "AAA", "b": "BBB"})

    def test_misspelled_name_shows_zero(self):
        self.assertIn('data-masked="0"', self.log(DATA, mask="pasword"))

    def test_not_json(self):
        self.assertIn("SECRETVAL", self.log("password=SECRETVAL"))
        self.assertNotIn("SECRETVAL", self.log("password=SECRETVAL", mask="password"))


if __name__ == "__main__":
    unittest.main()
