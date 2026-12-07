import io, os, random, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import identigram as ig

SRC = '''
def fetch_user_profile(uid):
    """Load one record from the cache, falling back to the database. Second sentence."""

class RetryPolicy:
    """Decide how long to wait before another attempt at the call."""

def helper(x):
    """Short."""

def no_doc_here():
    pass

def __secret_thing__():
    """A dunder with a fine docstring that is skipped."""

def test_something_long_enough():
    """A test that should never become a puzzle."""

def leaky_name():
    """Explains that leaky_name is the answer, which gives it away."""

def cart_total(items):
    """Add up every item in the basket
    including tax and shipping, then round to cents."""
'''


def make_repo(files):
    d = tempfile.mkdtemp()
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e.x", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@e.x")
    run = lambda *a: subprocess.run(["git", "-C", d] + list(a), env=env, check=True, capture_output=True)
    run("init", "-q")
    for path, text in files.items():
        full = os.path.join(d, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as fh:
            fh.write(text)
    run("add", ".")
    run("commit", "-q", "-m", "init")
    return d


class Entries(unittest.TestCase):
    def test_picks_documented_names_only(self):
        names = {e[0] for e in ig.entries(SRC, "m.py")}
        self.assertEqual(names, {"fetch_user_profile", "RetryPolicy", "cart_total"})

    def test_clue_is_first_sentence_on_one_line(self):
        by = {e[0]: e[2] for e in ig.entries(SRC)}
        self.assertEqual(by["fetch_user_profile"], "Load one record from the cache, falling back to the database.")
        self.assertEqual(by["cart_total"], "Add up every item in the basket including tax and shipping, then round to cents.")

    def test_long_clue_is_cut_at_a_word(self):
        c = ig.clue_of("word " * 60)
        self.assertTrue(c.endswith(" ..."))
        self.assertLessEqual(len(c), 115)

    def test_syntax_error_gives_nothing(self):
        self.assertEqual(ig.entries("def broken(:\n"), [])

    def test_words_of(self):
        self.assertEqual(ig.words_of("get_user_name"), ["get", "user", "name"])
        self.assertEqual(ig.words_of("MockRequest"), ["Mock", "Request"])
        self.assertEqual(ig.words_of("HTTPError"), ["HTTP", "Error"])
        self.assertEqual(ig.shape("_private_name"), "7 + 4")


class Leaks(unittest.TestCase):
    def test_component_words_leak(self):
        self.assertTrue(ig.leaks("InvalidHeader", "The header value provided was somehow wrong"))
        self.assertTrue(ig.leaks("URLRequired", "A valid URL is needed to make a call"))
        self.assertTrue(ig.leaks("is_redirect", "True if this is a well-formed HTTP redirect"))

    def test_joined_form_and_camel_case_in_the_clue_leak(self):
        self.assertTrue(ig.leaks("HTTPError", "Raise an httperror when it fails"))
        self.assertTrue(ig.leaks("get_http_error", "Returns the HTTPError instance"))
        self.assertTrue(ig.leaks("ValidatedRequest", "Subtype asserting a PreparedRequest is ready"))

    def test_unrelated_words_and_short_components_do_not_leak(self):
        self.assertFalse(ig.leaks("is_redirect", "True when the response should be followed elsewhere"))
        self.assertFalse(ig.leaks("fetch_user_profile", "Load one record from the cache"))
        self.assertFalse(ig.leaks("get_id", "Return the identity of the thing"))  # components under 3 letters are ignored

    def test_mask_blanks_components(self):
        self.assertEqual(ig.mask("InvalidHeader", "The header value was somehow invalid."), "The ______ value was somehow _______.")

    def test_pool_filters_leaky_by_default_and_masks_on_request(self):
        src = 'def check_token(x):\n    """Verify the token against the stored hash value."""\n'
        self.assertEqual(ig.entries(src), [])
        got = ig.entries(src, mask_clues=True)
        self.assertEqual(got[0][2], "Verify the _____ against the stored hash value.")

    def test_junk_and_duplicate_clues_are_dropped(self):
        src = 'def alpha_beta(x):\n    """:rtype: bool"""\ndef gamma_delta(x):\n    """Too short."""\n'
        self.assertEqual([e[0] for e in ig.entries(src)], [])

    def test_pool_keeps_one_puzzle_per_clue(self):
        doc = '"""Decide how long to wait before another attempt at the call."""'
        d = make_repo({"a.py": "def alpha_beta(x):\n    %s\n" % doc, "b.py": "def gamma_delta(x):\n    %s\n" % doc})
        self.assertEqual([e[0] for e in ig.pool(d)], ["alpha_beta"])

    def test_unicode_names_have_correct_hint(self):
        self.assertEqual(ig.shape("caf\u00e9_maker"), "4 + 5")
        self.assertEqual(ig.shape("na\u00efve_func"), "5 + 4")
        self.assertEqual(sum(len(w) for w in ig.words_of("na\u00efve_func")), len(ig.scramble("na\u00efve_func", random.Random(1))))
        self.assertEqual(ig.words_of("Base64Encoder"), ["Base", "64", "Encoder"])


class Recheck(unittest.TestCase):
    def test_camel_case_clue_token_with_joined_name_words_leaks(self):
        self.assertTrue(ig.leaks("init_poolmanager", "Initializes a urllib3 PoolManager."))
        self.assertTrue(ig.leaks("make_header", "Build the makeheader for the request."))

    def test_inflections_leak(self):
        for name, clue in (("handle_redirect", "Follow every redirects in the chain"), ("iter_content", "Iterates over the response data"),
                           ("raise_for_status", "Raises an error when it failed"), ("RetryError", "Custom retries logic failed"),
                           ("ReadTimeout", "The server did not answer in time"), ("rebuild_auth", "Remove the authentication header")):
            self.assertTrue(ig.leaks(name, clue), (name, clue))

    def test_unrelated_words_still_pass(self):
        self.assertFalse(ig.leaks("mount", "Registers a connection adapter to a prefix"))
        self.assertFalse(ig.leaks("close", "Cleans up adapter specific items"))
        self.assertFalse(ig.leaks("rewind_body", "Move file pointer back to its recorded starting position"))

    def test_mask_covers_camel_case_and_joined_tokens(self):
        self.assertEqual(ig.mask("raise_http_error", "Raises HTTPError if the request fails."), "______ _________ if the request fails.")
        self.assertEqual(ig.mask("make_header", "Build the makeheader for the request."), "Build the __________ for the request.")
        self.assertEqual(ig.mask("InvalidHeader", "The invalidheader was wrong."), "The _____________ was wrong.")

    def test_mask_mode_keeps_entries_whose_clue_starts_with_a_leaking_word(self):
        src = 'def parse_header(x):\n    """Header values are split on commas and returned as a list."""\n'
        self.assertEqual(ig.entries(src), [])
        got = ig.entries(src, mask_clues=True)
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0][2].startswith("______"))


