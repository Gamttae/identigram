#!/usr/bin/env python3
"""identigram: a daily anagram puzzle from your own code. Each puzzle scrambles a function or class name from the repo and
gives the first line of its docstring as the clue. Python files are read with `ast`. Standard library only."""
import argparse, ast, datetime, hashlib, random, re, subprocess, sys

MAX_TRIES = 3


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), p.stderr.strip() or "not a git repository?"))
    return p.stdout


def tracked_python_files(repo, rev="HEAD"):
    out = git(repo, "ls-tree", "-r", "--name-only", rev)
    return sorted(f for f in out.splitlines() if f.endswith(".py"))


def read_blob(repo, rev, path):
    p = subprocess.run(["git", "-C", repo, "show", "%s:%s" % (rev, path)], capture_output=True)
    return p.stdout.decode("utf-8", errors="replace") if p.returncode == 0 else ""


def _split_letters(run):
    """Split one run of letters at camelCase boundaries: MockRequest -> Mock, Request; HTTPError -> HTTP, Error."""
    words, start = [], 0
    for i in range(1, len(run)):
        prev, cur = run[i - 1], run[i]
        nxt = run[i + 1] if i + 1 < len(run) else ""
        if (prev.islower() and cur.isupper()) or (prev.isupper() and cur.isupper() and nxt.islower()):
            words.append(run[start:i])
            start = i
    words.append(run[start:])
    return words


def words_of(name):
    """get_user_name -> [get, user, name]; MockRequest -> [Mock, Request]; cafe_maker with accents works too."""
    out = []
    for part in name.strip("_").split("_"):
        for m in re.finditer(r"[^\W\d_]+|\d+", part):
            tok = m.group()
            out += _split_letters(tok) if tok[0].isalpha() else [tok]
    return out


TOKEN_RE = re.compile(r"[^\W\d_]+")


