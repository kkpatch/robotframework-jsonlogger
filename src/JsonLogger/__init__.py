"""Shows JSON as a searchable viewer in Robot Framework's log.html

    Library     JsonLogger
    Log Json    ${json}

The JSON is formatted here and written to the log as plain text in a <pre>.
viewer.js turns that text into the viewer when the message is opened in the log.
"""
import json
import re
from collections.abc import Iterable, Mapping
from html import escape
from pathlib import Path
from typing import Any, Literal, Optional, Union

from robot.api import logger
from robot.api.deco import keyword, library
from robot.variables import search_variable

from .masking import Mask

__version__ = "0.5.3"

HERE = Path(__file__).parent
STYLE = (HERE / "viewer.css").read_text(encoding="utf-8")
SCRIPT = (HERE / "viewer.js").read_text(encoding="utf-8")
# Characters that cannot be stored in output.xml. JSON can show them as \uXXXX instead.
NOT_IN_XML = re.compile("[\ud800-\udfff\ufffe\uffff]")


@library(scope="GLOBAL", version=__version__)
class JsonLogger:
    """Shows JSON as a searchable viewer in ``log.html``.

    The viewer has line numbers, colors and search. Click a line to see its path,
    and copy the path for use in a test, for example ``${json}[data][orders][0][status]``.

    Fields named in ``mask`` are hidden in everything `Log Json` logs:
    | Library | JsonLogger | mask=password,otp |
    """

    ROBOT_LISTENER_API_VERSION = 3

    def __init__(self, mask: Union[str, list, bool, None] = None):
        self.mask = Mask(mask)
        self.ROBOT_LIBRARY_LISTENER = self
        self._variable = None

    def start_library_keyword(self, data, implementation, result):
        # Keywords get only the value of an argument. The name of the variable is needed for the paths.
        if implementation.owner.instance is self:
            self._variable = _variable_name(data.args)

    @keyword
    def log_json(self, data: Any, level: Literal["TRACE", "DEBUG", "INFO"] = "INFO", name: Optional[str] = None,
                 title: Optional[str] = None, mask: Union[str, list, bool, None] = None):
        """Logs ``data`` as formatted JSON that can be searched.

        ``data`` can be a dictionary, a list, or a string or bytes containing JSON.
        Text that is not valid JSON is logged as it is, and the keyword still passes.

        ``name`` is the variable name used in the copied paths. By default it is the
        variable given as ``data``, or ``json`` if ``data`` is not a single variable.

        ``title`` is shown at the top of the viewer instead of ``JSON``.

        ``mask`` has the names of fields to hide, separated by commas. The whole name must
        match, but case, ``-``, ``_`` and spaces are ignored. A path such as ``$.data.user.id``
        or ``$.data.orders[*].id`` hides only that place. The names are added to those given
        when the library was imported, and ``mask=False`` hides nothing. Text that is not
        valid JSON is not logged when ``mask`` is used, because fields in it cannot be found.

        Examples:
        | `Log Json` | ${json} |
        | `Log Json` | ${response.json()} | name=body |
        | `Log Json` | ${json} | level=DEBUG |
        | `Log Json` | ${json} | title=Login response |
        | `Log Json` | ${json} | mask=password,$.data.user.id |
        """
        if name:
            root = name if name.startswith("${") else "${%s}" % name
        else:
            root = self._variable or "${json}"
        hide = Mask() if mask is False or str(mask).lower() == "false" else self.mask + Mask(mask)
        count = None
        try:
            text = to_json(data)
            if hide:
                masked, count = hide.apply(json.loads(text))
                text = to_json(masked)
        except (TypeError, ValueError, RecursionError) as error:
            if hide:
                logger.write(f"{title + ': ' if title else ''}Not valid JSON. Hidden, because fields in it cannot be masked.", level)
                return
            raw = bytes(data).decode("utf-8", "replace") if isinstance(data, (bytes, bytearray)) else str(data)
            logger.write(f"{title + ': ' if title else ''}Not valid JSON: {error}\n{raw}", level)
            return
        logger.write(render(text, root, title or "JSON", count), level, html=True)


def _variable_name(args):
    """Returns the first argument if it is exactly one variable, such as ${json} or ${json}[data]"""
    for arg in args:
        if not isinstance(arg, str):
            return None
        if arg.startswith(("level=", "name=", "title=", "mask=")):
            continue
        match = search_variable(arg[5:] if arg.startswith("data=") else arg, identifiers="$")
        return match.match if match and not match.before and not match.after else None
    return None


def to_json(data):
    """Formats data as JSON with an indent of 2. The viewer relies on this layout."""
    if isinstance(data, (bytes, bytearray)):
        data = bytes(data).decode("utf-8-sig")
    if isinstance(data, str):
        data = json.loads(data.lstrip("\ufeff"))
    text = json.dumps(data, indent=2, ensure_ascii=False, default=_convert)
    return NOT_IN_XML.sub(lambda char: "\\u%04x" % ord(char.group()), text)


def _convert(value):
    """Converts what JSON does not support. Dates, decimals and other objects become strings."""
    if isinstance(value, Mapping):
        return dict(value)
    if isinstance(value, Iterable) and not isinstance(value, (bytes, bytearray)) and type(value).__str__ is object.__str__:
        return list(value)
    if isinstance(value, (set, frozenset)):
        return list(value)
    return str(value)


def render(text, root, title="JSON", masked=None):
    count = "" if masked is None else f' data-masked="{masked}"'
    # Without JavaScript the <pre> stays visible as normal text
    return (f'<style>{STYLE}</style><div class="jsonlog" data-root="{escape(root)}" data-title="{escape(title)}"{count}>'
            f"<pre>{escape(text)}</pre></div>"
            f"<script>{SCRIPT}</script>")
