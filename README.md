# identigram

A daily anagram puzzle from your own code. Each puzzle scrambles a function or class name from the repo and gives the first sentence of its docstring as the clue. You also get the word lengths ("7 + 6" for `InvalidHeader`). Three tries per name, five names a day. If you miss, it shows where the name lives (`file:line`).

Python 3.11+, standard library only, works offline, needs `git` on PATH. Python source only (read with `ast`, from the git tree at `--rev`, no code is run or imported).

Real run on a full clone of psf/requests with three preset guesses. The first name is solved, the second on its second try, and the rest are left unanswered:

```
$ python3 scripts/identigram.py . --no-prompt --date 2026-12-07 --guess encode_files --guess nope --guess find_no_duplicates
identigram 2026-12-07: 5 names from this repo (12 in the pool). 3 tries each.
1/5  DLISOFEECEN  [6 + 5]
    Build the body for a multipart/form-data request.
    yes, _encode_files
2/5  ODLETDCIIAUPFNSN  [4 + 2 + 10]
    Both ``__get_item__`` and ``get`` call this function: it's never used elsewhere in Requests.
    no
    yes, _find_no_duplicates
3/5  CLSESTRREEEOVRID  [7 + 9]
    Receives a Response.
    it was resolve_redirects (src/requests/sessions.py:186)
4/5  SECOL  [5]
    Cleans up adapter specific items.
    it was close (src/requests/adapters.py:153)
5/5  TUONM  [5]
    Registers a connection adapter to a prefix.
    it was mount (src/requests/sessions.py:888)
score 2/5
```

Interactive play asks `  try 1/3> ` after each puzzle line. The daily set is `sha256(root commit + date)` over the sorted pool, so teammates on the same history get the same puzzles. Pin it with `--rev` when the history moves.

## Options

| Option | Meaning |
| --- | --- |
| `repo` | repo path, default `.` |
| `--rev REV` | read the tree at `REV` |
| `--date YYYY-MM-DD` | puzzle date, default today (UTC) |
| `--count N` | names per day, default 5 |
| `--guess G` | preset guess, repeatable, used in order across puzzles |
| `--no-prompt` | do not read stdin |
| `--mask-clues` | keep docstrings that contain words of the name, with those words blanked |

Exit code 0 if every name was solved, 1 if not, 2 for a bad repo, bad date or a pool smaller than `--count`.

## What can become a puzzle

Functions, async functions and classes with a docstring, found anywhere in tracked `.py` files. Skipped:
- dunder names, names starting with `test`, names under 5 or over 16 letters;
- clues (first sentence of the docstring) that are too short, do not start with a letter (`:rtype: bool`), or repeat another puzzle's clue;
- **clues that leak the answer**: a word of the name (3+ letters), or consecutive words of it run together (`PoolManager`, `makeheader`), appearing in the clue as its own word, inside a camelCase or joined token, or in another form of the word. "Another form" is a small stemmer plus a prefix rule: `redirect`/`redirects`, `retry`/`retries`, `auth`/`authentication`, `time`/`timeout` all match.

The leak rule is strict on purpose. On a full psf/requests clone it leaves 12 names (a whole-name-only check gave 113, and 81 of those leaked a word of the answer). Docstrings usually describe the thing by its own words. `--mask-clues` keeps those too and blanks every leaking token of the clue (128 names on the same clone), at the price of weaker clues.

Known gaps: the form matching is over-eager, so it also drops some innocent pairs (`line`/`linear`). Compound words that are not written in camelCase or with underscores are not split, so `urldefragauth` and `netmask` can still share a word with their clue. Synonyms are not caught.

Answers ignore case, underscores and spaces, so `FetchUserProfile` and `fetch_user_profile` both work. Names and the word-length hint handle non-ASCII letters (`café_maker` is `4 + 5`).

Limits: Python only. The pool is small in small repos, and the leak rule makes it smaller still (12 names on requests). A vague docstring makes a hard puzzle. The scramble is a plain shuffle of the letters.

## Prior art

I searched on 2026-12-07 and found no daily anagram game built from a repo's own identifiers. Related, but different: Code Anagrams (https://code-anagrams.netlify.app/, a fixed list of 15 programming terms with a timer), `MysterionRise/code-guesser` and `eroeum/codeguessr` (guess code), and generic anagram games.

## Tests

```
python3 -m unittest discover -s tests
```

MIT licensed.