def stem(w):
    """A very small suffix stripper: retries/retried -> retry, parsed/parses -> pars, lines -> line."""
    w = w.lower()
    for suf, rep in (("ies", "y"), ("ied", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: len(w) - len(suf)] + rep
    return w


def related(a, b):
    """Same word, same stem, one is the start of the other (4+ letters), or a long shared start (4+ letters and 80% of the
    shorter word). Covers plurals and inflections: redirect/redirects, retry/retries, auth/authentication, time/timeout.
    Deliberately over-eager: it also drops some innocent pairs (line/linear)."""
    a, b = a.lower(), b.lower()
    if a == b or stem(a) == stem(b):
        return True
    short, long_ = sorted((a, b), key=len)
    if len(short) >= 4 and long_.startswith(short):
        return True
    common = 0
    for x, y in zip(a, b):
        if x != y:
            break
        common += 1
    return common >= 4 and common >= 0.8 * len(short)


def _name_forms(name):
    """Every word of the name (3+ letters) and every run of 2+ consecutive words joined (poolmanager)."""
    ws = [w.lower() for w in words_of(name) if w.isalpha()]
    forms = {w for w in ws if len(w) >= 3}
    for i in range(len(ws)):
        for j in range(i + 2, len(ws) + 1):
            forms.add("".join(ws[i:j]))
    return forms


def token_leaks(token, forms):
    """True if one unsplit clue token (PoolManager, makeheader, requests) gives part of the answer away."""
    pieces = {token.lower()} | {w.lower() for w in words_of(token) if len(w) >= 3}
    return any(related(piece, f) for piece in pieces for f in forms)


def leaks(name, clue):
    """True if the clue gives the answer away: any word of the name, or words of it run together, appears in the clue,
    as its own word, inside a camelCase or joined token, or as a plural or other form of it."""
    forms = _name_forms(name)
    return any(token_leaks(t, forms) for t in TOKEN_RE.findall(clue))


def mask(name, clue):
    """Blank every leaking token of the clue (whole token, same length)."""
    forms = _name_forms(name)
    return TOKEN_RE.sub(lambda m: "_" * len(m.group()) if token_leaks(m.group(), forms) else m.group(), clue)


def clue_of(doc, limit=110):
    """First sentence of the docstring's first paragraph, on one line, cut at a word boundary if it is long."""
    para = " ".join(doc.strip().split("\n\n")[0].split())
    m = re.search(r"[.!?](\s|$)", para)
    if m:
        para = para[: m.end()].strip()
    if len(para) > limit:
        para = para[:limit].rsplit(" ", 1)[0].rstrip(",;:") + " ..."
    return para


def entries(source, path="", mask_clues=False):
    """[(name, kind, clue, path, line)] for functions and classes that have a docstring and a name worth scrambling.
    Dunder and one-letter names are skipped."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        name = node.name
        doc = ast.get_docstring(node)
        n_letters = len(name.replace("_", ""))
        if not doc or name.startswith("__") or name.lower().startswith("test") or not 5 <= n_letters <= 16:
            continue
        first = clue_of(doc)
        if len(first) < 12 or not first[0].isalpha() or len(first.split()) < 3:
            continue  # ":rtype: bool" and one-liners make no clue (checked on the original text, before any masking)
        if leaks(name, first):
            if not mask_clues:
                continue  # a clue that contains the answer, or any word of it, is no clue
            first = mask(name, first)
        kind = "class" if isinstance(node, ast.ClassDef) else "function"
        out.append((name, kind, first, path, node.lineno))
    return out


def pool(repo, rev="HEAD", mask_clues=False):
    seen, clues, items = set(), set(), []
    for f in tracked_python_files(repo, rev):
        for e in entries(read_blob(repo, rev, f), f, mask_clues):
            if e[0] not in seen and e[2] not in clues:  # one puzzle per name and per clue
                seen.add(e[0])
                clues.add(e[2])
                items.append(e)
    return sorted(items)


def scramble(name, rng):
    """Shuffle the letters of the name, keeping underscores out of it. Never returns the original."""
    letters = [c for c in name if c != "_"]
    if len(set(letters)) == 1:
        return "".join(letters)
    for _ in range(50):
        rng.shuffle(letters)
        if "".join(letters).lower() != name.replace("_", "").lower():
            break
    return "".join(letters).lower()


def shape(name):
    """Word lengths, e.g. get_user_name -> '3 + 4 + 4', the only structural hint."""
    return " + ".join(str(len(w)) for w in words_of(name))


def normalise(s):
    return s.replace("_", "").replace(" ", "").replace("-", "").lower()


def daily(items, root, date, count):
    seed = hashlib.sha256((root + "|" + date).encode()).hexdigest()
    rng = random.Random(seed)
    picks = rng.sample(items, min(count, len(items)))
    puzzles = []
    for name, kind, clue, path, line in picks:
        puzzles.append({"name": name, "kind": kind, "clue": clue, "path": path, "line": line, "scrambled": scramble(name, rng)})
    return puzzles


def check(guess, puzzle):
    return normalise(guess) == normalise(puzzle["name"])


def play(puzzles, guesses, ask=None, out=print):
    """Returns the list of solved flags. `guesses` is a queue of preset guesses used in order across puzzles."""
    queue, solved = list(guesses), []
    for i, pz in enumerate(puzzles, 1):
        out("%d/%d  %s  [%s]" % (i, len(puzzles), pz["scrambled"].upper(), shape(pz["name"])))
        out("    %s" % pz["clue"])
        ok = False
        for t in range(MAX_TRIES):
            if queue:
                g = queue.pop(0)
            elif ask:
                g = ask(i, t + 1)
                if g is None:
                    break
            else:
                break
            if check(g, pz):
                ok = True
                out("    yes, %s" % pz["name"])
                break
            out("    no")
        if not ok:
            out("    it was %s (%s:%d)" % (pz["name"], pz["path"], pz["line"]))
        solved.append(ok)
    return solved


def main(argv=None):
    p = argparse.ArgumentParser(description="Unscramble function and class names from your repo")
    p.add_argument("repo", nargs="?", default=".")
    p.add_argument("--rev", default="HEAD")
    p.add_argument("--date", help="puzzle date YYYY-MM-DD (default today, UTC)")
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--guess", action="append", default=[])
    p.add_argument("--no-prompt", action="store_true")
    p.add_argument("--mask-clues", action="store_true", help="keep docstrings that contain words of the name, with those words blanked (bigger pool, weaker clues)")
    a = p.parse_args(argv)
    day = a.date or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    try:
        datetime.date.fromisoformat(day)
        items = pool(a.repo, a.rev, a.mask_clues)
        root = sorted(git(a.repo, "rev-list", "--max-parents=0", a.rev).split())[0]
    except ValueError:
        print("error: --date must be YYYY-MM-DD", file=sys.stderr)
        return 2
    except (RuntimeError, IndexError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    if len(items) < max(a.count, 1):
        print("error: only %d documented Python functions or classes found (need %d). Try --mask-clues for a bigger pool." % (len(items), max(a.count, 1)), file=sys.stderr)
        return 2
    puzzles = daily(items, root, day, a.count)
    print("identigram %s: %d names from this repo (%d in the pool). %d tries each." % (day, len(puzzles), len(items), MAX_TRIES))

    def ask(i, t):
        try:
            return input("  try %d/%d> " % (t, MAX_TRIES))
        except EOFError:
            return None

    solved = play(puzzles, a.guess, None if a.no_prompt else ask)
    print("score %d/%d" % (sum(solved), len(solved)))
    return 0 if all(solved) else 1


def cli():
    sys.exit(main())


if __name__ == "__main__":
    cli()
