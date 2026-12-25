# robotframework-jsonlogger

Shows JSON as a searchable viewer inside Robot Framework's `log.html`.

![log.html with a JSON viewer: search, line numbers, colors and the path of the selected line](https://raw.githubusercontent.com/kkpatch/robotframework-jsonlogger/main/docs/log.png)

```robotframework
*** Settings ***
Library    JsonLogger

*** Test Cases ***
Example
    ${json} =    Evaluate    {"data": {"orders": [{"status": "PAID"}]}}
    Log Json    ${json}
```

```
pip install robotframework-jsonlogger
```

Run `robot` as usual and open `log.html`. No extra options are needed. Works with Python 3.9+ and Robot Framework 7.0+.

## The viewer

- **Search** ignores case. Choose `Keys` or `Values` to search only those. The `.*` button turns on regular expressions, matched line by line: `null|""` finds empty values. Enter goes to the next result and Shift+Enter to the previous one.
- **Click a line** to see its path. Click a part of the path to go to that object or list.
- **Copy Path as Robot** copies a path such as `${json}[data][orders][0][status]`. The arrow next to it changes the format to JSONPath or Python.
- **Scroll** switches between scrolling long lines sideways and wrapping them. **Guides** shows or hides the indent lines.
- **Fold** an object or list with the arrow next to its line number. **Fold All** leaves only the top level open, and becomes **Unfold All** while anything is folded. A search result inside a folded part is unfolded for you.
- **Copy Value** copies the value of the selected line: text without quotes, and an object or list as JSON.
- **Copy JSON** copies all of it. The copy buttons show `Copied!` when it worked. Drag the bottom right corner to make the viewer taller.
- The colors follow the light/dark button of the log.

## Arguments of `Log Json`

| Argument | Default | Meaning |
| --- | --- | --- |
| `data` | | A dictionary, a list, or a string or bytes containing JSON |
| `level` | `INFO` | `INFO`, `DEBUG` or `TRACE` |
| `name` | the variable given as `data`, or `json` if it is not a single variable | Variable name used in the copied paths |
| `title` | `JSON` | Heading of the viewer, to tell several apart |
| `mask` | nothing | Names or paths of fields to hide, see [Sensitive data](#sensitive-data) |

- Paths start with the name of the variable you pass: `Log Json    ${response}` gives `${response}[data]`. If the variable is a string, convert it to a dictionary or list before using the paths, because Robot Framework cannot take items from a string.
- Text that is not valid JSON is logged as it is, and the keyword still passes.
- Values that JSON does not support, such as dates and decimals, are shown as strings.

## Sensitive data

Nothing is masked unless you name it. Passwords, tokens and personal data in the JSON are written to `log.html` and `output.xml`. To hide fields, give their names in `mask`:

```robotframework
Log Json    ${json}    mask=password,otp,citizenId
```

Or once for every `Log Json`:

```robotframework
*** Settings ***
Library    JsonLogger    mask=password,otp
```

- **A name** hides that field everywhere in the JSON. The whole name must match, so `token` does not hide `tokenCount`. Case, `-`, `_` and spaces are ignored, so `citizen_id` also hides `citizenId`.
- **A path** hides one place only: `mask=$.data.orders[0].id`, or `$.data.orders[*].id` for every order. **Copy Path as JSONPath** gives a path you can paste here. In a path, names must match exactly.
- Names given to the keyword are added to those of the library. `mask=False` turns masking off for one keyword.
- The viewer shows how many fields were hidden, such as `2 masked`. `0 masked` can mean a misspelled name.
- The copy buttons copy the masked text. The variable in your test is not changed.
- Text that is not valid JSON is not logged when `mask` is used, because fields in it cannot be found.
- Masking covers only the viewer. Robot Framework itself also logs values, for example in `${json} =    ...` lines, in arguments written directly in the test, and with `--loglevel TRACE`.

The library sends nothing anywhere.

## Development

```
python -m venv .venv
.venv/Scripts/python -m pip install -e . playwright
.venv/Scripts/python -m unittest discover tests
.venv/Scripts/python -m robot -d results examples/example.robot
```

The viewer tests open a real log in the installed Microsoft Edge. Set `BROWSER_CHANNEL=chrome` to use Google Chrome. One test uses the clipboard of your computer and puts the text on it back.

## License

MIT
