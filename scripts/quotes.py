"""Which of the user's messages may be quoted on a page. Shared by year.py and moments.py."""
import re

NOISE = re.compile(r"^\s*(<|\[|```|\{|caveat)", re.I)
PATHISH = re.compile(r"[A-Za-z]:[\\/]|/Users/|/home/|\\\\|~[\\/]|https?://")
SECRET = re.compile(
    r"[\w.+-]+@[\w-]+\.\w{2,}"                                                       # email address
    r"|\b(?:sk|pk|rk|gh[opsu]|github_pat|hf|xox[abps]|glpat|npm)[-_][A-Za-z0-9_-]{8,}"  # API keys by prefix
    r"|\bAKIA[0-9A-Z]{12,}|\bAIza[\w-]{20,}|\beyJ[\w-]{10,}\.[\w-]{5,}"
    r"|(?:password|passwd|api[ _-]?key|secret|token|密码|口令|密钥|验证码)\s*(?:is|是|[:=：])\s*\S"
    r"|(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)"                                      # mainland China mobile number
    r"|(?<!\d)\d{3}[- .]\d{3}[- .]\d{4}(?!\d)"                                       # US phone number
    r"|(?<!\d)\d{13,19}(?!\d)", re.I)                                                # card or ID number


def private(text):
    """Holds a local path, a link, an email address, a key, a password or a phone number, as far as a pattern can tell."""
    return bool(PATHISH.search(text) or SECRET.search(text))


def said(text):
    """A message that reads as something the user said, or None: pastes, commands, notifications and anything private()
    are not quoted."""
    t = (text or "").strip()
    if not t or "\n" in t or NOISE.match(t) or private(t):
        return None
    return t


def short(t, n=34):
    return t if len(t) <= n else t[: n - 1] + "…"
