(function () {
  "use strict";
  // The log runs this once for every message, so each run starts only the viewers that are not started yet
  function start() {
    document.querySelectorAll(".jsonlog:not([data-ready])").forEach(function (box) {
      box.setAttribute("data-ready", "");
      view(box);
    });
  }

  function make(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    if (tag === "button") node.type = "button";
    return node;
  }

  function add(parent) {
    for (var i = 1; i < arguments.length; i++) parent.appendChild(arguments[i]);
    return parent;
  }

  var BLOCK = 100;  // lines

  // Splits one line of formatted JSON into indent, key, value and comma
  var LINE = /^( *)(?:("(?:[^"\\]|\\.)*")(: ))?([^]*?)(,?)$/;

  // Finds the key or index of every line, and the line of the object or list it is in
  function parse(text) {
    var open = [];
    return text.split("\n").map(function (raw, i) {
      var m = LINE.exec(raw), value = m[4];
      if (value === "}" || value === "]") {
        var from = open.pop();
        from.item.end = i;
        from.item.size = from.next;
        return {raw: raw, m: m, same: from.line};
      }
      var parent = open[open.length - 1];
      var line = {raw: raw, m: m, up: parent ? parent.line : -1};
      if (parent) {
        line.step = m[2] ? JSON.parse(m[2]) : parent.next;
        parent.next++;
      }
      if (value === "{" || value === "[") open.push({line: i, item: line, next: 0});
      return line;
    });
  }

  // Line breaks and invisible characters. JSON can come from anywhere, and a path with a line break in it
  // would add lines to the test it is pasted in. Robot Framework splits lines at U+2028, U+0085 and others too.
  var UNSAFE = /[\x00-\x1f\x7f-\xa0\xad\u061c\u1680\u180e\u2000-\u200f\u2028-\u202f\u205f-\u206f\u3000\ufeff]/g;

  function code(char) { return "\\u" + ("000" + char.charCodeAt(0).toString(16)).slice(-4); }

  function robotStep(step) {
    // Brackets, variables and spaces have a meaning in Robot Framework data
    return "[" + (step === "" ? "${EMPTY}" : String(step).replace(/[\\[\]]/g, "\\$&").replace(/[$@&%](?=\{)/g, "\\$&")
      .replace(/\n/g, "\\n").replace(/\r/g, "\\r").replace(/\t/g, "\\t").replace(UNSAFE, code)
      .replace(/^ | $/g, "${SPACE}").replace(/ (?= )/g, " \\")) + "]";
  }

  function codeStep(step) { return "[" + JSON.stringify(step).replace(UNSAFE, code) + "]"; }

  var FORMATS = {
    Robot: function (root, steps) { return root + steps.map(robotStep).join(""); },
    JSONPath: function (root, steps) {
      return "$" + steps.map(function (s) { return /^[A-Za-z_]\w*$/.test(s) ? "." + s : codeStep(s); }).join("");
    },
    Python: function (root, steps) {
      var name = root.slice(2, -1);
      return (/^[A-Za-z_][\w.()]*$/.test(name) ? name : "data") + steps.map(codeStep).join("");
    }
  };

  function copy(text, button) {
    function done(ok) {
      var label = button.getAttribute("data-label") || button.textContent;
      button.setAttribute("data-label", label);
      button.style.minWidth = button.offsetWidth + "px";  // the buttons next to it must not move
      button.textContent = ok ? "Copied!" : "Copy failed";
      clearTimeout(button.timer);
      button.timer = setTimeout(function () {
        button.textContent = button.getAttribute("data-label");
        button.removeAttribute("data-label");
        button.style.minWidth = "";
      }, 1200);
    }
    function old() {
      // The clipboard API is not available when the log is opened over plain http, as on many CI servers
      var area = make("textarea");
      area.value = text;
      area.style.cssText = "position:fixed;top:0;opacity:0";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { /* reported by the button */ }
      area.remove();
      button.focus({preventScroll: true});
      done(ok);
    }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(function () { done(true); }, old);
    else old();
  }

  function view(box) {
    var root = box.getAttribute("data-root");
    var text = box.querySelector("pre").textContent;
    var lines = parse(text);
    var rows = [], selected = 0, hits = [], current = -1, timer;

    var search = make("input"), count = make("span", "jl-count", "No Result");
    var prev = make("button", "", "\u2039"), next = make("button", "", "\u203a");
    var crumbs = make("div", "jl-crumbs"), path = make("span", "jl-path");
    var scroll = make("button", "", "Scroll \u21d4"), guides = make("button", "", "Guides \u00a6");
    var copyJson = make("button", "", "Copy JSON"), copyPath = make("button", "", "Copy Path as Robot");
    var copyValue = make("button", "", "Copy Value"), scope = make("select");
    var foldAll = make("button", "jl-foldall", "Fold All"), useRegex = make("button", "jl-regex", ".*");
    var format = make("select"), code = make("div", "jl-code jl-guides"), list = make("div", "jl-lines");
    search.type = "text";
    search.placeholder = "search...";
    search.setAttribute("aria-label", "Search JSON");
    count.setAttribute("aria-live", "polite");
    prev.title = "Previous result (Shift+Enter)";
    next.title = "Next result (Enter)";
    scroll.title = "Scroll long lines sideways, or wrap them";
    guides.title = "Show or hide indent guides";
    format.setAttribute("aria-label", "Path format");
    code.tabIndex = 0;
    scope.setAttribute("aria-label", "Search in");
    ["All", "Keys", "Values"].forEach(function (name) { add(scope, make("option", "", name)); });
    copyValue.title = "Copy the value of the selected line. Text is copied without quotes.";
    Object.keys(FORMATS).forEach(function (name) { add(format, make("option", "", name)); });

    function group(cls) {
      var node = make("span", "jl-group " + cls);
      for (var i = 1; i < arguments.length; i++) node.appendChild(arguments[i]);
      return node;
    }

    // Adds the text of a line, with the search results in it marked
    function fill(row, i) {
      var m = lines[i].m, value = m[4], body = make("span"), at = 0;
      var type = value[0] === '"' ? "jl-str" : /^(true|false|null)$/.test(value) ? "jl-lit" : /^[-\dNI]/.test(value) ? "jl-num" : "";
      var marks = lines[i].hits || [];
      [["jl-in", m[1]], ["jl-key", m[2]], ["", m[3]], [type, value], ["", m[5]]].forEach(function (part) {
        if (!part[1]) return;
        var span = make("span", part[0]), end = at + part[1].length;
        marks.forEach(function (h) {
          var a = Math.max(h.start, at), b = Math.min(h.end, end);
          if (a >= b) return;
          add(span, document.createTextNode(lines[i].raw.slice(at, a)), make("mark", h === hits[current] ? "jl-now" : "", lines[i].raw.slice(a, b)));
          at = b;
        });
        add(span, document.createTextNode(lines[i].raw.slice(at, end)));
        at = end;
        body.appendChild(span);
      });
      row.textContent = "";
      if (lines[i].end) {
        var isList = value === "[", size = lines[i].size;
        // Added by the style sheet, so that it is never part of copied text
        body.setAttribute("data-more", " " + size + (isList ? " item" : " key") + (size === 1 ? " " : "s ") + (isList ? "]" : "}") + lines[lines[i].end].m[5]);
        add(row, make("i", "jl-arrow"));
      }
      row.appendChild(body);
    }

    // The browser skips blocks that are out of view, so it must be told how high they are
    function measure(block) {
      var hidden = block.querySelectorAll(".jl-hide").length;
      // Without this, empty blocks pile up in view, and unfolding them all at once is slow
      block.classList.toggle("jl-hide", hidden === block.children.length);
      block.style.containIntrinsicHeight = (block.children.length - hidden) * 18 + "px";
    }

    // Shows and hides the lines of a range after something in it was folded or unfolded
    function refresh(from, to) {
      for (var i = from, until = -1; i <= to; i++) {
        var hide = i <= until;
        rows[i].classList.toggle("jl-hide", hide);
        rows[i].classList.toggle("jl-folded", !!lines[i].folded);
        if (!hide && lines[i].folded) until = lines[i].end;
      }
      for (var b = Math.floor(from / BLOCK); b <= Math.floor(to / BLOCK); b++) measure(list.children[b]);
      foldAll.textContent = anyFolded() ? "Unfold All" : "Fold All";
    }

    function anyFolded() { return lines.some(function (line) { return line.folded; }); }

    function foldEvery(fold) {
      // The outermost one stays open, so that its keys are visible
      lines.forEach(function (line, i) { if (line.end) line.folded = fold && i > 0; });
      refresh(0, lines.length - 1);
    }

    // Unfolds everything around a line
    function unfoldTo(i) {
      var top = -1;
      for (var up = lines[i].same !== undefined ? lines[i].same : lines[i].up; up >= 0; up = lines[up].up) {
        if (!lines[up].folded) continue;
        lines[up].folded = false;
        top = up;
      }
      if (top >= 0) refresh(top, lines[top].end);
    }

    function valueOf(i) {
      if (lines[i].same !== undefined) i = lines[i].same;
      var line = lines[i], value = line.m[4], indent = line.m[1].length;
      if (!line.end) return value[0] === '"' ? JSON.parse(value) : value;
      return [value].concat(lines.slice(i + 1, line.end).map(function (l) { return l.raw.slice(indent); }), lines[line.end].m[4]).join("\n");
    }

    function steps(i) {
      var found = [];
      for (; lines[i].up >= 0; i = lines[i].up) found.unshift({line: i, step: lines[i].step});
      return found;
    }

    function showPath() {
      var name = format.value;
      path.textContent = FORMATS[name](root, steps(selected).map(function (s) { return s.step; }));
      copyPath.textContent = "Copy Path as " + name;
      clearTimeout(copyPath.timer);
      copyPath.removeAttribute("data-label");
      copyPath.style.minWidth = "";
    }

    function select(i) {
      rows[selected].classList.remove("jl-on");
      rows[i].classList.add("jl-on");
      // A closing bracket has the same path as its opening one
      selected = i;
      if (lines[i].same !== undefined) i = lines[i].same;
      crumbs.textContent = "";
      [{line: 0, step: root.slice(2).replace("}", "")}].concat(steps(i)).forEach(function (s, n) {
        if (n) add(crumbs, make("i", "", "\u203a"));
        var crumb = make("button", "", typeof s.step === "number" ? "[" + s.step + "]" : s.step === "" ? '""' : s.step);
        crumb.onclick = function () { select(s.line); reveal(s.line); };
        add(crumbs, crumb);
      });
      var row = selected;
      selected = i;
      showPath();
      selected = row;
    }

    // Scrolls only inside the viewer, so the log page does not jump
    function reveal(i, mark) {
      unfoldTo(i);
      var area = code.getBoundingClientRect(), row = rows[i].getBoundingClientRect();
      if (row.top < area.top || row.bottom > area.bottom) code.scrollTop += row.top - area.top - code.clientHeight / 2;
      if (!mark) return;
      var gutter = parseFloat(getComputedStyle(rows[i], "::before").width) + 10;
      var spot = mark.getBoundingClientRect();
      if (spot.left < area.left + gutter || spot.right > area.left + code.clientWidth) code.scrollLeft += spot.left - area.left - code.clientWidth / 2;
    }

    function go(to) {
      if (!hits.length) return;
      var before = hits[current];
      current = (to + hits.length) % hits.length;
      var hit = hits[current];
      if (before) fill(rows[before.line], before.line);
      fill(rows[hit.line], hit.line);
      count.textContent = current + 1 + "/" + hits.length;
      select(hit.line);
      reveal(hit.line, rows[hit.line].querySelector(".jl-now"));
    }

    function find() {
      clearTimeout(timer);
      timer = null;
      var old = hits, word = search.value, regex, wrong = false;
      if (useRegex.getAttribute("aria-pressed") !== "true") word = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      try { regex = new RegExp(word, "gi"); } catch (e) { wrong = true; }
      hits = [];
      current = -1;
      old.forEach(function (h) { lines[h.line].hits = null; });
      if (word && !wrong) {
        lines.forEach(function (line, i) {
          // The indent is not searched
          var from = line.m[1].length, to = line.raw.length, key = (line.m[2] || "").length;
          if (scope.value === "Keys") to = from + key;
          if (scope.value === "Values") {
            if (/^[{}[\]]/.test(line.m[4])) return;
            from += key + (line.m[3] || "").length;
            to = from + line.m[4].length;
          }
          for (var m of line.raw.slice(from, to).matchAll(regex)) {
            if (!m[0]) continue;  // a pattern such as a* also matches nothing
            var hit = {line: i, start: from + m.index, end: from + m.index + m[0].length};
            (line.hits = line.hits || []).push(hit);
            hits.push(hit);
          }
        });
      }
      new Set(old.concat(hits).map(function (h) { return h.line; })).forEach(function (i) { fill(rows[i], i); });
      count.textContent = wrong ? "Invalid regex" : "No Result";
      go(0);
    }

    var longest = 0;
    lines.forEach(function (line, i) {
      var row = make("div", "jl-row");
      row.setAttribute("data-n", i + 1);
      fill(row, i);
      rows.push(row);
      if (i % BLOCK === 0) list.appendChild(make("div", "jl-block"));
      list.lastChild.appendChild(row);
      // Chinese, Japanese and Korean characters are twice as wide
      longest = Math.max(longest, line.raw.length + (line.raw.match(/[\u1100-\uffff]/g) || []).length);
    });
    list.childNodes.forEach(measure);
    // Lines in skipped blocks do not make the list wider by themselves. The rest is for the text after a folded line.
    code.style.setProperty("--jl-longest", longest + 20 + "ch");
    code.style.setProperty("--jl-gutter", "calc(" + Math.max(3, String(lines.length).length) + "ch + 30px)");

    list.onclick = function (event) {
      var row = event.target.closest(".jl-row");
      if (row && event.target.className === "jl-arrow") {
        var i = row.getAttribute("data-n") - 1;
        lines[i].folded = !lines[i].folded;
        refresh(i, lines[i].end);
        return;
      }
      // Dragging to select text is not a click on a line
      if (row && getSelection().isCollapsed) select(row.getAttribute("data-n") - 1);
    };
    search.oninput = function () { clearTimeout(timer); timer = setTimeout(find, 150); };
    search.onkeydown = function (event) {
      if (event.key !== "Enter") return;
      event.preventDefault();
      if (timer) find();
      else go(current + (event.shiftKey ? -1 : 1));
    };
    scope.onchange = find;
    useRegex.title = "Use a regular expression";
    useRegex.setAttribute("aria-label", "Use a regular expression");
    useRegex.setAttribute("aria-pressed", "false");
    useRegex.onclick = function () {
      useRegex.setAttribute("aria-pressed", String(useRegex.getAttribute("aria-pressed") !== "true"));
      find();
    };
    foldAll.onclick = function () { foldEvery(!anyFolded()); };
    copyValue.onclick = function () { copy(valueOf(selected), copyValue); };
    prev.onclick = function () { go(current - 1); };
    next.onclick = function () { go(current + 1); };
    prev.setAttribute("aria-label", "Previous result");
    next.setAttribute("aria-label", "Next result");
    scroll.onclick = function () {
      var wrap = code.classList.toggle("jl-wrap");
      scroll.textContent = wrap ? "Wrap \u21b5" : "Scroll \u21d4";
    };
    guides.setAttribute("aria-pressed", "true");
    guides.onclick = function () {
      var on = code.classList.toggle("jl-guides");
      guides.classList.toggle("jl-off", !on);
      guides.setAttribute("aria-pressed", String(on));
    };
    format.onchange = function () { select(selected); };
    copyJson.onclick = function () { copy(text, copyJson); };
    copyPath.onclick = function () { copy(path.textContent, copyPath); };

    var top = add(make("div", "jl-bar"), make("b", "jl-title", box.getAttribute("data-title")), make("span", "", lines.length + (lines.length === 1 ? " line" : " lines") + (box.hasAttribute("data-masked") ? ", " + box.getAttribute("data-masked") + " masked" : "")),
      group("jl-search", search, useRegex, scope, count, prev, next), group("jl-end", foldAll), group("", scroll, guides, copyJson));
    var where = add(make("div", "jl-bar"), crumbs, path,
      group("", copyValue), group("", copyPath, add(make("span", "jl-pick", "\u25be"), format)));
    box.textContent = "";
    add(box, top, where, add(code, list));
    select(0);
  }

  start();
  // In case the log runs the script before the message is on the page
  setTimeout(start, 0);
})();
