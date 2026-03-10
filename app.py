import builtins
import ast
import contextlib
import io
import inspect
import traceback
import keyword
import multiprocessing
import random
import textwrap
import tkinter as tk
import tokenize
from tkinter import messagebox, ttk
from tkinter import simpledialog


def _safe_signature(obj: object) -> str:
    try:
        return str(inspect.signature(obj))
    except (TypeError, ValueError):
        return "(...)"


def _get_doc(obj: object) -> str:
    doc = inspect.getdoc(obj) or ""
    return doc


def _wrap(s: str, width: int = 96) -> str:
    if not s:
        return ""
    lines = []
    for paragraph in s.split("\n\n"):
        paragraph = paragraph.strip("\n")
        if not paragraph:
            lines.append("")
            continue
        lines.extend(textwrap.fill(paragraph, width=width).splitlines())
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _make_scrolled_listbox(parent: tk.Misc, *, height: int, width: int) -> tuple[ttk.Frame, tk.Listbox]:
    frame = ttk.Frame(parent)
    y = ttk.Scrollbar(frame, orient=tk.VERTICAL)
    lb = tk.Listbox(frame, height=height, width=width, exportselection=False, yscrollcommand=y.set)
    y.configure(command=lb.yview)
    lb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    y.pack(side=tk.RIGHT, fill=tk.Y)
    return frame, lb


def _make_scrolled_text(
    parent: tk.Misc,
    *,
    wrap: str = tk.WORD,
    height: int | None = None,
    readonly: bool = False,
    font: tuple[str, int] | None = None,
    bg: str | None = None,
    fg: str | None = None,
    insertbackground: str | None = None,
    selectbackground: str | None = None,
) -> tuple[ttk.Frame, tk.Text]:
    frame = ttk.Frame(parent)
    y = ttk.Scrollbar(frame, orient=tk.VERTICAL)
    x = ttk.Scrollbar(frame, orient=tk.HORIZONTAL)
    text = tk.Text(
        frame,
        wrap=wrap,
        yscrollcommand=y.set,
        xscrollcommand=x.set,
        height=height,
    )
    if font is not None:
        text.configure(font=font)
    if bg is not None:
        text.configure(bg=bg)
    if fg is not None:
        text.configure(fg=fg)
    if insertbackground is not None:
        text.configure(insertbackground=insertbackground)
    if selectbackground is not None:
        text.configure(selectbackground=selectbackground)
    if readonly:
        text.configure(state=tk.NORMAL)
    y.configure(command=text.yview)
    x.configure(command=text.xview)
    text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    y.pack(side=tk.RIGHT, fill=tk.Y)
    x.pack(side=tk.BOTTOM, fill=tk.X)
    return frame, text


def _text_set(text: tk.Text, value: str) -> None:
    state = str(text.cget("state"))
    if state == "disabled":
        text.configure(state=tk.NORMAL)
    text.delete("1.0", tk.END)
    text.insert(tk.END, value)
    if state == "disabled":
        text.configure(state=tk.DISABLED)