class Scramble(unittest.TestCase):
    def test_same_letters_never_the_original(self):
        for name in ("fetch_user_profile", "RetryPolicy", "close_all", "abcde"):
            for seed in range(20):
                s = ig.scramble(name, random.Random(seed))
                self.assertEqual(sorted(s), sorted(name.replace("_", "").lower()))
                self.assertNotEqual(s, name.replace("_", "").lower())

    def test_all_same_letter_does_not_hang(self):
        self.assertEqual(ig.scramble("aaaaa", random.Random(1)), "aaaaa")

    def test_check_ignores_case_and_separators(self):
        pz = {"name": "fetch_user_profile"}
        for g in ("fetch_user_profile", "FetchUserProfile", "fetch user profile", "FETCHUSERPROFILE"):
            self.assertTrue(ig.check(g, pz))
        self.assertFalse(ig.check("fetch_user", pz))


class Daily(unittest.TestCase):
    items = [("name%d" % i, "function", "clue number %d here" % i, "f.py", i) for i in range(40)]

    def test_deterministic_and_changes_with_date(self):
        a = ig.daily(self.items, "root", "2026-12-07", 5)
        self.assertEqual(a, ig.daily(self.items, "root", "2026-12-07", 5))
        days = {tuple(p["name"] for p in ig.daily(self.items, "root", "2026-12-%02d" % d, 5)) for d in range(1, 15)}
        self.assertGreater(len(days), 8)

    def test_no_duplicates_within_a_day(self):
        names = [p["name"] for p in ig.daily(self.items, "r", "2026-12-07", 20)]
        self.assertEqual(len(names), len(set(names)))


class Play(unittest.TestCase):
    def test_solve_and_miss_flow(self):
        pzs = ig.daily(TestPool.items(), "r", "2026-12-07", 2)
        lines = []
        solved = ig.play(pzs, [pzs[0]["name"], "wrong", "wrong", "wrong"], out=lines.append)
        self.assertEqual(solved, [True, False])
        self.assertTrue(any(l.strip().startswith("it was") for l in lines))
        self.assertEqual(sum(1 for l in lines if l.strip() == "no"), 3)


class TestPool:
    @staticmethod
    def items():
        return [("alpha_beta", "function", "clue one is here ok", "a.py", 1), ("gamma_delta", "function", "clue two is here ok", "b.py", 2)]


class Cli(unittest.TestCase):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = ig.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_not_a_repo(self):
        self.assertEqual(self.run_main([tempfile.mkdtemp()])[0], 2)

    def test_too_few_names(self):
        d = make_repo({"a.py": SRC})
        code, _, err = self.run_main([d, "--no-prompt"])
        self.assertEqual(code, 2)
        self.assertIn("need 5", err)

    def test_bad_date(self):
        d = make_repo({"a.py": SRC})
        self.assertEqual(self.run_main([d, "--date", "nope", "--no-prompt"])[0], 2)

    def test_full_game_with_the_right_answers(self):
        d = make_repo({"pkg/a.py": SRC})
        pzs = ig.daily(ig.pool(d), ig.git(d, "rev-list", "--max-parents=0", "HEAD").split()[0], "2026-12-07", 3)
        args = [d, "--count", "3", "--date", "2026-12-07", "--no-prompt"]
        for pz in pzs:
            args += ["--guess", pz["name"]]
        code, out, _ = self.run_main(args)
        self.assertEqual(code, 0)
        self.assertIn("score 3/3", out)

    def test_same_puzzle_in_a_clone(self):
        d = make_repo({"pkg/a.py": SRC})
        c = tempfile.mkdtemp()
        subprocess.run(["git", "clone", "-q", d, c + "/x"], check=True, capture_output=True)
        a = self.run_main([d, "--count", "3", "--date", "2026-12-07", "--no-prompt"])[1]
        b = self.run_main([c + "/x", "--count", "3", "--date", "2026-12-07", "--no-prompt"])[1]
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
