# identigram

A daily anagram puzzle from your own code. Each puzzle scrambles a function or class name from the repo and gives the first sentence of its docstring as the clue. You also get the word lengths ("7 + 6" for `InvalidHeader`). Three tries per name, five names a day. If you miss, it shows where the name lives (`file:line`).

Python 3.11+, standard library only, works offline, needs `git` on PATH. Python source only (read with `ast`, from the git tree at `--rev`, no code is run or imported).

Real run on a full clone of psf/requests with three preset guesses. The first name is solved, the second on its second try, and the rest are left unanswered:

```
$ python3 scripts/identigram.py . --no-prompt --date 2026-12-07 --guess InvalidHeader --guess nope --guess RequestException
identigram 2026-12-07: 5 names from this repo (113 in the pool). 3 tries each.
1/5  LREDADAIVINHE  [7 + 6]
    The header value provided was somehow invalid.
    yes, InvalidHeader
2/5  STCOIUPEETEXRENQ  [7 + 9]
    There was an ambiguous exception that occurred while handling your request.
    no
    yes, RequestException
3/5  SCRIERTEID  [2 + 8]
    True if this Response is a well-formed HTTP redirect that could have been processed automatically (by ...
    it was is_redirect (src/requests/models.py:877)
4/5  RUEIERDRULQ  [3 + 8]
    A valid URL is required to make a request.
    it was URLRequired (src/requests/exceptions.py:102)
5/5  ULBHARUTIDE  [7 + 4]
    When being redirected we may want to strip authentication from the request to avoid leaking credentials.
    it was rebuild_auth (src/requests/sessions.py:309)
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

Exit code 0 if every name was solved, 1 if not, 2 for a bad repo, bad date or a pool smaller than `--count`.

## What can become a puzzle

Functions, async functions and classes with a docstring, found anywhere in tracked `.py` files. Skipped: dunder names, names starting with `test`, names under 5 or over 16 letters, docstrings shorter than 12 characters, and any docstring whose first sentence contains the name (that would give the answer away). Answers ignore case, underscores and spaces, so `FetchUserProfile` and `fetch_user_profile` both work.

Limits: Python only. The pool is small in small repos. A vague docstring makes a hard puzzle. The scramble is a plain shuffle of the letters.

## Prior art

I searched on 2026-12-07 and found no daily anagram game built from a repo's own identifiers. Related, but different: Code Anagrams (https://code-anagrams.netlify.app/, a fixed list of 15 programming terms with a timer), `MysterionRise/code-guesser` and `eroeum/codeguessr` (guess code), and generic anagram games.

## Tests

```
python3 -m unittest discover -s tests
```

MIT licensed.