def _dedupe_preserve(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in items:
        if x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out


def _text_set_tagged(text: tk.Text, parts: list[tuple[str, str]]) -> None:
    state = str(text.cget("state"))
    if state == "disabled":
        text.configure(state=tk.NORMAL)
    text.delete("1.0", tk.END)
    for chunk, tag in parts:
        if not chunk:
            continue
        text.insert(tk.END, chunk, tag)
    if state == "disabled":
        text.configure(state=tk.DISABLED)


BUILTIN_CATEGORY_ORDER: list[str] = [
    "All",
    "Basics",
    "I/O",
    "Numbers",
    "Text",
    "Collections",
    "Iteration",
    "Functional",
    "Types & Introspection",
    "Exceptions",
    "Objects",
    "Execution",
    "Other",
]


BUILTIN_CATEGORY_HINTS: dict[str, set[str]] = {
    "Basics": {
        "help",
        "dir",
        "id",
        "repr",
        "str",
        "format",
        "print",
        "input",
        "globals",
        "locals",
    },
    "I/O": {"print", "input", "open"},
    "Numbers": {
        "abs",
        "round",
        "pow",
        "divmod",
        "sum",
        "min",
        "max",
        "bin",
        "oct",
        "hex",
        "int",
        "float",
        "complex",
    },
    "Text": {"str", "chr", "ord", "ascii", "format"},
    "Collections": {
        "len",
        "sorted",
        "reversed",
        "list",
        "tuple",
        "set",
        "frozenset",
        "dict",
        "bytes",
        "bytearray",
        "memoryview",
        "slice",
    },
    "Iteration": {"iter", "next", "range", "enumerate", "zip"},
    "Functional": {"map", "filter", "reduce", "any", "all"},
    "Types & Introspection": {
        "type",
        "isinstance",
        "issubclass",
        "callable",
        "hasattr",
        "getattr",
        "setattr",
        "delattr",
        "vars",
    },
    "Exceptions": {"Exception", "BaseException"},
    "Objects": {"object", "property", "super"},
    "Execution": {"eval", "exec", "compile", "__import__", "breakpoint"},
}


def _build_quiz_bank() -> list[dict[str, object]]:
    bank: list[dict[str, object]] = []

    bank.extend(
        [
            {
                "question": "Which built-in returns the number of items in a container?",
                "choices": ["count", "len", "size", "items"],
                "answer": "len",
                "explain": "Use len(x) for sequences/collections that implement length.",
            },
            {
                "question": "Which built-in converts an iterable of pairs into a dict?",
                "choices": ["dict", "map", "tuple", "set"],
                "answer": "dict",
                "explain": "dict([('a', 1), ('b', 2)]) builds a dictionary.",
            },
            {
                "question": "Which built-in checks whether any value is True?",
                "choices": ["any", "all", "bool", "truth"],
                "answer": "any",
                "explain": "any(iterable) returns True if at least one element is truthy.",
            },
            {
                "question": "Which standard library module is best for filesystem paths?",
                "choices": ["paths", "ospath", "pathlib", "fs"],
                "answer": "pathlib",
                "explain": "pathlib.Path is the modern, cross-platform API.",
            },
            {
                "question": "Which function from json turns JSON text into Python objects?",
                "choices": ["json.dumps", "json.loads", "json.decode", "json.parse"],
                "answer": "json.loads",
                "explain": "loads = load string. dumps = dump string.",
            },
            {
                "question": "Which module provides regex matching/searching?",
                "choices": ["regex", "re", "match", "text"],
                "answer": "re",
                "explain": "The standard library regex module is named re.",
            },
            {
                "question": "What does zip([1,2],[3,4,5]) return when converted to list?",
                "choices": [
                    "[(1, 3), (2, 4)]",
                    "[(1, 3), (2, 4), (None, 5)]",
                    "[(1, 3), (2, 4), (2, 5)]",
                    "It raises an error",
                ],
                "answer": "[(1, 3), (2, 4)]",
                "explain": "zip stops at the shortest iterable.",
            },
            {
                "question": "Which built-in is safest to use for parsing numbers from user input?",
                "choices": ["eval", "exec", "int", "compile"],
                "answer": "int",
                "explain": "int('123') parses digits safely; eval/exec run arbitrary code.",
            },
            {
                "question": "Which is True about map()?",
                "choices": [
                    "map returns a list",
                    "map returns an iterator (lazy)",
                    "map sorts values",
                    "map only works on numbers",
                ],
                "answer": "map returns an iterator (lazy)",
                "explain": "In Python 3, map() is lazy; use list(map(...)) to realize it.",
            },
            {
                "question": "Which function compares floats for near-equality?",
                "choices": ["math.equal", "math.isclose", "round", "float.close"],
                "answer": "math.isclose",
                "explain": "math.isclose(a, b) is designed for float comparisons.",
            },
            {
                "question": "Which collections type is best for fast appends/pops on both ends?",
                "choices": ["list", "tuple", "deque", "set"],
                "answer": "deque",
                "explain": "collections.deque is optimized for O(1) append/pop from both ends.",
            },
            {
                "question": "What does bool([]) evaluate to?",
                "choices": ["True", "False", "None", "Error"],
                "answer": "False",
                "explain": "Empty containers are falsy in Python.",
            },
            {
                "question": "Which json function creates JSON text from a Python dict?",
                "choices": ["json.loads", "json.dumps", "json.load", "json.dump"],
                "answer": "json.dumps",
                "explain": "dumps = dump string; loads = load string.",
            },
        ]
    )

    for fname in sorted(BUILTIN_EXAMPLES.keys()):
        bank.append(
            {
                "question": f"Which built-in is demonstrated by this example?\n\n{BUILTIN_EXAMPLES[fname]}",
                "choices": [fname, "map", "len", "sorted"],
                "answer": fname,
                "explain": f"The snippet calls {fname}(...).",
            }
        )

    for fname, note in BUILTIN_NOTES.items():
        bank.append(
            {
                "question": f"Which built-in matches this note?\n\n{note}",
                "choices": [fname, "len", "print", "range"],
                "answer": fname,
                "explain": "This note is a common pitfall/behavior for the built-in.",
            }
        )

    std_mod_choices = ["math", "random", "datetime", "pathlib", "json", "re", "itertools", "collections", "functools"]
    for lesson in STDLIB_LESSONS:
        title = str(lesson["title"])
        root = title.split()[0]
        mod_guess = root.split("/")[0]
        if mod_guess not in std_mod_choices:
            std_mod_choices.append(mod_guess)

        topics = lesson["topics"]
        for tname, desc, _example in topics:  # type: ignore[misc]
            tname_s = str(tname)
            guessed = tname_s.split(".")[0]
            choices = [guessed, "math", "json", "re"]
            uniq: list[str] = []
            for c in choices:
                if c not in uniq:
                    uniq.append(c)
            while len(uniq) < 4:
                cand = random.choice(std_mod_choices)
                if cand not in uniq:
                    uniq.append(cand)

            bank.append(
                {
                    "question": f"Which module does this come from?\n\n{tname_s}\n\nHint: {desc}",
                    "choices": uniq[:4],
                    "answer": guessed,
                    "explain": f"{tname_s} is part of the {guessed} module.",
                }
            )

    concept_qs: list[tuple[str, list[str], str, str]] = [
        (
            "What is the result of 3 * 'ab'?",
            ["'ababab'", "TypeError", "'ab3'", "3ab"],
            "'ababab'",
            "Strings support repetition with *.",
        ),
        (
            "What is the result of [1, 2] + [3]?",
            ["[1, 2, 3]", "[4, 2]", "TypeError", "[1, 2]"],
            "[1, 2, 3]",
            "Lists concatenate with +.",
        ),
        (
            "Which keyword defines a function?",
            ["func", "def", "lambda", "function"],
            "def",
            "Functions are defined using def name(...):",
        ),
        (
            "Which statement handles exceptions?",
            ["try/except", "if/else", "match/case", "for/in"],
            "try/except",
            "Use try/except to catch exceptions.",
        ),
        (
            "Which data type is immutable?",
            ["list", "dict", "tuple", "set"],
            "tuple",
            "Tuples are immutable; lists/dicts/sets are mutable.",
        ),
        (
            "Which comprehension builds a list?",
            ["{x for x in xs}", "(x for x in xs)", "[x for x in xs]", "<x for x in xs>"],
            "[x for x in xs]",
            "Square brackets create a list comprehension.",
        ),
        (
            "What is the output of: print(type(None).__name__)",
            ["None", "NoneType", "null", "nil"],
            "NoneType",
            "The type of None is NoneType.",
        ),
        (
            "Which operator tests value equality?",
            ["=", "==", "is", "=>"],
            "==",
            "== compares values; is compares identity.",
        ),
        (
            "What does 'is' test?",
            ["Value equality", "Identity (same object)", "Ordering", "Membership"],
            "Identity (same object)",
            "is checks whether two references point to the same object.",
        ),
        (
            "Which keyword creates a generator that yields values lazily?",
            ["yield", "return", "await", "pass"],
            "yield",
            "yield turns a function into a generator.",
        ),
        (
            "Which built-in turns an iterator into a list?",
            ["list", "tuple", "set", "dict"],
            "list",
            "list(it) consumes an iterator and collects items.",
        ),
        (
            "Which method adds an item to the end of a list?",
            ["add", "append", "push", "insert"],
            "append",
            "Use lst.append(x) to add to the end.",
        ),
        (
            "Which statement stops a loop early?",
            ["stop", "break", "return", "end"],
            "break",
            "break exits the nearest loop.",
        ),
        (
            "Which keyword skips to the next loop iteration?",
            ["skip", "continue", "next", "pass"],
            "continue",
            "continue jumps to the next iteration.",
        ),
        (
            "Which built-in creates an iterator of indices and items?",
            ["zip", "enumerate", "range", "iter"],
            "enumerate",
            "enumerate(iterable) yields (index, value) pairs.",
        ),
        (
            "Which module is used for JSON?",
            ["json", "yaml", "pickle", "marshal"],
            "json",
            "The standard module is json.",
        ),
    ]

    for q, choices, ans, exp in concept_qs:
        bank.append({"question": q, "choices": choices, "answer": ans, "explain": exp})

    expanded: list[dict[str, object]] = []
    for i in range(6):
        for q in bank:
            expanded.append(q)

    seen: set[str] = set()
    unique: list[dict[str, object]] = []
    for q in expanded:
        key = str(q.get("question", ""))
        if key in seen:
            continue
        seen.add(key)
        unique.append(q)
    return unique


TUTORIALS: list[dict[str, str]] = [
    {
        "title": "1. Getting started: Python as a language",
        "text": "Python is an interpreted, high-level language focused on readability. You work with values (objects), names (variables), and expressions.\n\nHow to think in Python:\n- Values live in memory as objects\n- Names (variables) refer to objects\n- Expressions produce values\n- Statements do actions (assignment, control flow, definitions)\n\nKey ideas:\n- Everything is an object\n- Indentation defines blocks\n- Dynamic typing: names can point to any type\n- Strong typing: operations must make sense for types\n\nMini checklist when reading code:\n- What are the inputs?\n- What types are they?\n- What does each line produce or change?\n- What is returned / printed?",
        "code": "x = 10\nprint('x:', x, 'type:', type(x))\n\nx = 'now a string'\nprint('x:', x, 'type:', type(x))\n\n# Names refer to objects\na = [1, 2, 3]\nb = a\nb.append(4)\nprint('a:', a)\nprint('b:', b)\n\n# Python is strong-typed: incompatible operations raise errors\ntry:\n    print('3' + 4)\nexcept TypeError as e:\n    print('TypeError:', e)\n",
    },
    {
        "title": "2. Variables, types, and operators",
        "text": "Common built-in types: int, float, bool, str, list, tuple, dict, set, NoneType.\n\nOperators:\n- Arithmetic: +  -  *  /  //  %  **\n- Comparisons: ==  !=  <  <=  >  >=\n- Boolean: and / or / not\n- Membership: in / not in\n- Identity: is / is not\n\nImportant:\n- Use == for value equality (do these values compare equal?)\n- Use is for identity (are these literally the same object?)\n\nTip: If you ever wonder what something is, print type() and repr().",
        "code": "a = 3\nb = 2\nprint('a+b=', a + b)\nprint('a/b=', a / b)\nprint('a//b=', a // b)\nprint('a%b=', a % b)\nprint('a**b=', a ** b)\n\nprint(\"'ab'*3=\", 'ab' * 3)\nprint(\"'a' in 'cat'=\", 'a' in 'cat')\n\nx = [1, 2]\ny = [1, 2]\nprint('x == y:', x == y)\nprint('x is y:', x is y)\n\nz = x\nprint('x is z:', x is z)\n\nprint('None is None:', None is None)\n",
    },
    {
        "title": "3. Strings",
        "text": "Strings are immutable sequences of Unicode characters.\n\nCore operations:\n- Indexing: s[0], s[-1]\n- Slicing: s[start:stop:step]\n- Methods: split/join/replace/strip/lower/upper/find\n\nImmutability matters:\n- Methods return a new string (the original does not change).\n\nFormatting (preferred):\n- f-strings: f\"{name}\"\n\nDebugging tip:\n- Use repr(s) to see hidden characters like \\n and \\t.",
        "code": "s = ' Hello, World! '\nprint('raw:', repr(s))\nprint('strip+lower:', s.strip().lower())\n\nprint('index:', 'Python'[0], 'Python'[-1])\nprint('slice:', 'Python'[1:4])\n\nparts = 'a,b,c'.split(',')\nprint('split:', parts)\nprint('join:', '-'.join(parts))\n\nname = 'Ada'\nage = 20\nprint(f'Hello {name}, age={age}, len(name)={len(name)}')\nprint('replace:', 'banana'.replace('na', 'NA'))\n",
    },
    {
        "title": "4. Collections: list, tuple, dict, set",
        "text": "Lists are ordered and mutable. Tuples are ordered and immutable. Dicts map keys to values. Sets hold unique items (unordered).\n\nWhen to use what:\n- list: keep order, need to add/remove/modify\n- tuple: fixed-size record (safe as dict keys if elements are hashable)\n- dict: fast lookup by key; preserves insertion order (Py 3.7+)\n- set: membership tests and unique items\n\nCommon operations:\n- list: append, extend, pop, sort\n- dict: d[k] = v, get, items, keys, values\n- set: add, remove/discard, union/intersection\n\nTip: If you need both index and value while looping, use enumerate(...).",
        "code": "lst = [3, 1, 2]\nlst.append(4)\nprint('list:', lst)\nprint('sorted:', sorted(lst))\nprint('pop:', lst.pop())\nprint('after pop:', lst)\n\ntup = (1, 2, 3)\nprint('tuple:', tup, 'len=', len(tup))\n\nd = {'a': 1, 'b': 2}\nd['c'] = 3\nprint('dict:', d)\nprint('get missing:', d.get('missing', 0))\nfor k, v in d.items():\n    print(k, '->', v)\n\nst = set([1, 1, 2, 3])\nst.add(5)\nprint('set:', st)\nprint('intersection:', st.intersection({2, 3, 99}))\n\nfor i, v in enumerate(['x', 'y', 'z']):\n    print(i, v)\n",
    },
    {
        "title": "5. Control flow: if, for, while, match",
        "text": "Use if/elif/else for decisions. Use for loops to iterate over sequences/iterators. while loops repeat until a condition is false. match/case (3.10+) supports structural pattern matching.\n\nPractical tips:\n- Prefer for-loops when you can (clearer than manual indexing)\n- Use enumerate(...) for (index, value) pairs\n- Use break/continue carefully (avoid hidden jumps)\n- match is great for simple command dispatch\n\nCommon loop patterns:\n- for x in items: ...\n- for i in range(n): ...\n- while condition: ...\n- while True: ... with breaks",
        "code": "x = 7\nif x % 2 == 0:\n    print('even')\nelif x % 3 == 0:\n    print('divisible by 3')\nelse:\n    print('odd')\n\nfor i, ch in enumerate('abc'):\n    print('index', i, 'char', ch)\n\ncount = 0\nwhile True:\n    count += 1\n    if count == 2:\n        continue\n    if count >= 4:\n        break\n    print('count=', count)\n\ncmd = 'start'\nmatch cmd:\n    case 'start':\n        print('starting...')\n    case 'stop':\n        print('stopping...')\n    case _:\n        print('unknown')\n",
    },
    {
        "title": "6. Functions: def, parameters, return",
        "text": "Functions package reusable logic.\n\nWhy functions matter:\n- Reduce repetition\n- Give names to ideas\n- Make testing easier\n\nParameter patterns:\n- Defaults: def f(x=10)\n- *args collects extra positional args\n- **kwargs collects extra keyword args\n- Keyword arguments improve readability\n\nReturn values:\n- return <value> gives a result to the caller\n- return with no value returns None\n\nTip: Keep functions small; let them do one job.",
        "code": "def add(a, b=0):\n    return a + b\n\nprint('add:', add(2, 3))\nprint('add default:', add(5))\nprint('add keywords:', add(a=10, b=20))\n\ndef describe(*args, **kwargs):\n    return {'args': args, 'kwargs': kwargs}\n\nprint(describe(1, 2, x=10, y=20))\n\ndef safe_div(a, b):\n    if b == 0:\n        return None\n    return a / b\n\nprint('safe_div:', safe_div(10, 2), safe_div(10, 0))\n",
    },
    {
        "title": "7. Errors and exceptions",
        "text": "Exceptions represent errors or unusual conditions. Handle them with try/except, optionally else/finally.\n\nGuidelines:\n- Prefer catching specific exceptions (ValueError, KeyError, OSError, ...)\n- Use else for code that should run only when no exception happened\n- Use finally for cleanup (closing resources, releasing locks)\n- Don’t hide bugs with a blanket except Exception unless you log/raise\n\nRaising your own exceptions:\n- Use raise ValueError('message') for invalid inputs\n\nTip: If you must catch Exception, re-raise after logging in real projects.",
        "code": "def parse_int(s: str) -> int | None:\n    try:\n        return int(s)\n    except ValueError:\n        return None\n\nprint(parse_int('123'), parse_int('x'))\n\n# Demonstrate else/finally\ntry:\n    nums = [1, 2, 3]\n    x = nums[1]\nexcept IndexError as e:\n    print('IndexError:', e)\nelse:\n    print('no error, got:', x)\nfinally:\n    print('cleanup runs')\n\n# Raising your own exception\ndef mean(nums: list[float]) -> float:\n    if not nums:\n        raise ValueError('mean() needs at least one number')\n    return sum(nums) / len(nums)\n\ntry:\n    print(mean([]))\nexcept ValueError as e:\n    print('ValueError:', e)\n",
    },
    {
        "title": "8. Comprehensions and generators",
        "text": "Comprehensions are concise ways to build collections. Generators produce values lazily (memory efficient).\n\nComprehension patterns:\n- [expr for x in xs if cond] (list)\n- {expr for x in xs} (set)\n- {k: v for k, v in items} (dict)\n\nGenerators:\n- (expr for x in xs) produces items on demand\n- yield in functions creates generators\n\nTip: Prefer generators for large streams of data.",
        "code": "squares = [x * x for x in range(5)]\nprint('list comp:', squares)\n\n# Comprehension with condition\nevens = [x for x in range(10) if x % 2 == 0]\nprint('evens:', evens)\n\n# Dict comprehension\nd = {x: x * x for x in range(5)}\nprint('dict comp:', d)\n\n# Generator expression (lazy)\ng = (x * x for x in range(5))\nprint('gen to list:', list(g))\n\ndef countdown(n: int):\n    while n > 0:\n        yield n\n        n -= 1\n\nprint('countdown:', list(countdown(5)))\n",
    },
    {
        "title": "9. Modules and imports",
        "text": "A module is a .py file. A package is a folder with modules. Use import to reuse code.\n\nImport styles:\n- import math (use math.sqrt)\n- from math import sqrt (use sqrt directly)\n- import json as js (alias)\n\nPractical guidance:\n- Prefer import module then use module.name (keeps namespaces clear)\n- Use from ... import ... for very common names (pi, Path, datetime)\n- Avoid wildcard imports: from x import * (pollutes namespace)\n\nNote: This app runs code in a separate process; imports may be restricted unless Full Python mode is enabled.",
        "code": "import math\nimport json as js\n\nprint('sqrt:', math.sqrt(9))\nprint('pi:', math.pi)\n\ndata = {'x': 1, 'y': [2, 3]}\ns = js.dumps(data, sort_keys=True)\nprint('json:', s)\n\nfrom math import prod\nprint('prod:', prod([1, 2, 3, 4]))\n",
    },
    {
        "title": "10. OOP: classes and objects",
        "text": "Classes define custom types. Instances hold state. Methods are functions that operate on instances. Use __init__ for initialization.\n\nCore vocabulary:\n- Class: blueprint (type)\n- Instance: a concrete object created from a class\n- Attribute: data stored on an instance (self.x)\n- Method: a function bound to an instance (self.method())\n\nGood practices:\n- Keep data private-ish by convention: _name\n- Implement __repr__ for helpful debugging\n- Prefer composition (objects inside objects) over deep inheritance when possible",
        "code": "class Counter:\n    def __init__(self, start: int = 0):\n        self.value = start\n\n    def inc(self, step: int = 1) -> None:\n        self.value += step\n\n    def reset(self) -> None:\n        self.value = 0\n\n    def __repr__(self) -> str:\n        return f'Counter(value={self.value})'\n\nc = Counter()\nprint(c)\nc.inc()\nc.inc(3)\nprint('after inc:', c.value)\nc.reset()\nprint('after reset:', c)\n",
    },
    {
        "title": "11. Useful stdlib: pathlib + json",
        "text": "OVERVIEW:\n- pathlib gives you Path objects for paths (cleaner than manual string paths)\n- json lets you serialize (encode) and deserialize (decode) data\n\nKEY IDEAS:\n- Use Path for joining paths and getting names/suffixes\n- Use json.dumps/loads for JSON strings\n- JSON supports basic types: dict/list/str/int/float/bool/null\n\nCOMMON MISTAKES:\n- Treating JSON like it can store any Python object (it cannot)\n- Forgetting that JSON keys must be strings\n- Mixing up dumps (to string) vs dump (to file)\n\nMINI-EXERCISES:\n- Build a 'profile' dict and encode it to JSON\n- Decode it back and access nested values\n- Create a Path and print its parts (name, suffix)",
        "code": "from pathlib import Path\nimport json\n\n# pathlib demo (no file I/O needed)\np = Path('projects') / 'python' / 'app.py'\nprint('path:', p)\nprint('name:', p.name)\nprint('suffix:', p.suffix)\nprint('parent:', p.parent)\nprint('parts:', p.parts)\n\n# json demo (in-memory)\nprofile = {\n    'name': 'Ada',\n    'skills': ['python', 'math'],\n    'active': True,\n    'score': 99,\n}\n\ns = json.dumps(profile, indent=2, sort_keys=True)\nprint('json string:')\nprint(s)\n\nloaded = json.loads(s)\nprint('loaded name:', loaded['name'])\nprint('first skill:', loaded['skills'][0])\n",
    },
    {
        "title": "12. typing: type hints and annotations",
        "text": "OVERVIEW:\nType hints (annotations) make code easier to read and maintain. They are primarily for humans and tools (linters/type checkers).\n\nKEY IDEAS:\n- Add types to parameters and return values\n- Use T | None (or Optional[T]) for optional values\n- Use list[int], dict[str, int] etc. (modern generic types)\n- Annotations are available at runtime in __annotations__\n\nCOMMON MISTAKES:\n- Thinking hints enforce types automatically (they do not)\n- Over-annotating everything (keep it helpful, not noisy)\n- Confusing 'type' with 'value' (hints describe types, not specific values)\n\nMINI-EXERCISES:\n- Write a function parse_price(s) -> float | None\n- Annotate a dict[str, int] and a list[str]\n- Print function.__annotations__",
        "code": "from typing import Callable\n\ndef greet(name: str) -> str:\n    return f'Hello {name}'\n\ndef maybe_int(s: str) -> int | None:\n    try:\n        return int(s)\n    except ValueError:\n        return None\n\ndef apply_twice(f: Callable[[int], int], x: int) -> int:\n    return f(f(x))\n\nprint(greet('Ada'))\nprint('maybe_int:', maybe_int('123'), maybe_int('x'))\n\nscores: dict[str, int] = {'Ada': 10, 'Bob': 20}\nnames: list[str] = ['Ada', 'Bob']\nprint(scores, names)\n\nprint('annotations:', greet.__annotations__)\nprint('apply_twice:', apply_twice(lambda n: n + 1, 10))\n",
    },
    {
        "title": "13. dataclasses: lightweight classes",
        "text": "OVERVIEW:\ndataclasses generate common methods for data-holding classes: __init__, __repr__, comparisons, defaults.\n\nKEY IDEAS:\n- Use @dataclass for 'record' objects\n- Fields can have defaults\n- frozen=True makes instances immutable\n- Dataclasses support ordering and equality out of the box\n\nCOMMON MISTAKES:\n- Using mutable defaults directly (use default_factory=list)\n- Putting lots of business logic into a dataclass (keep it mostly data)\n\nMINI-EXERCISES:\n- Create a User(name, score=0) dataclass\n- Add a method to bump score\n- Create a frozen Point and try to modify it (see the error)",
        "code": "from dataclasses import dataclass, field\n\n@dataclass\nclass User:\n    name: str\n    score: int = 0\n    tags: list[str] = field(default_factory=list)\n\n    def add_points(self, pts: int) -> None:\n        self.score += pts\n\nu = User('Ada')\nu.tags.append('beginner')\nu.add_points(10)\nprint(u)\n\n@dataclass(frozen=True)\nclass Point:\n    x: float\n    y: float\n\np = Point(1.5, 2.5)\nprint(p)\ntry:\n    p.x = 99\nexcept Exception as e:\n    print('cannot modify frozen dataclass:', type(e).__name__)\n",
    },
    {
        "title": "14. collections deep dive: Counter, defaultdict, deque",
        "text": "OVERVIEW:\nThe collections module adds specialized container types that solve common problems cleanly.\n\nKEY IDEAS:\n- Counter: count items quickly\n- defaultdict: provide a default value automatically for missing keys\n- deque: fast append/pop from both ends (queue/stack)\n\nCOMMON MISTAKES:\n- Forgetting Counter returns counts (ints) and supports most_common()\n- Using dict and doing if key not in dict: ... instead of defaultdict\n- Using list as a queue with pop(0) (slow) instead of deque\n\nMINI-EXERCISES:\n- Count letters in a word and print the top 2\n- Group values into lists by key using defaultdict(list)\n- Simulate a queue with deque (append + popleft)",
        "code": "from collections import Counter, defaultdict, deque\n\nword = 'banana'\nc = Counter(word)\nprint('counts:', c)\nprint('most_common(2):', c.most_common(2))\n\n# Grouping with defaultdict\ngroups = defaultdict(list)\nfor item in ['a1', 'a2', 'b1', 'a3']:\n    groups[item[0]].append(item)\nprint('groups:', dict(groups))\n\n# Queue with deque\nq = deque()\nq.append('task1')\nq.append('task2')\nprint('popleft:', q.popleft())\nprint('remaining:', list(q))\n",
    },
    {
        "title": "15. itertools: powerful iteration patterns",
        "text": "OVERVIEW:\nitertools provides fast iterator building blocks for looping patterns without creating lots of intermediate lists.\n\nKEY IDEAS:\n- islice: take a slice from an iterator\n- product: Cartesian product (nested loops)\n- combinations/permutations: choose or order elements\n- groupby: group consecutive equal items (often sort first)\n\nCOMMON MISTAKES:\n- Forgetting iterators are one-shot (once consumed, they are empty)\n- Using groupby on unsorted data and expecting global grouping\n\nMINI-EXERCISES:\n- Take the first 10 squares using islice\n- Make all pairs from two lists using product\n- Group sorted values and count group sizes",
        "code": "import itertools\n\n# islice over a generator\nsquares = (n * n for n in range(1000))\nfirst10 = list(itertools.islice(squares, 10))\nprint('first10 squares:', first10)\n\n# product = nested loops\npairs = list(itertools.product([1, 2], ['a', 'b']))\nprint('pairs:', pairs)\n\n# combinations / permutations\nprint('combinations:', list(itertools.combinations([1, 2, 3], 2)))\nprint('permutations:', list(itertools.permutations([1, 2, 3], 2)))\n\n# groupby needs consecutive items\nitems = sorted(['b', 'a', 'a', 'b', 'b', 'a'])\ncounts = [(k, len(list(g))) for k, g in itertools.groupby(items)]\nprint('group counts:', counts)\n",
    },
    {
        "title": "16. functools: decorators and partial application",
        "text": "OVERVIEW:\nfunctools provides tools for working with functions: decorators, caching, partial application, and helpers for preserving metadata.\n\nKEY IDEAS:\n- lru_cache: memoize expensive function calls\n- partial: freeze some arguments to create a new function\n- wraps: preserve the name/docstring of wrapped functions\n- reduce: fold a sequence into one value\n\nCOMMON MISTAKES:\n- Forgetting cached functions should be pure (same input -> same output)\n- Using reduce when a loop or sum() is clearer\n\nMINI-EXERCISES:\n- Cache a recursive function and compare speed\n- Create a partial function for base-2 int conversion\n- Write a small decorator that logs calls",
        "code": "import functools\n\n@functools.lru_cache(maxsize=None)\ndef fib(n: int) -> int:\n    return n if n < 2 else fib(n - 1) + fib(n - 2)\n\nprint('fib:', [fib(i) for i in range(10)])\n\n# partial application\nbase2 = functools.partial(int, base=2)\nprint('base2:', base2('1010'))\n\n# wraps demo\ndef log_calls(fn):\n    @functools.wraps(fn)\n    def wrapper(*args, **kwargs):\n        print('calling', fn.__name__, 'args=', args, 'kwargs=', kwargs)\n        return fn(*args, **kwargs)\n\n    return wrapper\n\n@log_calls\ndef add(a: int, b: int) -> int:\n    return a + b\n\nprint('add:', add(2, 3))\n",
    },
    {
        "title": "17. re: regular expressions",
        "text": "OVERVIEW:\nRegular expressions (regex) help you search, match, and transform text using patterns.\n\nKEY IDEAS:\n- Use raw strings for patterns: r'...'\n- Use search/match/findall for searching\n- Use sub for replacing\n- Use groups for extracting parts of matches\n\nCOMMON MISTAKES:\n- Forgetting to use raw strings for patterns\n- Using search instead of match for full-string matches\n- Not using groups for extracting parts of matches\n\nMINI-EXERCISES:\n- Find all numbers in a string\n- Validate a simple email address\n- Replace all whitespace with a single space",
        "code": "import re\n\ntext = 'id=123 name=ada id=456'\nprint('ids:', re.findall(r'id=(\\d+)', text))\n\n# search + groups\nm = re.search(r'name=(\\w+)', text)\nprint('name:', m.group(1) if m else None)\n\n# normalize whitespace\ns = 'too    many   spaces'\nprint(re.sub(r'\\s+', ' ', s).strip())\n\n# simple validation example (not a full RFC email validator)\nemail = 'user@example.com'\nprint('looks_like_email:', bool(re.fullmatch(r'[^@\\s]+@[^@\\s]+\\.[^@\\s]+', email)))\n",
    },
    {
        "title": "18. json: encoding/decoding data",
        "text": "OVERVIEW:\nJSON is a text format for sharing data between programs and services.\n\nKEY IDEAS:\n- dumps/loads work with strings\n- dump/load work with files\n- Only basic types are supported: dict/list/str/int/float/bool/null\n- Use indent for pretty output\n\nCOMMON MISTAKES:\n- Trying to JSON-encode custom objects directly\n- Using single quotes in JSON (JSON requires double quotes)\n- Confusing bytes vs str when sending/receiving\n\nMINI-EXERCISES:\n- Encode a nested dict to JSON and decode it back\n- Pretty-print JSON with indent\n- Sort keys for stable output",
        "code": "import json\n\ndata = {\n    'name': 'Ada',\n    'scores': [10, 20],\n    'meta': {'level': 'beginner', 'active': True},\n}\n\ns = json.dumps(data, indent=2, sort_keys=True)\nprint('json:')\nprint(s)\n\nloaded = json.loads(s)\nprint('loaded scores:', loaded['scores'])\nprint('loaded meta level:', loaded['meta']['level'])\n",
    },
    {
        "title": "19. csv: working with comma-separated values",
        "text": "OVERVIEW:\nCSV is a simple tabular text format. The csv module reads and writes it reliably (handling commas and quoting).\n\nKEY IDEAS:\n- Reader/Writer for row-based access\n- DictReader/DictWriter for header-based access\n- Use io.StringIO for in-memory CSV\n\nCOMMON MISTAKES:\n- Splitting lines by comma manually (breaks on quoted commas)\n- Forgetting newline handling on Windows when writing files (not relevant for StringIO demos)\n\nMINI-EXERCISES:\n- Read CSV into dicts and compute an average\n- Write a CSV with a header\n- Add a new computed column",
        "code": "import csv\nimport io\n\ntext = 'name,score\\nAda,10\\nBob,20\\nEve,30\\n'\n\nf = io.StringIO(text)\nrows = list(csv.DictReader(f))\nprint('rows:', rows)\n\nscores = [int(r['score']) for r in rows]\nprint('avg:', sum(scores) / len(scores))\n\nout = io.StringIO()\nw = csv.DictWriter(out, fieldnames=['name', 'score', 'passed'])\nw.writeheader()\nfor r in rows:\n    score = int(r['score'])\n    w.writerow({'name': r['name'], 'score': score, 'passed': score >= 20})\n\nprint('written csv:')\nprint(out.getvalue())\n",
    },
    {
        "title": "20. sqlite3: a database in a file (demo in-memory)",
        "text": "OVERVIEW:\nsqlite3 is an embedded SQL database built into Python. It's great for small apps and prototypes.\n\nKEY IDEAS:\n- Use ':memory:' for an in-memory DB\n- Use parameterized queries (?, ?) to avoid SQL injection\n- Commit after changes\n- Fetch results with fetchone/fetchall\n\nCOMMON MISTAKES:\n- Building SQL strings with user input (use parameters)\n- Forgetting con.commit()\n- Not closing the connection\n\nMINI-EXERCISES:\n- Create a table and insert a few rows\n- Query with a WHERE clause\n- Compute an aggregate (COUNT, AVG)",
        "code": "import sqlite3\n\ncon = sqlite3.connect(':memory:')\ncur = con.cursor()\n\ncur.execute('create table user(name text, score int)')\ncur.executemany('insert into user values(?, ?)', [('Ada', 10), ('Bob', 20), ('Eve', 30)])\ncon.commit()\n\ncur.execute('select name, score from user where score >= ? order by score desc', (20,))\nprint('>=20:', cur.fetchall())\n\ncur.execute('select count(*), avg(score) from user')\nprint('count, avg:', cur.fetchone())\n\ncon.close()\n",
    },
    {
        "title": "21. logging: structured program output",
        "text": "OVERVIEW:\nlogging is Python's standard way to write structured program output. It supports log levels, formatting, and can be turned on/off without removing code.\n\nKEY IDEAS:\n- Levels: DEBUG, INFO, WARNING, ERROR, CRITICAL\n- basicConfig sets up formatting and level\n- Use logger = logging.getLogger(__name__) in real modules\n\nCOMMON MISTAKES:\n- Using print everywhere (hard to disable/filter)\n- Logging too much at INFO (use DEBUG for noisy details)\n- Forgetting that basicConfig should be called once\n\nMINI-EXERCISES:\n- Log an info message and a warning\n- Change the level and see which messages appear\n- Add exception info with logging.exception",
        "code": "import logging\n\nlogging.basicConfig(level=logging.INFO, format='%(levelname)s:%(message)s')\n\nlogging.debug('debug (hidden at INFO)')\nlogging.info('info message')\nlogging.warning('warning message')\n\ntry:\n    1 / 0\nexcept Exception:\n    logging.exception('something went wrong')\n",
    },
    {
        "title": "22. argparse: command-line interfaces (demo parser)",
        "text": "OVERVIEW:\nargparse builds command-line interfaces (CLIs). It parses args, validates types, and generates help text.\n\nKEY IDEAS:\n- add_argument defines options and flags\n- type=... converts inputs\n- choices=[...] restricts values\n- parse_args() reads from sys.argv (we simulate with a list here)\n\nCOMMON MISTAKES:\n- Not specifying type and then having to convert later\n- Building custom parsing manually\n- Forgetting that required flags can be enforced\n\nMINI-EXERCISES:\n- Add a --mode option with choices\n- Add a positional argument\n- Try parsing invalid input and see the error",
        "code": "import argparse\n\nparser = argparse.ArgumentParser(prog='demo')\nparser.add_argument('filename')\nparser.add_argument('--name', default='world')\nparser.add_argument('--count', type=int, default=1)\nparser.add_argument('--mode', choices=['fast', 'safe'], default='safe')\n\nargs = parser.parse_args(['data.txt', '--name', 'Ada', '--count', '3', '--mode', 'fast'])\nprint('filename:', args.filename)\nprint('name:', args.name)\nprint('count:', args.count)\nprint('mode:', args.mode)\n",
    },
    {
        "title": "23. time + datetime: measuring and representing time",
        "text": "OVERVIEW:\ntime is good for measuring durations and working with timestamps. datetime is for human calendar dates and times.\n\nKEY IDEAS:\n- time.perf_counter() for benchmarking (high precision)\n- time.time() for unix timestamps\n- datetime.datetime.now() for current local datetime\n- datetime.timedelta for durations\n\nCOMMON MISTAKES:\n- Using time.time() for benchmarking (can jump)\n- Mixing timezone-aware and naive datetimes\n\nMINI-EXERCISES:\n- Measure a small loop with perf_counter\n- Add 7 days to today's date\n- Format a datetime into a string",
        "code": "import time\nimport datetime\n\nstart = time.perf_counter()\nfor _ in range(20000):\n    pass\nelapsed_ms = (time.perf_counter() - start) * 1000\nprint('elapsed_ms=', round(elapsed_ms, 3))\n\nnow = datetime.datetime.now()\nprint('now:', now)\nprint('iso:', now.isoformat(timespec='seconds'))\n\nweek_later = now + datetime.timedelta(days=7)\nprint('week_later:', week_later.strftime('%Y-%m-%d %H:%M:%S'))\n",
    },
    {
        "title": "24. decimal + fractions: exact arithmetic",
        "text": "OVERVIEW:\nFloating point (float) is fast but can be imprecise for some decimal values. decimal.Decimal is for exact decimal arithmetic. fractions.Fraction is for exact rational arithmetic.\n\nKEY IDEAS:\n- Decimal works best when you construct it from strings\n- Fractions reduce automatically to simplest form\n\nCOMMON MISTAKES:\n- Using Decimal(0.1) (inherits float imprecision)\n- Mixing Decimal and float types in the same expression\n\nMINI-EXERCISES:\n- Add 0.1 + 0.2 using float vs Decimal\n- Compute a Fraction sum and see the exact result\n- Convert a float to a Fraction and inspect",
        "code": "from decimal import Decimal\nfrom fractions import Fraction\n\nprint('float:', 0.1 + 0.2)\nprint('Decimal:', Decimal('0.1') + Decimal('0.2'))\n\nprint('Fraction:', Fraction(1, 3) + Fraction(1, 6))\n\n# Convert float to Fraction (approximation of the float value)\nprint('Fraction.from_float:', Fraction.from_float(0.1).limit_denominator(1000))\n",
    },
    {
        "title": "25. uuid + hashlib: identifiers and hashing",
        "text": "OVERVIEW:\nuuid generates unique identifiers. hashlib computes cryptographic hashes for integrity checks (not password storage by itself).\n\nKEY IDEAS:\n- uuid4() is random and commonly used\n- Hash functions: sha256, sha1 (legacy), md5 (legacy)\n- Hashes are deterministic: same input -> same output\n\nCOMMON MISTAKES:\n- Treating a hash like encryption (hash is one-way)\n- Using md5/sha1 for security-sensitive integrity\n- Hashing text without encoding to bytes\n\nMINI-EXERCISES:\n- Generate 3 uuids\n- Hash a string in two different ways (bytes vs encoded)\n- Compare hashes of similar strings",
        "code": "import uuid\nimport hashlib\n\nprint('uuids:')\nfor _ in range(3):\n    print(' ', uuid.uuid4())\n\nmsg = 'hello'\nh1 = hashlib.sha256(msg.encode('utf-8')).hexdigest()\nh2 = hashlib.sha256(b'hello').hexdigest()\nprint('hash1 == hash2:', h1 == h2)\nprint('sha256:', h1[:16])\nprint('sha256 different:', hashlib.sha256(b'hello!').hexdigest()[:16])\n",
    },
    {
        "title": "26. unittest: testing basics",
        "text": "OVERVIEW:\nunittest is Python's built-in testing framework. Tests help you catch bugs early and refactor safely.\n\nKEY IDEAS:\n- TestCase groups related tests\n- assertEqual/assertTrue/... check expectations\n- setUp/tearDown prepare and clean up\n- A test suite can be run programmatically\n\nCOMMON MISTAKES:\n- Writing tests that depend on execution order\n- Testing too many things in one test\n- Not using helpful assertion messages\n\nMINI-EXERCISES:\n- Add a test for a function that raises on invalid input\n- Add setUp to share common data\n- Make one test fail and see the report",
        "code": "import unittest\n\ndef safe_div(a: float, b: float) -> float:\n    if b == 0:\n        raise ValueError('division by zero')\n    return a / b\n\nclass TestMath(unittest.TestCase):\n    def setUp(self):\n        self.data = [1, 2, 3]\n\n    def test_add(self):\n        self.assertEqual(1 + 2, 3)\n\n    def test_safe_div(self):\n        self.assertEqual(safe_div(10, 2), 5)\n\n    def test_safe_div_raises(self):\n        with self.assertRaises(ValueError):\n            safe_div(1, 0)\n\nsuite = unittest.defaultTestLoader.loadTestsFromTestCase(TestMath)\nresult = unittest.TextTestRunner(verbosity=2).run(suite)\nprint('ok=', result.wasSuccessful())\n",
    },
    {
        "title": "27. asyncio: async programming (very small demo)",
        "text": "OVERVIEW:\nasyncio lets you write concurrent code using async/await. It's useful for I/O-bound tasks (networking, many waits).\n\nKEY IDEAS:\n- async def defines a coroutine\n- await pauses until an awaitable completes\n- asyncio.gather runs tasks concurrently\n- asyncio.run starts an event loop to run a coroutine\n\nCOMMON MISTAKES:\n- Using asyncio for CPU-bound tasks (use multiprocessing/threads instead)\n- Forgetting to await a coroutine\n- Mixing blocking code inside async functions\n\nMINI-EXERCISES:\n- Run two coroutines concurrently using gather\n- Return values from coroutines and combine them\n- Add a tiny sleep(0) to yield control",
        "code": "import asyncio\n\nasync def work(name: str) -> str:\n    await asyncio.sleep(0)\n    return f'done:{name}'\n\nasync def main():\n    results = await asyncio.gather(work('a'), work('b'), work('c'))\n    return results\n\nprint(asyncio.run(main()))\n",
    },
    {
        "title": "28. tracebacks: understanding errors",
        "text": "OVERVIEW:\nTracebacks show where an exception happened and which calls led there. Learning to read them is a superpower for debugging.\n\nKEY IDEAS:\n- The last lines show the exception type and message\n- The stack shows the call chain (most recent call last)\n- traceback.format_exc() gives you a formatted string\n\nCOMMON MISTAKES:\n- Only reading the last line and ignoring the stack\n- Missing the real root cause earlier in the traceback\n\nMINI-EXERCISES:\n- Trigger a KeyError and print the formatted traceback\n- Extract just the exception line\n- Identify which line of your code caused the failure",
        "code": "import traceback\n\ntry:\n    d = {'a': 1}\n    print(d['missing'])\nexcept Exception:\n    tb = traceback.format_exc()\n    print('last line:', tb.strip().splitlines()[-1])\n    print('--- full traceback ---')\n    print(tb)\n",
    },
    {
        "title": "29. string module: constants and helpers",
        "text": "OVERVIEW:\nThe string module includes useful constants and helpers for text processing.\n\nKEY IDEAS:\n- ascii_letters, digits, punctuation\n- whitespace constant\n- Template for simple placeholder substitution\n\nCOMMON MISTAKES:\n- Using Template for complex formatting (use f-strings instead)\n- Forgetting that Template uses $name placeholders\n\nMINI-EXERCISES:\n- Build a random-looking token using letters+digits\n- Use Template to fill in placeholders\n- Filter characters from a string using a whitelist",
        "code": "import string\nfrom string import Template\n\nprint('letters:', string.ascii_letters[:10])\nprint('digits:', string.digits)\n\n# Template substitution\nt = Template('Hello $name, score=$score')\nprint(t.substitute(name='Ada', score=42))\n\n# whitelist example\nallowed = set(string.ascii_letters + string.digits + '_')\ns = 'user-name_123!'\nclean = ''.join(ch for ch in s if ch in allowed)\nprint('clean:', clean)\n",
    },
    {
        "title": "30. Next steps (projects + practice)",
        "text": "OVERVIEW:\nLearning Python is about repetition and building things. Tutorials give you concepts; projects give you skill.\n\nKEY IDEAS:\n- Build small, finishable projects\n- Read tracebacks; debug systematically\n- Write tiny tests for critical logic\n- Use the standard library before adding dependencies\n\nCOMMON MISTAKES:\n- Starting huge projects too early\n- Copy-pasting without understanding\n- Avoiding errors instead of learning from them\n\nMINI-EXERCISES (PICK ONE):\n- CLI todo app (argparse + json)\n- Log parser (re + csv)\n- File organizer (pathlib)\n- Simple quiz game (random)\n- Mini database app (sqlite3)\n\nSuggested workflow:\n- Build the smallest version first\n- Add features one-by-one\n- Keep your code readable and tested",
        "code": "def project_plan(name: str, steps: list[str]) -> None:\n    print('PROJECT:', name)\n    for i, s in enumerate(steps, start=1):\n        print(f'{i}.', s)\n\nproject_plan(\n    'CLI todo',\n    [\n        'Parse arguments (add/list/done)',\n        'Store items in JSON',\n        'Add tests for parsing + storage',\n        'Add nicer output',\n    ],\n)\n",
    },
]


def _builtin_category(name: str, obj: object) -> str:
    for cat, names in BUILTIN_CATEGORY_HINTS.items():
        if name in names:
            return cat
    if inspect.isclass(obj):
        return "Types & Introspection"
    if name.endswith("Error") or name.endswith("Warning"):
        return "Exceptions"
    return "Other"


def _auto_builtin_example(name: str) -> str:
    if name in BUILTIN_EXAMPLES:
        return BUILTIN_EXAMPLES[name]

    if name in {"len", "sum", "min", "max", "sorted", "reversed"}:
        return f"{name}([3, 1, 2])"

    if name in {"any", "all"}:
        return f"{name}([True, False, True])"

    if name in {"map", "filter"}:
        if name == "map":
            return "list(map(str, [1, 2, 3]))"
        return "list(filter(lambda x: x % 2 == 0, [1, 2, 3, 4]))"

    if name in {"range", "enumerate", "zip"}:
        if name == "range":
            return "list(range(5))"
        if name == "enumerate":
            return "list(enumerate(['a', 'b', 'c']))"
        return "list(zip([1, 2], ['a', 'b']))"

    if name in {"int", "float", "str", "bool", "list", "tuple", "set", "dict"}:
        samples: dict[str, str] = {
            "int": "int('101', 2)",
            "float": "float('3.14')",
            "str": "str(123)",
            "bool": "bool([])",
            "list": "list('abc')",
            "tuple": "tuple([1, 2, 3])",
            "set": "set([1, 1, 2])",
            "dict": "dict([('a', 1), ('b', 2)])",
        }
        return samples[name]

    if name in {"abs", "round", "pow", "divmod"}:
        samples2: dict[str, str] = {
            "abs": "abs(-10)",
            "round": "round(3.14159, 2)",
            "pow": "pow(2, 10)",
            "divmod": "divmod(17, 5)",
        }
        return samples2[name]

    if name in {"type", "isinstance", "callable", "getattr", "hasattr", "vars", "dir", "repr"}:
        if name == "type":
            return "type(123)"
        if name == "isinstance":
            return "isinstance('x', str)"
        if name == "callable":
            return "callable(len)"
        if name == "dir":
            return "dir(str)[:10]"
        if name == "repr":
            return "repr('a\\nb')"
        if name == "vars":
            return "class A: pass\na = A()\na.x = 1\nvars(a)"
        if name == "getattr":
            return "class A: pass\na = A()\na.x = 5\ngetattr(a, 'x')"
        return "class A: pass\na = A()\na.x = 5\nhasattr(a, 'x')"

    if name in {"help"}:
        return "help(len)"

    if name in {"print"}:
        return "print('Hello from Python Tutor')"

    if name in {"input", "open", "eval", "exec", "compile", "__import__", "breakpoint"}:
        return ""

    return ""


PRACTICE_ALLOWED_IMPORTS: set[str] = {
    "argparse",
    "asyncio",
    "csv",
    "dataclasses",
    "decimal",
    "fractions",
    "hashlib",
    "logging",
    "math",
    "random",
    "sqlite3",
    "string",
    "time",
    "traceback",
    "typing",
    "unittest",
    "uuid",
    "datetime",
    "pathlib",
    "json",
    "re",
    "itertools",
    "collections",
    "functools",
    "statistics",
}

PRACTICE_SYSTEM_IMPORTS: set[str] = {"os", "sys"}

PRACTICE_BLOCKED_BUILTINS: set[str] = {
    "open",
    "eval",
    "exec",
    "compile",
    "__import__",
    "input",
    "breakpoint",
}


def _practice_safe_builtins(allow_file_io: bool) -> dict[str, object]:
    safe: dict[str, object] = {}
    for k in dir(builtins):
        if k.startswith("__") and k not in {"__build_class__"}:
            continue
        if k in PRACTICE_BLOCKED_BUILTINS:
            continue
        safe[k] = getattr(builtins, k)
    if allow_file_io:
        safe["open"] = builtins.open
    return safe


def _practice_full_builtins() -> dict[str, object]:
    full: dict[str, object] = {}
    for k in dir(builtins):
        full[k] = getattr(builtins, k)

    def _no_input(*_args: object, **_kwargs: object) -> str:
        raise RuntimeError("input() is not supported in Practice. Use a variable instead, e.g. name = 'Ada'.")

    def _no_breakpoint(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("breakpoint() is not supported in Practice.")

    full["input"] = _no_input
    full["breakpoint"] = _no_breakpoint
    return full


def _extract_import_roots(code: str) -> set[str]:
    roots: set[str] = set()
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return roots

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = (alias.name or "").split(".")[0]
                if root:
                    roots.add(root)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root = node.module.split(".")[0]
                if root:
                    roots.add(root)
    return roots


def _practice_worker(
    code: str,
    full_mode: bool,
    allow_imports: bool,
    allow_system_imports: bool,
    allow_file_io: bool,
    q: multiprocessing.Queue,
) -> None:
    stdout = io.StringIO()
    stderr = io.StringIO()

    try:
        safe_globals: dict[str, object] = {"__name__": "__practice__"}
        if full_mode:
            builtins_dict: dict[str, object] = _practice_full_builtins()
        else:
            builtins_dict = _practice_safe_builtins(allow_file_io=allow_file_io)

        allowed_imports: set[str] = set()
        if full_mode:
            allowed_imports = set(PRACTICE_ALLOWED_IMPORTS) | set(PRACTICE_SYSTEM_IMPORTS)
        elif allow_imports:
            allowed_imports = set(PRACTICE_ALLOWED_IMPORTS)
            if allow_system_imports:
                allowed_imports |= PRACTICE_SYSTEM_IMPORTS

        def _restricted_import(
            name: str,
            globals: dict[str, object] | None = None,
            locals: dict[str, object] | None = None,
            fromlist: tuple[object, ...] = (),
            level: int = 0,
        ) -> object:
            root = (name or "").split(".")[0]
            if not full_mode and not allow_imports:
                raise ImportError("Imports are disabled in Practice settings.")
            if root and root not in allowed_imports:
                raise ImportError(f"Import blocked: {root}")
            return builtins.__import__(name, globals, locals, fromlist, level)

        builtins_dict["__import__"] = _restricted_import
        safe_globals["__builtins__"] = builtins_dict

        if not full_mode:
            requested = _extract_import_roots(code)
            if requested:
                if not allow_imports:
                    q.put(
                        {
                            "ok": False,
                            "stdout": "",
                            "stderr": "Imports are disabled in Practice settings.\n",
                        }
                    )
                    return
                disallowed = sorted([m for m in requested if m not in allowed_imports])
                if disallowed:
                    q.put(
                        {
                            "ok": False,
                            "stdout": "",
                            "stderr": f"Import blocked: {', '.join(disallowed)}\n",
                        }
                    )
                    return

        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exec(code, safe_globals, None)
        q.put({"ok": True, "stdout": stdout.getvalue(), "stderr": stderr.getvalue()})
    except Exception:
        q.put({"ok": False, "stdout": stdout.getvalue(), "stderr": traceback.format_exc()})


BUILTIN_EXAMPLES: dict[str, str] = {
    "len": "len([1, 2, 3])\nlen(\"hello\")",
    "sum": "sum([1, 2, 3])\nsum([0.1, 0.2, 0.3])",
    "sorted": "sorted([3, 1, 2])\nsorted(\"cab\")\nsorted([('b', 2), ('a', 1)], key=lambda t: t[0])",
    "map": "list(map(str, [1, 2, 3]))\nlist(map(lambda x: x * 2, [1, 2, 3]))",
    "filter": "list(filter(lambda x: x % 2 == 0, [1, 2, 3, 4]))",
    "any": "any([False, False, True])\nany([])",
    "all": "all([True, True, False])\nall([])",
    "enumerate": "list(enumerate(['a', 'b', 'c']))\nfor i, v in enumerate(['a', 'b']):\n    print(i, v)",
    "zip": "list(zip([1, 2], ['a', 'b']))\nfor a, b in zip([1, 2], [10, 20]):\n    print(a, b)",
    "range": "list(range(5))\nlist(range(2, 10, 2))",
    "print": "print('Hello')\nprint('A', 'B', sep='-')\nprint('same line', end='...')",
    "input": "name = input('Name: ')\nprint('Hello', name)",
    "open": "with open('file.txt', 'w', encoding='utf-8') as f:\n    f.write('hello')\nwith open('file.txt', 'r', encoding='utf-8') as f:\n    print(f.read())",
    "min": "min([3, 1, 2])\nmin(['aa', 'b', 'ccc'], key=len)",
    "max": "max([3, 1, 2])\nmax(['aa', 'b', 'ccc'], key=len)",
    "abs": "abs(-10)\nabs(3+4j)",
    "round": "round(3.14159, 2)\nround(2.5)\nround(3.5)",
    "pow": "pow(2, 10)\npow(2, 10, 1000)",
    "divmod": "divmod(17, 5)",
    "list": "list('abc')\nlist(range(3))",
    "tuple": "tuple('abc')\ntuple([1, 2, 3])",
    "set": "set([1, 1, 2, 3])\nset('banana')",
    "dict": "dict(a=1, b=2)\ndict([('a', 1), ('b', 2)])",
    "str": "str(123)\nstr(b'hi', encoding='utf-8')",
    "int": "int('101', 2)\nint(3.9)",
    "float": "float('3.14')\nfloat(10)",
    "bool": "bool(0)\nbool('')\nbool([])",
    "type": "type(123)\nclass A: pass\ntype(A())",
    "isinstance": "isinstance(123, int)\nisinstance('x', (int, str))",
    "callable": "callable(len)\ncallable(123)",
    "getattr": "class A: pass\na = A()\na.x = 5\ngetattr(a, 'x')\ngetattr(a, 'y', 0)",
    "hasattr": "class A: pass\na = A()\na.x = 5\nhasattr(a, 'x')\nhasattr(a, 'y')",
    "vars": "class A: pass\na = A()\na.x = 1\nvars(a)",
    "iter": "it = iter([1, 2])\nnext(it)\nnext(it)",
    "next": "it = iter([1, 2])\nnext(it)\nnext(it, 'done')",
    "reversed": "list(reversed([1, 2, 3]))\n''.join(reversed('abc'))",
    "eval": "eval('1 + 2')",
    "exec": "ns = {}\nexec('x = 5\\ny = x + 1', ns)\nns['y']",
    "help": "help(len)",
    "dir": "dir(str)\ndir()",
    "repr": "repr('a\\nb')\nrepr({'a': 1})",
}


BUILTIN_NOTES: dict[str, str] = {
    "round": "Banker\u2019s rounding: .5 values round to the nearest even number (e.g., round(2.5) == 2).",
    "sorted": "sorted(x) returns a new list; list.sort() sorts in-place and returns None.",
    "sum": "Prefer ''.join(...) for strings and itertools for huge sums; sum() starts at 0 by default.",
    "eval": "Avoid eval() on untrusted input. Use safer parsers or explicit logic.",
    "exec": "Avoid exec() on untrusted input. It executes arbitrary code.",
    "input": "input() always returns a string; convert with int()/float() if needed.",
    "open": "Use encoding='utf-8' for text. Prefer 'with open(...) as f:' to ensure closing.",
    "zip": "zip() stops at the shortest iterable; for longest use itertools.zip_longest.",
    "map": "map() is lazy; wrap with list(...) to realize results.",
    "filter": "filter() is lazy; wrap with list(...) to realize results.",
}


STDLIB_LESSONS: list[dict[str, object]] = [
    {
        "title": "math (numeric functions)",
        "summary": "Common numeric operations (trigonometry, rounding, constants).",
        "topics": [
            (
                "math.sqrt",
                "Square root.",
                "import math\nmath.sqrt(9)\nmath.sqrt(2)",
            ),
            (
                "math.floor / math.ceil",
                "Round down / up to an integer.",
                "import math\nmath.floor(3.9)\nmath.ceil(3.1)",
            ),
            (
                "math.pi",
                "Pi constant.",
                "import math\nmath.pi",
            ),
            (
                "math.isclose",
                "Compare floats for near-equality.",
                "import math\nmath.isclose(0.1 + 0.2, 0.3)",
            ),
        ],
    },
    {
        "title": "random (randomness)",
        "summary": "Generate random numbers and choose random items.",
        "topics": [
            (
                "random.randint",
                "Random integer in [a, b].",
                "import random\nrandom.randint(1, 6)",
            ),
            (
                "random.choice",
                "Pick one element from a sequence.",
                "import random\nrandom.choice(['rock', 'paper', 'scissors'])",
            ),
            (
                "random.shuffle",
                "Shuffle a list in place.",
                "import random\nitems = [1, 2, 3]\nrandom.shuffle(items)\nitems",
            ),
            (
                "random.sample",
                "Pick k unique elements (no replacement).",
                "import random\nrandom.sample([1, 2, 3, 4, 5], k=2)",
            ),
        ],
    },
    {
        "title": "datetime (dates & times)",
        "summary": "Work with dates, times, and timedeltas.",
        "topics": [
            (
                "datetime.datetime.now",
                "Current local date & time.",
                "import datetime\ndatetime.datetime.now()",
            ),
            (
                "datetime.date",
                "A calendar date.",
                "import datetime\ndatetime.date(2026, 3, 10)",
            ),
            (
                "datetime.timedelta",
                "Duration / difference between times.",
                "import datetime\nnow = datetime.datetime.now()\nnow + datetime.timedelta(days=7)",
            ),
        ],
    },
    {
        "title": "pathlib (paths)",
        "summary": "Modern, object-oriented filesystem paths.",
        "topics": [
            (
                "Path.exists / Path.iterdir",
                "Check existence and list directory contents.",
                "from pathlib import Path\nPath('.').exists()\nlist(Path('.').iterdir())",
            ),
            (
                "Path.read_text / write_text",
                "Read and write text files.",
                "from pathlib import Path\np = Path('hello.txt')\np.write_text('hi')\np.read_text()",
            ),
        ],
    },
    {
        "title": "json (data interchange)",
        "summary": "Encode/decode JSON strings.",
        "topics": [
            (
                "json.dumps",
                "Convert Python objects to JSON text.",
                "import json\njson.dumps({'a': 1, 'b': [2, 3]})",
            ),
            (
                "json.loads",
                "Convert JSON text to Python objects.",
                "import json\njson.loads('{\"a\": 1, \"b\": [2, 3]}')",
            ),
            (
                "json.dumps (pretty)",
                "Pretty-print JSON for humans.",
                "import json\njson.dumps({'a': 1, 'b': [2, 3]}, indent=2, sort_keys=True)",
            ),
        ],
    },
    {
        "title": "re (regular expressions)",
        "summary": "Search/match text with regex.",
        "topics": [
            (
                "re.search",
                "Find first match anywhere in the string.",
                "import re\nm = re.search(r'\\d+', 'id=123')\nm.group(0)",
            ),
            (
                "re.findall",
                "Find all matches.",
                "import re\nre.findall(r'[a-z]+', 'a1 b2 c3')",
            ),
        ],
    },
    {
        "title": "itertools (iteration building blocks)",
        "summary": "Fast iterator helpers for loops and combinations.",
        "topics": [
            (
                "itertools.islice",
                "Slice an iterator.",
                "import itertools\nlist(itertools.islice(range(100), 5))",
            ),
            (
                "itertools.product",
                "Cartesian product.",
                "import itertools\nlist(itertools.product([1, 2], ['a', 'b']))",
            ),
            (
                "itertools.groupby",
                "Group consecutive items by a key (often after sorting).",
                "import itertools\nitems = ['a', 'a', 'b', 'b', 'b', 'a']\n[(k, list(g)) for k, g in itertools.groupby(items)]",
            ),
        ],
    },
    {
        "title": "collections (data structures)",
        "summary": "Extra container datatypes: counters, deques, default dicts.",
        "topics": [
            (
                "collections.Counter",
                "Count hashable items.",
                "from collections import Counter\nCounter('banana')\nCounter([1, 1, 2]).most_common(1)",
            ),
            (
                "collections.defaultdict",
                "Provide a default value for missing keys.",
                "from collections import defaultdict\nd = defaultdict(list)\nd['a'].append(1)\nd['a']",
            ),
            (
                "collections.deque",
                "Fast appends/pops from both ends.",
                "from collections import deque\nd = deque([1, 2, 3])\nd.appendleft(0)\nd.pop()\nlist(d)",
            ),
        ],
    },
    {
        "title": "functools (functional tools)",
        "summary": "Decorators and helpers for functional patterns.",
        "topics": [
            (
                "functools.lru_cache",
                "Cache function results (memoization).",
                "import functools\n@functools.lru_cache(maxsize=None)\ndef fib(n):\n    return n if n < 2 else fib(n-1) + fib(n-2)\n[fib(i) for i in range(10)]",
            ),
            (
                "functools.partial",
                "Freeze some arguments of a function.",
                "import functools\npow2 = functools.partial(pow, 2)\npow2(10)",
            ),
        ],
    },
    {
        "title": "statistics (simple stats)",
        "summary": "Mean, median, variance and friends.",
        "topics": [
            (
                "statistics.mean",
                "Arithmetic mean.",
                "import statistics\nstatistics.mean([1, 2, 3, 4])",
            ),
            (
                "statistics.median",
                "Median value.",
                "import statistics\nstatistics.median([1, 2, 100])",
            ),
            (
                "statistics.pstdev",
                "Population standard deviation.",
                "import statistics\nstatistics.pstdev([1, 2, 3, 4])",
            ),
        ],
    },
    {
        "title": "os / sys (system basics)",
        "summary": "Environment variables, command-line args, and process info.",
        "topics": [
            (
                "os.environ",
                "Read environment variables.",
                "import os\nos.environ.get('PATH', '')[:60]",
            ),
            (
                "sys.argv",
                "Command-line arguments.",
                "import sys\nsys.argv",
            ),
            (
                "sys.version",
                "Python version string.",
                "import sys\nsys.version.split()[0]",
            ),
        ],
    },
]


QUIZ_BANK: list[dict[str, object]] = _build_quiz_bank()


class PythonTutorApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Python Tutor")
        self.geometry("1200x780")
        self.minsize(980, 640)

        self._apply_style()

        self._maximize_window()

        self._notebook = ttk.Notebook(self)
        self._notebook.pack(fill=tk.BOTH, expand=True)

        self._home_tab = ttk.Frame(self._notebook)
        self._builtins_tab = ttk.Frame(self._notebook)
        self._stdlib_tab = ttk.Frame(self._notebook)
        self._quiz_tab = ttk.Frame(self._notebook)
        self._popups_tab = ttk.Frame(self._notebook)
        self._tutorials_tab = ttk.Frame(self._notebook)
        self._practice_tab = ttk.Frame(self._notebook)

        self._notebook.add(self._home_tab, text="Home")
        self._notebook.add(self._builtins_tab, text="Built-ins")
        self._notebook.add(self._stdlib_tab, text="Stdlib Lessons")
        self._notebook.add(self._tutorials_tab, text="Tutorials")
        self._notebook.add(self._quiz_tab, text="Quiz")
        self._notebook.add(self._popups_tab, text="Popups")
        self._notebook.add(self._practice_tab, text="Practice")

        self._init_home_tab()
        self._init_builtins_tab()
        self._init_stdlib_tab()
        self._init_tutorials_tab()
        self._init_quiz_tab()
        self._init_popups_tab()
        self._init_practice_tab()

        self.bind("<Configure>", self._on_root_configure)

    def _maximize_window(self) -> None:
        try:
            self.state("zoomed")
            return
        except Exception:
            pass

        try:
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            self.geometry(f"{sw}x{sh}+0+0")
        except Exception:
            pass

    def _on_root_configure(self, _e: tk.Event) -> None:
        try:
            w = self.winfo_width()
        except Exception:
            return
        if w <= 0:
            return
        self._update_quiz_wraplength(w)

    def _update_quiz_wraplength(self, root_width: int) -> None:
        if not hasattr(self, "_quiz_choice_buttons"):
            return

        pad = 80
        wrap = max(360, root_width - pad)
        for rb in getattr(self, "_quiz_choice_buttons", []):
            try:
                rb.configure(wraplength=wrap)
            except Exception:
                pass

    def _apply_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        self._ui_font = ("Segoe UI", 10)
        self._ui_font_bold = ("Segoe UI", 11, "bold")
        self._ui_font_title = ("Segoe UI", 12, "bold")
        self._code_font = ("Consolas", 10)

        self._palettes: dict[str, dict[str, str]] = {
            "Dark": {
                "bg": "#0f172a",
                "panel": "#0b1220",
                "panel2": "#111827",
                "text": "#e5e7eb",
                "muted": "#9ca3af",
                "accent": "#38bdf8",
                "err": "#fb7185",
                "ok": "#34d399",
                "sel": "#1f2937",
            },
            "Light": {
                "bg": "#f8fafc",
                "panel": "#ffffff",
                "panel2": "#f1f5f9",
                "text": "#0f172a",
                "muted": "#475569",
                "accent": "#0284c7",
                "err": "#be123c",
                "ok": "#15803d",
                "sel": "#e2e8f0",
            },
        }

        if not hasattr(self, "_theme_var"):
            self._theme_var = tk.StringVar(value="Dark")

        self._apply_palette(self._theme_var.get(), style)

        self._configure_styles(style)
        self.configure(bg=self._c_bg)

    def _apply_palette(self, name: str, style: ttk.Style | None = None) -> None:
        pal = self._palettes.get(name, self._palettes["Dark"])
        self._c_bg = pal["bg"]
        self._c_panel = pal["panel"]
        self._c_panel_2 = pal["panel2"]
        self._c_text = pal["text"]
        self._c_muted = pal["muted"]
        self._c_accent = pal["accent"]
        self._c_err = pal["err"]
        self._c_ok = pal["ok"]
        self._c_sel = pal["sel"]

        if style is not None:
            self._configure_styles(style)

    def _configure_styles(self, style: ttk.Style) -> None:
        style.configure("TFrame", background=self._c_bg)
        style.configure("TLabel", background=self._c_bg, foreground=self._c_text, font=self._ui_font)
        style.configure("TButton", font=self._ui_font)
        style.configure("TCheckbutton", background=self._c_bg, foreground=self._c_text, font=self._ui_font)
        style.configure("TNotebook", background=self._c_bg, borderwidth=0)
        style.configure("TNotebook.Tab", font=self._ui_font, padding=(10, 6))

        style.configure("Header.TLabel", font=self._ui_font_title)
        style.configure("Section.TLabel", font=self._ui_font_bold)

        style.configure("HomeTitle.TLabel", font=("Segoe UI", 18, "bold"))
        style.configure("HomeSub.TLabel", font=("Segoe UI", 10))

        style.configure("QuizNeutral.TLabel", font=self._ui_font_bold, foreground=self._c_text, background=self._c_bg)
        style.configure("QuizCorrect.TLabel", font=self._ui_font_bold, foreground=self._c_ok, background=self._c_bg)
        style.configure("QuizIncorrect.TLabel", font=self._ui_font_bold, foreground=self._c_err, background=self._c_bg)

    def _set_theme(self, name: str) -> None:
        self._theme_var.set(name)
        style = ttk.Style(self)
        self._apply_palette(name, style)
        self.configure(bg=self._c_bg)

        for attr in ("_builtin_list", "_lesson_list", "_tutorial_list"):
            lb = getattr(self, attr, None)
            if lb is not None:
                try:
                    lb.configure(bg=self._c_panel, fg=self._c_text, selectbackground=self._c_sel)
                except Exception:
                    pass

        for attr in (
            "_builtin_text",
            "_lesson_text",
            "_tutorial_text",
            "_practice_code",
            "_practice_linenos",
            "_practice_output",
            "_quiz_question_text",
            "_quiz_explain_text",
        ):
            t = getattr(self, attr, None)
            if t is not None:
                try:
                    if attr == "_practice_linenos":
                        t.configure(bg=self._c_panel_2, fg=self._c_muted, insertbackground=self._c_text, selectbackground=self._c_sel)
                    else:
                        t.configure(bg=self._c_panel, fg=self._c_text, insertbackground=self._c_text, selectbackground=self._c_sel)
                except Exception:
                    pass

        if getattr(self, "_practice_code", None) is not None:
            try:
                self._practice_code.tag_configure("tok_keyword", foreground=self._c_accent)
                self._practice_code.tag_configure("tok_comment", foreground=self._c_muted)
            except Exception:
                pass

        if getattr(self, "_practice_output", None) is not None:
            try:
                self._practice_output.tag_configure("stdout", foreground=self._c_text)
                self._practice_output.tag_configure("stderr", foreground=self._c_err)
                self._practice_output.tag_configure("meta", foreground=self._c_muted)
            except Exception:
                pass

        if getattr(self, "_quiz_choice_buttons", None) is not None:
            for rb in self._quiz_choice_buttons:
                try:
                    rb.configure(
                        bg=self._c_bg,
                        fg=self._c_text,
                        activebackground=self._c_bg,
                        activeforeground=self._c_text,
                        selectcolor=self._c_panel,
                    )
                except Exception:
                    pass

        try:
            if self._quiz_feedback.get() == "Correct":
                self._quiz_feedback_label.configure(style="QuizCorrect.TLabel")
            elif self._quiz_feedback.get() == "Incorrect":
                self._quiz_feedback_label.configure(style="QuizIncorrect.TLabel")
            else:
                self._quiz_feedback_label.configure(style="QuizNeutral.TLabel")
        except Exception:
            pass

    def _go_to_tab(self, tab: ttk.Frame) -> None:
        self._notebook.select(tab)

    def _init_home_tab(self) -> None:
        root = self._home_tab

        outer = ttk.Frame(root)
        outer.pack(fill=tk.BOTH, expand=True, padx=18, pady=18)

        title = ttk.Label(outer, text="Start here", style="HomeTitle.TLabel")
        title.pack(anchor="w")

        subtitle = ttk.Label(
            outer,
            text=(
                "Use Tutorials for guided learning, Built-ins/Stdlib for reference, Practice to run code, and Quiz to test yourself."
            ),
            style="HomeSub.TLabel",
            wraplength=980,
        )
        subtitle.pack(anchor="w", pady=(8, 14))

        theme_row = ttk.Frame(outer)
        theme_row.pack(anchor="w", pady=(0, 12))
        ttk.Label(theme_row, text="Theme:", style="Section.TLabel").pack(side=tk.LEFT)
        theme_combo = ttk.Combobox(
            theme_row,
            values=["Dark", "Light"],
            state="readonly",
            textvariable=self._theme_var,
            width=10,
        )
        theme_combo.pack(side=tk.LEFT, padx=(10, 0))
        theme_combo.bind("<<ComboboxSelected>>", lambda _e: self._set_theme(self._theme_var.get()))

        grid = ttk.Frame(outer)
        grid.pack(anchor="w")

        for i in range(3):
            grid.columnconfigure(i, weight=1)

        ttk.Button(
            grid,
            text="Tutorials (learn step-by-step)",
            command=lambda: self._go_to_tab(self._tutorials_tab),
            width=30,
        ).grid(row=0, column=0, padx=8, pady=8, sticky="ew")

        ttk.Button(
            grid,
            text="Built-ins (explore functions)",
            command=lambda: self._go_to_tab(self._builtins_tab),
            width=30,
        ).grid(row=0, column=1, padx=8, pady=8, sticky="ew")

        ttk.Button(
            grid,
            text="Stdlib Lessons",
            command=lambda: self._go_to_tab(self._stdlib_tab),
            width=30,
        ).grid(row=0, column=2, padx=8, pady=8, sticky="ew")

        ttk.Button(
            grid,
            text="Practice (run code)",
            command=lambda: self._go_to_tab(self._practice_tab),
            width=30,
        ).grid(row=1, column=0, padx=8, pady=8, sticky="ew")

        ttk.Button(
            grid,
            text="Quiz (25 questions)",
            command=lambda: self._go_to_tab(self._quiz_tab),
            width=30,
        ).grid(row=1, column=1, padx=8, pady=8, sticky="ew")

        ttk.Button(
            grid,
            text="Popups (demo)",
            command=lambda: self._go_to_tab(self._popups_tab),
            width=30,
        ).grid(row=1, column=2, padx=8, pady=8, sticky="ew")

        ttk.Separator(outer, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=18)

        tips = (
            "Suggested path:\n"
            "1) Tutorials: Chapter 1-6\n"
            "2) Practice: edit and run the examples\n"
            "3) Built-ins/Stdlib: look up anything you don't understand\n"
            "4) Quiz: start a new 25-question quiz"
        )
        tip_box_frame, tip_box = _make_scrolled_text(
            outer,
            wrap=tk.WORD,
            font=self._ui_font,
            bg=self._c_panel,
            fg=self._c_text,
            insertbackground=self._c_text,
            selectbackground=self._c_sel,
        )
        tip_box_frame.pack(fill=tk.BOTH, expand=True)
        tip_box.configure(state=tk.DISABLED)
        _text_set(tip_box, tips)
        tip_box.configure(state=tk.DISABLED)

    def _init_builtins_tab(self) -> None:
        root = self._builtins_tab

        top = ttk.Frame(root)
        top.pack(fill=tk.X, padx=10, pady=10)

        ttk.Label(top, text="Category:").pack(side=tk.LEFT)
        self._builtin_category_var = tk.StringVar(value="All")
        self._builtin_category_combo = ttk.Combobox(
            top,
            textvariable=self._builtin_category_var,
            values=BUILTIN_CATEGORY_ORDER,
            state="readonly",
            width=22,
        )
        self._builtin_category_combo.pack(side=tk.LEFT, padx=(8, 14))
        self._builtin_category_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_builtins())

        ttk.Label(top, text="Search:").pack(side=tk.LEFT)
        self._builtin_search = tk.StringVar(value="")
        search_entry = ttk.Entry(top, textvariable=self._builtin_search)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 8))

        refresh_btn = ttk.Button(top, text="Refresh", command=self._refresh_builtins)
        refresh_btn.pack(side=tk.LEFT)

        mid = ttk.Panedwindow(root, orient=tk.HORIZONTAL)
        mid.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        left = ttk.Frame(mid)
        right = ttk.Frame(mid)
        mid.add(left, weight=1)
        mid.add(right, weight=3)

        ttk.Label(left, text="Built-in functions:", style="Section.TLabel").pack(anchor="w")

        lb_frame, self._builtin_list = _make_scrolled_listbox(left, height=28, width=32)
        self._builtin_list.configure(
            bg=self._c_panel,
            fg=self._c_text,
            selectbackground=self._c_sel,
            highlightthickness=0,
            relief=tk.FLAT,
        )
        lb_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))

        self._builtin_list.bind("<<ListboxSelect>>", lambda _e: self._on_builtin_select())
        self._builtin_search.trace_add("write", lambda *_: self._refresh_builtins())

        header = ttk.Frame(right)
        header.pack(fill=tk.X)

        self._builtin_title = tk.StringVar(value="Select a function")
        ttk.Label(header, textvariable=self._builtin_title, style="Header.TLabel").pack(side=tk.LEFT)

        example_btn = ttk.Button(header, text="Show Example", command=self._show_builtin_example)
        example_btn.pack(side=tk.RIGHT)

        to_practice_btn = ttk.Button(header, text="Send to Practice", command=self._send_builtin_to_practice)
        to_practice_btn.pack(side=tk.RIGHT, padx=(0, 10))

        txt_frame, self._builtin_text = _make_scrolled_text(
            right,
            wrap=tk.WORD,
            font=self._ui_font,
            bg=self._c_panel,
            fg=self._c_text,
            insertbackground=self._c_text,
            selectbackground=self._c_sel,
        )
        self._builtin_text.configure(highlightthickness=0, relief=tk.FLAT)
        txt_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        self._refresh_builtins()

    def _all_builtin_names(self) -> list[str]:
        items = []
        for name in dir(builtins):
            obj = getattr(builtins, name)
            if callable(obj):
                items.append(name)
        items.sort(key=str.lower)
        return items

    def _refresh_builtins(self) -> None:
        q = self._builtin_search.get().strip().lower()
        cat = self._builtin_category_var.get().strip() if hasattr(self, "_builtin_category_var") else "All"
        names = self._all_builtin_names()
        if q:
            names = [n for n in names if q in n.lower()]

        if cat and cat != "All":
            filtered: list[str] = []
            for n in names:
                obj = getattr(builtins, n, None)
                if _builtin_category(n, obj) == cat:
                    filtered.append(n)
            names = filtered

        cur = self._builtin_list.curselection()
        selected_name = None
        if cur:
            try:
                selected_name = self._builtin_list.get(cur[0])
            except tk.TclError:
                selected_name = None

        self._builtin_list.delete(0, tk.END)
        for n in names:
            self._builtin_list.insert(tk.END, n)

        if selected_name and selected_name in names:
            idx = names.index(selected_name)
            self._builtin_list.selection_set(idx)
            self._builtin_list.see(idx)
            self._on_builtin_select()
        elif names:
            self._builtin_list.selection_set(0)
            self._builtin_list.see(0)
            self._on_builtin_select()
        else:
            self._builtin_title.set("No matches")
            self._builtin_text.delete("1.0", tk.END)

    def _on_builtin_select(self) -> None:
        sel = self._builtin_list.curselection()
        if not sel:
            return
        name = self._builtin_list.get(sel[0])
        obj = getattr(builtins, name, None)
        sig = _safe_signature(obj)
        doc = _get_doc(obj)

        cat = _builtin_category(name, obj)
        mod = getattr(obj, "__module__", "") if obj is not None else ""
        typ = type(obj).__name__ if obj is not None else ""
        ex = BUILTIN_EXAMPLES.get(name, "")
        if not ex:
            ex = _auto_builtin_example(name)
        note = BUILTIN_NOTES.get(name, "")

        self._builtin_title.set(f"{name}{sig}")

        self._builtin_text.delete("1.0", tk.END)
        self._builtin_text.insert(tk.END, "OVERVIEW:\n")
        self._builtin_text.insert(tk.END, f"Name: {name}\n")
        self._builtin_text.insert(tk.END, f"Category: {cat}\n")
        if mod:
            self._builtin_text.insert(tk.END, f"Module: {mod}\n")
        if typ:
            self._builtin_text.insert(tk.END, f"Type: {typ}\n")
        self._builtin_text.insert(tk.END, f"Signature: {name}{sig}\n")
        self._builtin_text.insert(tk.END, "\n")
        self._builtin_text.insert(tk.END, "DOC:\n")
        self._builtin_text.insert(tk.END, _wrap(doc, 100) if doc else "(no doc available)\n")
        self._builtin_text.insert(tk.END, "\n")
        self._builtin_text.insert(tk.END, "EXAMPLE:\n")
        self._builtin_text.insert(tk.END, f"{ex}\n" if ex else "(no curated example yet)\n")
        self._builtin_text.insert(tk.END, "\n")
        if note:
            self._builtin_text.insert(tk.END, "NOTES:\n")
            self._builtin_text.insert(tk.END, _wrap(note, 100))
            self._builtin_text.insert(tk.END, "\n")
        self._builtin_text.insert(tk.END, "TIP:\n")
        self._builtin_text.insert(tk.END, "Use the Category filter to explore related functions.\n")

    def _show_builtin_example(self) -> None:
        sel = self._builtin_list.curselection()
        if not sel:
            return
        name = self._builtin_list.get(sel[0])
        ex = BUILTIN_EXAMPLES.get(name) or _auto_builtin_example(name)
        if not ex:
            messagebox.showinfo("Example", f"No safe auto-example available for '{name}'.")
            return
        messagebox.showinfo("Example", ex)

    def _send_builtin_to_practice(self) -> None:
        sel = self._builtin_list.curselection()
        if not sel:
            return
        name = self._builtin_list.get(sel[0])
        ex = BUILTIN_EXAMPLES.get(name) or _auto_builtin_example(name)
        if not ex:
            messagebox.showinfo("Practice", f"No safe example to send for '{name}'.")
            return
        self._practice_set_code(ex)
        self._notebook.select(self._practice_tab)

    def _init_stdlib_tab(self) -> None:
        root = self._stdlib_tab

        container = ttk.Frame(root)
        container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        pane = ttk.Panedwindow(container, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(pane)
        right = ttk.Frame(pane)
        pane.add(left, weight=1)
        pane.add(right, weight=3)

        ttk.Label(left, text="Lesson groups:", style="Section.TLabel").pack(anchor="w")
        lb_frame, self._lesson_list = _make_scrolled_listbox(left, height=26, width=32)
        self._lesson_list.configure(
            bg=self._c_panel,
            fg=self._c_text,
            selectbackground=self._c_sel,
            highlightthickness=0,
            relief=tk.FLAT,
        )
        lb_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self._lesson_list.bind("<<ListboxSelect>>", lambda _e: self._on_lesson_select())

        self._lesson_title = tk.StringVar(value="Select a lesson")
        ttk.Label(right, textvariable=self._lesson_title, style="Header.TLabel").pack(anchor="w")

        txt_frame, self._lesson_text = _make_scrolled_text(
            right,
            wrap=tk.WORD,
            font=self._ui_font,
            bg=self._c_panel,
            fg=self._c_text,
            insertbackground=self._c_text,
            selectbackground=self._c_sel,
        )
        self._lesson_text.configure(highlightthickness=0, relief=tk.FLAT)
        txt_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        btn_row = ttk.Frame(right)
        btn_row.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(btn_row, text="Send lesson examples to Practice", command=self._send_lesson_to_practice).pack(
            side=tk.RIGHT
        )

        for lesson in STDLIB_LESSONS:
            self._lesson_list.insert(tk.END, str(lesson["title"]))

        if STDLIB_LESSONS:
            self._lesson_list.selection_set(0)
            self._on_lesson_select()

    def _on_lesson_select(self) -> None:
        sel = self._lesson_list.curselection()
        if not sel:
            return
        idx = sel[0]
        lesson = STDLIB_LESSONS[idx]

        title = str(lesson["title"])
        summary = str(lesson["summary"])
        topics = lesson["topics"]

        self._lesson_title.set(title)
        self._lesson_text.delete("1.0", tk.END)
        self._lesson_text.insert(tk.END, f"SUMMARY:\n{_wrap(summary, 100)}\n")
        self._lesson_text.insert(tk.END, "TOPICS & EXAMPLES:\n\n")
        for name, desc, example in topics:  # type: ignore[misc]
            self._lesson_text.insert(tk.END, f"{name}\n")
            self._lesson_text.insert(tk.END, f"{_wrap(str(desc), 100)}")
            self._lesson_text.insert(tk.END, "EXAMPLE:\n")
            self._lesson_text.insert(tk.END, f"{str(example)}\n")
            self._lesson_text.insert(tk.END, "\n")

    def _send_lesson_to_practice(self) -> None:
        sel = self._lesson_list.curselection()
        if not sel:
            return
        idx = sel[0]
        lesson = STDLIB_LESSONS[idx]
        topics = lesson["topics"]
        chunks: list[str] = []
        for _name, _desc, example in topics:  # type: ignore[misc]
            chunks.append(str(example))
        code = "\n\n".join(chunks).strip() + "\n"
        self._practice_set_code(code)
        self._notebook.select(self._practice_tab)

    def _init_practice_tab(self) -> None:
        root = self._practice_tab

        top = ttk.Frame(root)
        top.pack(fill=tk.X, padx=10, pady=10)

        self._practice_full_mode = tk.BooleanVar(value=False)
        self._practice_allow_imports = tk.BooleanVar(value=True)
        self._practice_allow_system_imports = tk.BooleanVar(value=False)
        self._practice_allow_file_io = tk.BooleanVar(value=False)

        self._practice_format_on_run = tk.BooleanVar(value=True)
        self._practice_format_on_idle = tk.BooleanVar(value=False)

        ttk.Checkbutton(top, text="Full Python mode (unsafe)", variable=self._practice_full_mode, command=self._practice_on_mode_change).pack(
            side=tk.LEFT
        )

        ttk.Checkbutton(top, text="Format on Run", variable=self._practice_format_on_run).pack(side=tk.LEFT, padx=(12, 0))
        ttk.Checkbutton(top, text="Format after idle", variable=self._practice_format_on_idle).pack(side=tk.LEFT, padx=(12, 0))

        self._practice_cb_imports = ttk.Checkbutton(
            top, text="Allow imports (lesson modules)", variable=self._practice_allow_imports
        )
        self._practice_cb_imports.pack(side=tk.LEFT, padx=(12, 0))

        self._practice_cb_system = ttk.Checkbutton(top, text="Allow os/sys", variable=self._practice_allow_system_imports)
        self._practice_cb_system.pack(side=tk.LEFT, padx=(12, 0))

        self._practice_cb_file = ttk.Checkbutton(top, text="Allow file I/O (open)", variable=self._practice_allow_file_io)
        self._practice_cb_file.pack(side=tk.LEFT, padx=(12, 0))

        ttk.Label(top, text="Timeout (s):").pack(side=tk.LEFT, padx=(18, 6))
        self._practice_timeout = tk.IntVar(value=3)
        ttk.Spinbox(top, from_=1, to=20, textvariable=self._practice_timeout, width=4).pack(side=tk.LEFT)

        ttk.Button(top, text="Run", command=self._practice_run).pack(side=tk.RIGHT)
        ttk.Button(top, text="Auto Format", command=self._practice_auto_format).pack(side=tk.RIGHT, padx=(10, 10))
        ttk.Button(top, text="Clear", command=self._practice_clear).pack(side=tk.RIGHT, padx=(0, 10))

        body = ttk.Panedwindow(root, orient=tk.HORIZONTAL)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        left = ttk.Frame(body)
        right = ttk.Frame(body)
        body.add(left, weight=3)
        body.add(right, weight=2)

        ttk.Label(left, text="Code:", style="Section.TLabel").pack(anchor="w")

        code_frame = ttk.Frame(left)
        code_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))

        editor = ttk.Frame(code_frame)
        editor.pack(fill=tk.BOTH, expand=True)

        self._practice_linenos = tk.Text(
            editor,
            width=5,
            padx=6,
            pady=6,
            wrap=tk.NONE,
            font=self._code_font,
            bg=self._c_panel_2,
            fg=self._c_muted,
            insertbackground=self._c_text,
            selectbackground=self._c_sel,
            state=tk.DISABLED,
            highlightthickness=0,
            bd=0,
        )
        self._practice_linenos.pack(side=tk.LEFT, fill=tk.Y)

        self._practice_vscroll = ttk.Scrollbar(editor, orient=tk.VERTICAL)
        self._practice_vscroll.pack(side=tk.RIGHT, fill=tk.Y)

        self._practice_hscroll = ttk.Scrollbar(code_frame, orient=tk.HORIZONTAL)
        self._practice_hscroll.pack(side=tk.BOTTOM, fill=tk.X)

        self._practice_code = tk.Text(
            editor,
            wrap=tk.NONE,
            font=self._code_font,
            bg=self._c_panel,
            fg=self._c_text,
            insertbackground=self._c_text,
            selectbackground=self._c_sel,
            highlightthickness=0,
            bd=0,
            undo=True,
        )
        self._practice_code.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._practice_vscroll.configure(command=self._practice_on_vscroll)
        self._practice_hscroll.configure(command=self._practice_code.xview)
        self._practice_code.configure(yscrollcommand=self._practice_on_yscroll, xscrollcommand=self._practice_hscroll.set)

        self._practice_code.tag_configure("tok_keyword", foreground=self._c_accent)
        self._practice_code.tag_configure("tok_string", foreground="#fbbf24")
        self._practice_code.tag_configure("tok_comment", foreground=self._c_muted)
        self._practice_code.tag_configure("tok_number", foreground="#a78bfa")
        self._practice_code.tag_configure("tok_builtin", foreground="#22c55e")
        self._practice_code.tag_configure("tok_defclass", foreground="#60a5fa")
        self._practice_code.tag_configure("tok_error", underline=True)

        self._practice_highlight_after_id: str | None = None
        self._practice_format_after_id: str | None = None
        self._practice_code.bind("<KeyRelease>", lambda _e: self._practice_on_editor_activity())
        self._practice_code.bind("<ButtonRelease-1>", lambda _e: self._practice_update_linenos())
        self._practice_code.bind("<MouseWheel>", lambda _e: self._practice_update_linenos())
        self._practice_code.bind("<Shift-MouseWheel>", self._practice_on_shift_mousewheel)
        self._practice_code.bind("<Configure>", lambda _e: self._practice_update_linenos())

        ttk.Label(right, text="Output:", style="Section.TLabel").pack(anchor="w")
        out_frame, self._practice_output = _make_scrolled_text(
            right,
            wrap=tk.WORD,
            font=self._code_font,
            bg=self._c_panel,
            fg=self._c_text,
            insertbackground=self._c_text,
            selectbackground=self._c_sel,
        )
        self._practice_output.configure(highlightthickness=0, relief=tk.FLAT)
        self._practice_output.tag_configure("stdout", foreground=self._c_text)
        self._practice_output.tag_configure("stderr", foreground=self._c_err)
        self._practice_output.tag_configure("meta", foreground=self._c_muted)
        out_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))

        self._practice_set_code("print('Practice: ready')\n")
        self._practice_on_mode_change()

    def _practice_on_vscroll(self, *args: object) -> None:
        try:
            self._practice_code.yview(*args)
            self._practice_linenos.yview(*args)
        except Exception:
            return
        self._practice_update_linenos()

    def _practice_on_yscroll(self, first: str, last: str) -> None:
        try:
            self._practice_vscroll.set(first, last)
        except Exception:
            pass
        try:
            self._practice_linenos.yview_moveto(first)
        except Exception:
            pass
        self._practice_update_linenos()

    def _practice_on_editor_activity(self) -> None:
        self._practice_schedule_highlight()
        self._practice_update_linenos()
        self._practice_schedule_auto_format()

    def _practice_schedule_auto_format(self) -> None:
        if not bool(self._practice_format_on_idle.get()):
            return
        if getattr(self, "_practice_format_after_id", None):
            try:
                self.after_cancel(self._practice_format_after_id)  # type: ignore[arg-type]
            except Exception:
                pass
        self._practice_format_after_id = self.after(650, self._practice_auto_format_silent)

    def _practice_auto_format_silent(self) -> None:
        if not bool(self._practice_format_on_idle.get()):
            return
        try:
            insert = self._practice_code.index(tk.INSERT)
        except Exception:
            insert = None
        before = self._practice_code.get("1.0", tk.END)
        self._practice_auto_format()
        after = self._practice_code.get("1.0", tk.END)
        if insert and before != after:
            try:
                self._practice_code.mark_set(tk.INSERT, insert)
                self._practice_code.see(tk.INSERT)
            except Exception:
                pass

    def _practice_update_linenos(self) -> None:
        if not hasattr(self, "_practice_linenos"):
            return
        try:
            end_index = self._practice_code.index("end-1c")
            line_count = int(end_index.split(".")[0])
        except Exception:
            return

        width = max(4, len(str(line_count)))
        try:
            self._practice_linenos.configure(state=tk.NORMAL, width=width + 1)
            self._practice_linenos.delete("1.0", tk.END)
            self._practice_linenos.insert("1.0", "\n".join(str(i) for i in range(1, line_count + 1)))
            self._practice_linenos.configure(state=tk.DISABLED)

            first, _last = self._practice_code.yview()
            self._practice_linenos.yview_moveto(first)
        except Exception:
            pass

    def _practice_on_shift_mousewheel(self, e: tk.Event) -> str:
        try:
            delta = int(getattr(e, "delta", 0))
        except Exception:
            delta = 0
        if delta == 0:
            return "break"

        try:
            self._practice_code.xview_scroll(-1 * (delta // 120), "units")
        except Exception:
            pass
        return "break"

    def _practice_on_mode_change(self) -> None:
        full = bool(self._practice_full_mode.get())
        state = "disabled" if full else "normal"
        try:
            self._practice_cb_imports.configure(state=state)
            self._practice_cb_system.configure(state=state)
            self._practice_cb_file.configure(state=state)
        except Exception:
            pass

    def _practice_schedule_highlight(self) -> None:
        if getattr(self, "_practice_highlight_after_id", None):
            try:
                self.after_cancel(self._practice_highlight_after_id)  # type: ignore[arg-type]
            except Exception:
                pass
        self._practice_highlight_after_id = self.after(120, self._practice_highlight)

    def _practice_highlight(self) -> None:
        txt = self._practice_code

        for tag in (
            "tok_keyword",
            "tok_string",
            "tok_comment",
            "tok_number",
            "tok_builtin",
            "tok_defclass",
            "tok_error",
        ):
            txt.tag_remove(tag, "1.0", tk.END)

        code = txt.get("1.0", tk.END)
        try:
            tokens = tokenize.generate_tokens(io.StringIO(code).readline)
        except Exception:
            return

        builtins_set = set(dir(builtins))
        mark_defclass_next_name = False
        try:
            for tok in tokens:
                ttype = tok.type
                tstr = tok.string
                (srow, scol) = tok.start
                (erow, ecol) = tok.end

                start = f"{srow}.{scol}"
                end = f"{erow}.{ecol}"

                if ttype == tokenize.COMMENT:
                    txt.tag_add("tok_comment", start, end)
                    continue
                if ttype == tokenize.STRING:
                    txt.tag_add("tok_string", start, end)
                    continue
                if ttype == tokenize.NUMBER:
                    txt.tag_add("tok_number", start, end)
                    continue

                if ttype == tokenize.NAME:
                    if tstr in {"def", "class"}:
                        txt.tag_add("tok_keyword", start, end)
                        mark_defclass_next_name = True
                        continue
                    if mark_defclass_next_name:
                        txt.tag_add("tok_defclass", start, end)
                        mark_defclass_next_name = False
                        continue
                    if keyword.iskeyword(tstr):
                        txt.tag_add("tok_keyword", start, end)
                        continue
                    if tstr in builtins_set:
                        txt.tag_add("tok_builtin", start, end)
                        continue
                if ttype == tokenize.ERRORTOKEN:
                    txt.tag_add("tok_error", start, end)
        except tokenize.TokenError:
            return

    def _practice_auto_format(self) -> None:
        code = self._practice_code.get("1.0", tk.END).strip("\n")
        if not code.strip():
            return
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            _text_set_tagged(
                self._practice_output,
                [(f"SyntaxError: {e}\n", "stderr")],
            )
            return
        try:
            formatted = ast.unparse(tree)
        except Exception as e:
            _text_set_tagged(self._practice_output, [(f"Format error: {e}\n", "stderr")])
            return

        formatted = formatted.rstrip() + "\n"
        _text_set(self._practice_code, formatted)
        self._practice_highlight()
        self._practice_update_linenos()

    def _practice_clear(self) -> None:
        _text_set(self._practice_code, "")
        _text_set(self._practice_output, "")
        self._practice_highlight()
        self._practice_update_linenos()

    def _practice_set_code(self, code: str) -> None:
        _text_set(self._practice_code, code)
        _text_set(self._practice_output, "")
        self._practice_highlight()
        self._practice_update_linenos()

    def _practice_run(self) -> None:
        if bool(self._practice_format_on_run.get()):
            self._practice_auto_format()
        code = self._practice_code.get("1.0", tk.END).rstrip() + "\n"
        full_mode = bool(self._practice_full_mode.get())
        allow_imports = bool(self._practice_allow_imports.get())
        allow_system_imports = bool(self._practice_allow_system_imports.get())
        allow_file_io = bool(self._practice_allow_file_io.get())
        timeout_s = int(self._practice_timeout.get())

        q: multiprocessing.Queue = multiprocessing.Queue()
        p = multiprocessing.Process(
            target=_practice_worker,
            args=(code, full_mode, allow_imports, allow_system_imports, allow_file_io, q),
        )
        p.start()
        p.join(timeout=timeout_s)

        if p.is_alive():
            p.terminate()
            p.join(timeout=1)
            _text_set_tagged(self._practice_output, [(f"Timed out after {timeout_s}s.\n", "stderr")])
            return

        result: dict[str, object] | None = None
        try:
            result = q.get_nowait()
        except Exception:
            result = None

        if not result:
            _text_set_tagged(self._practice_output, [("No output (or the code exited early).\n", "meta")])
            return

        ok = bool(result.get("ok", False))
        out = str(result.get("stdout", ""))
        err = str(result.get("stderr", ""))
        parts: list[tuple[str, str]] = []
        if out:
            parts.append((out, "stdout"))
        if err:
            if out and not out.endswith("\n"):
                parts.append(("\n", "stdout"))
            parts.append((err, "stderr"))
        if ok and not out and not err:
            parts.append(("(no output)\n", "meta"))
        _text_set_tagged(self._practice_output, parts)

    def _init_quiz_tab(self) -> None:
        root = self._quiz_tab

        header = ttk.Frame(root)
        header.pack(fill=tk.X, padx=14, pady=14)

        left = ttk.Frame(header)
        left.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self._quiz_score = tk.IntVar(value=0)
        self._quiz_index = tk.IntVar(value=0)
        self._quiz_session_size = 25
        self._quiz_status = tk.StringVar(value="University Quiz: 0/25 | Score: 0/25")
        ttk.Label(left, textvariable=self._quiz_status, style="Header.TLabel").pack(anchor="w")

        self._quiz_progress = ttk.Progressbar(left, maximum=self._quiz_session_size, value=0)
        self._quiz_progress.pack(fill=tk.X, pady=(10, 0), padx=(0, 18))

        right = ttk.Frame(header)
        right.pack(side=tk.RIGHT)
        ttk.Button(right, text="Start New Quiz (25)", command=self._start_quiz_session).pack(side=tk.RIGHT)

        body = ttk.Frame(root)
        body.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))

        card = ttk.Frame(body)
        card.pack(fill=tk.BOTH, expand=True)

        self._quiz_question_title = tk.StringVar(value="Question")
        ttk.Label(card, textvariable=self._quiz_question_title, style="Section.TLabel").pack(anchor="w")

        q_frame, self._quiz_question_text = _make_scrolled_text(
            card,
            wrap=tk.WORD,
            height=8,
            font=self._ui_font,
            bg=self._c_panel,
            fg=self._c_text,
            insertbackground=self._c_text,
            selectbackground=self._c_sel,
        )
        q_frame.pack(fill=tk.X, pady=(8, 12))
        self._quiz_question_text.configure(state=tk.DISABLED, highlightthickness=0, relief=tk.FLAT)

        self._quiz_choice = tk.StringVar(value="")
        self._quiz_choice_buttons: list[tk.Radiobutton] = []

        options = ttk.Frame(card)
        options.pack(fill=tk.X)

        for i in range(4):
            rb = tk.Radiobutton(
                options,
                text="",
                variable=self._quiz_choice,
                value="",
                anchor="w",
                justify=tk.LEFT,
                wraplength=980,
                bg=self._c_bg,
                fg=self._c_text,
                selectcolor=self._c_panel,
                activebackground=self._c_bg,
                activeforeground=self._c_text,
                highlightthickness=0,
                bd=0,
                font=self._ui_font,
            )
            rb.pack(fill=tk.X, pady=4)
            self._quiz_choice_buttons.append(rb)

        self._quiz_feedback = tk.StringVar(value="")
        self._quiz_feedback_label = ttk.Label(card, textvariable=self._quiz_feedback, style="QuizNeutral.TLabel")
        self._quiz_feedback_label.pack(anchor="w", pady=(12, 0))

        exp_frame, self._quiz_explain_text = _make_scrolled_text(
            card,
            wrap=tk.WORD,
            height=7,
            font=self._ui_font,
            bg=self._c_panel,
            fg=self._c_text,
            insertbackground=self._c_text,
            selectbackground=self._c_sel,
        )
        exp_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        self._quiz_explain_text.configure(state=tk.DISABLED, highlightthickness=0, relief=tk.FLAT)

        controls = ttk.Frame(body)
        controls.pack(fill=tk.X, pady=(12, 0))

        self._quiz_btn_submit = ttk.Button(controls, text="Submit Answer", command=self._submit_quiz_answer)
        self._quiz_btn_submit.pack(side=tk.LEFT)

        self._quiz_btn_next = ttk.Button(controls, text="Next Question", command=self._quiz_next)
        self._quiz_btn_next.pack(side=tk.LEFT, padx=(10, 0))
        self._quiz_btn_next.state(["disabled"])

        ttk.Button(controls, text="Reset", command=self._reset_quiz).pack(side=tk.RIGHT)

        self._current_quiz: dict[str, object] | None = None
        self._quiz_session: list[dict[str, object]] = []
        self._quiz_answered = False
        self._quiz_render_empty()

    def _quiz_render_empty(self) -> None:
        self._quiz_question_title.set("Question")
        _text_set(self._quiz_question_text, "Click 'Start New Quiz (25)' to begin.\n")
        _text_set(self._quiz_explain_text, "")
        self._quiz_feedback.set("")
        try:
            self._quiz_feedback_label.configure(style="QuizNeutral.TLabel")
        except Exception:
            pass
        self._quiz_choice.set("")
        for rb in self._quiz_choice_buttons:
            rb.configure(text="", value="", bg=self._c_bg, fg=self._c_text, selectcolor=self._c_panel)
        self._quiz_btn_next.state(["disabled"])

    def _update_quiz_status(self) -> None:
        idx = self._quiz_index.get()
        self._quiz_status.set(
            f"University Quiz: {idx}/{self._quiz_session_size} | Score: {self._quiz_score.get()}/{self._quiz_session_size}"
        )
        try:
            self._quiz_progress.configure(value=idx)
        except Exception:
            pass

    def _reset_quiz(self) -> None:
        self._quiz_score.set(0)
        self._quiz_index.set(0)
        self._update_quiz_status()
        self._current_quiz = None
        self._quiz_session = []
        self._quiz_answered = False
        self._quiz_render_empty()

    def _start_quiz_session(self) -> None:
        if len(QUIZ_BANK) < 100:
            messagebox.showwarning(
                "Quiz",
                f"Quiz bank is smaller than expected ({len(QUIZ_BANK)}). The app will still run.",
            )

        self._quiz_score.set(0)
        self._quiz_index.set(0)
        self._quiz_answered = False

        unique_questions = QUIZ_BANK[:]
        random.shuffle(unique_questions)
        self._quiz_session = unique_questions[: self._quiz_session_size]

        self._update_quiz_status()
        self._load_next_quiz_question()

    def _load_next_quiz_question(self) -> None:
        idx = self._quiz_index.get()
        if idx >= self._quiz_session_size:
            self._quiz_feedback.set(f"Finished. Final score: {self._quiz_score.get()} / {self._quiz_session_size}")
            _text_set(self._quiz_explain_text, "Review: You can start a new quiz to generate a different set of questions.\n")
            self._current_quiz = None
            self._quiz_answered = False
            self._quiz_btn_next.state(["disabled"])
            return

        if idx >= len(self._quiz_session):
            self._current_quiz = None
            self._quiz_render_empty()
            return

        q = self._quiz_session[idx]
        self._current_quiz = q
        self._quiz_answered = False
        self._quiz_choice.set("")
        self._quiz_question_title.set(f"Question {idx + 1} of {self._quiz_session_size}")
        _text_set(self._quiz_question_text, str(q["question"]) + "\n")
        _text_set(self._quiz_explain_text, "")
        self._quiz_feedback.set("")
        try:
            self._quiz_feedback_label.configure(style="QuizNeutral.TLabel")
        except Exception:
            pass
        self._quiz_btn_next.state(["disabled"])

        raw_choices = [str(x) for x in list(q["choices"])]  # type: ignore[arg-type]
        raw_choices = [c for c in raw_choices if c]
        raw_choices.insert(0, str(q["answer"]))
        choices = _dedupe_preserve(raw_choices)
        pool = _dedupe_preserve(
            [
                "len",
                "dict",
                "list",
                "tuple",
                "set",
                "range",
                "enumerate",
                "zip",
                "map",
                "filter",
                "math",
                "json",
                "re",
                "itertools",
                "collections",
                "functools",
            ]
        )
        while len(choices) < 4:
            cand = random.choice(pool)
            if cand not in choices:
                choices.append(cand)

        choices = choices[:4]
        random.shuffle(choices)

        for i, (rb, c) in enumerate(zip(self._quiz_choice_buttons, choices, strict=False)):
            letter = chr(65 + i)
            rb.configure(text=f"{letter}. {str(c)}", value=str(c), bg=self._c_bg, fg=self._c_text, selectcolor=self._c_panel)
        for i in range(len(choices), len(self._quiz_choice_buttons)):
            self._quiz_choice_buttons[i].configure(text="", value="", bg=self._c_bg, fg=self._c_text, selectcolor=self._c_panel)

        self._update_quiz_status()

    def _quiz_next(self) -> None:
        if not self._quiz_session:
            return
        if not self._quiz_answered:
            self._quiz_feedback.set("Submit your answer before moving on.")
            try:
                self._quiz_feedback_label.configure(style="QuizNeutral.TLabel")
            except Exception:
                pass
            return
        self._quiz_index.set(self._quiz_index.get() + 1)
        self._load_next_quiz_question()

    def _submit_quiz_answer(self) -> None:
        if not self._current_quiz:
            self._quiz_feedback.set("Start a new quiz first.")
            return
        if self._quiz_answered:
            return
        choice = self._quiz_choice.get().strip()
        if not choice:
            self._quiz_feedback.set("Select an answer before submitting.")
            return

        ans = str(self._current_quiz["answer"])
        if choice == ans:
            self._quiz_score.set(self._quiz_score.get() + 1)
            explain = str(self._current_quiz.get("explain", ""))
            self._quiz_feedback.set("Correct")
            try:
                self._quiz_feedback_label.configure(style="QuizCorrect.TLabel")
            except Exception:
                pass
            _text_set(self._quiz_explain_text, explain + "\n" if explain else "")
        else:
            explain = str(self._current_quiz.get("explain", ""))
            msg = f"Incorrect. Correct answer: {ans}\n"
            if explain:
                msg += "\n" + explain + "\n"
            self._quiz_feedback.set("Incorrect")
            try:
                self._quiz_feedback_label.configure(style="QuizIncorrect.TLabel")
            except Exception:
                pass
            _text_set(self._quiz_explain_text, msg)

        for rb in self._quiz_choice_buttons:
            val = str(rb.cget("value"))
            if not val:
                continue
            if val == ans:
                rb.configure(bg="#052e1b", selectcolor="#052e1b")
            elif val == choice and choice != ans:
                rb.configure(bg="#3b0a14", selectcolor="#3b0a14")
            else:
                rb.configure(bg=self._c_bg, selectcolor=self._c_panel)

        self._quiz_answered = True
        self._quiz_btn_next.state(["!disabled"])
        self._update_quiz_status()

    def _explain_quiz(self) -> None:
        if not self._current_quiz:
            return
        _text_set(self._quiz_explain_text, str(self._current_quiz.get("explain", "")) + "\n")

    def _init_tutorials_tab(self) -> None:
        root = self._tutorials_tab

        container = ttk.Frame(root)
        container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        pane = ttk.Panedwindow(container, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(pane)
        right = ttk.Frame(pane)
        pane.add(left, weight=1)
        pane.add(right, weight=3)

        ttk.Label(left, text="Tutorial chapters:", style="Section.TLabel").pack(anchor="w")
        lb_frame, self._tutorial_list = _make_scrolled_listbox(left, height=26, width=38)
        self._tutorial_list.configure(
            bg=self._c_panel,
            fg=self._c_text,
            selectbackground=self._c_sel,
            highlightthickness=0,
            relief=tk.FLAT,
        )
        lb_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self._tutorial_list.bind("<<ListboxSelect>>", lambda _e: self._on_tutorial_select())

        header = ttk.Frame(right)
        header.pack(fill=tk.X)
        self._tutorial_title = tk.StringVar(value="Select a chapter")
        ttk.Label(header, textvariable=self._tutorial_title, style="Header.TLabel").pack(side=tk.LEFT)
        ttk.Button(header, text="Send code to Practice", command=self._send_tutorial_to_practice).pack(
            side=tk.RIGHT
        )

        txt_frame, self._tutorial_text = _make_scrolled_text(
            right,
            wrap=tk.WORD,
            font=self._ui_font,
            bg=self._c_panel,
            fg=self._c_text,
            insertbackground=self._c_text,
            selectbackground=self._c_sel,
        )
        self._tutorial_text.configure(highlightthickness=0, relief=tk.FLAT)
        txt_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        for t in TUTORIALS:
            self._tutorial_list.insert(tk.END, t["title"])

        if TUTORIALS:
            self._tutorial_list.selection_set(0)
            self._on_tutorial_select()

    def _on_tutorial_select(self) -> None:
        sel = self._tutorial_list.curselection()
        if not sel:
            return
        idx = sel[0]
        t = TUTORIALS[idx]
        self._tutorial_title.set(t["title"])
        self._tutorial_text.delete("1.0", tk.END)
        self._tutorial_text.insert(tk.END, t["text"])
        self._tutorial_text.insert(tk.END, "\n\n")
        self._tutorial_text.insert(tk.END, "EXAMPLE CODE:\n")
        self._tutorial_text.insert(tk.END, t["code"])

    def _send_tutorial_to_practice(self) -> None:
        sel = self._tutorial_list.curselection()
        if not sel:
            return
        idx = sel[0]
        code = TUTORIALS[idx]["code"]
        self._practice_set_code(code)
        self._notebook.select(self._practice_tab)

    def _init_popups_tab(self) -> None:
        root = self._popups_tab

        frame = ttk.Frame(root)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        ttk.Label(frame, text="Popup demos:", font=("Segoe UI", 12, "bold")).pack(anchor="w")

        grid = ttk.Frame(frame)
        grid.pack(anchor="w", pady=(10, 0))

        ttk.Button(
            grid,
            text="Info popup",
            command=lambda: messagebox.showinfo("Info", "This is an info popup."),
        ).grid(row=0, column=0, padx=6, pady=6, sticky="ew")

        ttk.Button(
            grid,
            text="Warning popup",
            command=lambda: messagebox.showwarning("Warning", "This is a warning popup."),
        ).grid(row=0, column=1, padx=6, pady=6, sticky="ew")

        ttk.Button(
            grid,
            text="Error popup",
            command=lambda: messagebox.showerror("Error", "This is an error popup."),
        ).grid(row=0, column=2, padx=6, pady=6, sticky="ew")

        ttk.Button(
            grid,
            text="Ask Yes/No",
            command=self._popup_ask_yes_no,
        ).grid(row=1, column=0, padx=6, pady=6, sticky="ew")

        ttk.Button(
            grid,
            text="Ask for input",
            command=self._popup_ask_input,
        ).grid(row=1, column=1, padx=6, pady=6, sticky="ew")

        ttk.Button(
            grid,
            text="Show selected built-in doc",
            command=self._popup_show_selected_builtin,
        ).grid(row=1, column=2, padx=6, pady=6, sticky="ew")

        ttk.Separator(frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=16)

        ttk.Label(
            frame,
            text=(
                "Tip: In the Built-ins tab, pick a function then come back here and click "
                "'Show selected built-in doc' to display it in a popup."
            ),
            wraplength=980,
        ).pack(anchor="w")

    def _popup_ask_yes_no(self) -> None:
        ok = messagebox.askyesno("Question", "Do you like learning Python?")
        messagebox.showinfo("Result", f"You selected: {'Yes' if ok else 'No'}")

    def _popup_ask_input(self) -> None:
        name = simpledialog.askstring("Input", "What is your name?")
        if name is None:
            messagebox.showinfo("Input", "Canceled.")
        else:
            messagebox.showinfo("Hello", f"Hello, {name}!")

    def _popup_show_selected_builtin(self) -> None:
        try:
            sel = self._builtin_list.curselection()
            if not sel:
                messagebox.showinfo("Popup", "Select a built-in function in the Built-ins tab first.")
                return
            name = self._builtin_list.get(sel[0])
            obj = getattr(builtins, name, None)
            sig = _safe_signature(obj)
            doc = _get_doc(obj)
            content = f"{name}{sig}\n\n{doc or '(no doc available)'}"
            messagebox.showinfo("Built-in Doc", content[:4000])
        except Exception as e:
            messagebox.showerror("Error", str(e))


def main() -> None:
    multiprocessing.freeze_support()
    try:
        app = PythonTutorApp()
        app.mainloop()
    except Exception:
        tb = traceback.format_exc()
        try:
            with open("crash.log", "w", encoding="utf-8") as f:
                f.write(tb)
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
