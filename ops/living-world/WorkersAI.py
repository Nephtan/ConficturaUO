"""Optional Workers AI adapter for Confictura. Windows, Python 3.13+, standard library only.

The shard sends one restricted ASCII frame to an isolated child. The worker owns
the credential, daily meter and TLS connection. Nothing here loads shard objects.
"""
import ctypes as ct
import ctypes.wintypes as wt
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sqlite3
import ssl
import sys
import threading
import time

HOST = "api.cloudflare.com"
VERSION = "Confictura-Workers-Free-v1"
MAX_CALLS = 100
CEILING = 8000
INPUT_BOUND, OUTPUT_BOUND = 1024, 64
# Reserve the full amount even on failure, cancellation, disconnect or early exit.
CHARGE = (9091 * INPUT_BOUND + 27273 * OUTPUT_BOUND + 999999) // 1000000
assert CHARGE == 12


class Off(Exception):
    """A fixed outcome, never a provider message or credential."""


def insist(valid, code="limit"):
    if not valid:
        raise Off(code)


# Approved fictional vocabulary and wording filter from the M4-242 demonstration.
MODEL = '@cf/google/gemma-4-26b-a4b-it'
# Fictional role aliases make it unnecessary to export or reproduce a name.
ROLES = {
    'Miner': ('Marl', 'miner', 'stone, lantern, pick, ore, echo'),
    'Woodcutter': ('Hazel', 'woodcutter', 'forest, pine, timber, wood'),
    'Builder': ('Bryn', 'builder', 'beams, stone, timber, hearth'),
    'Merchant': ('Fen', 'merchant', 'cloth, market, spices, road'),
    'Mage': ('Arin', 'mage', 'books, candles, ink, stars'),
    'Adventurer': ('Tess', 'adventurer', 'boots, trails, campfire, stories'),
    'Socialite': ('Fennel', 'host', 'laughter, songs, friends, tea'),
    'Crafter': ('Flora', 'crafter', 'tools, craft, bench, work'),
    'Bowcraft': ('Yew', 'bowyer', 'bows, feathers, wood, strings'),
    'Tailoring': ('Iva', 'tailor', 'wool, cloth, needle, thread'),
    'Blacksmith': ('Ember', 'smith', 'forge, hammer, anvil, iron'),
    'Tinkering': ('Tock', 'tinker', 'gears, brass, tools, clock'),
    'Carpentry': ('Ash', 'carpenter', 'timber, pine, sawdust, wood'),
    'Tavern': ('Pipkin', 'innkeeper', 'hearth, bread, soup, tales'),
    'Patron': ('Holly', 'tavern regular', 'friendship, music, stew, fire'),
    'Shop': ('Sable', 'shopkeeper', 'market, spices, shelves, cloth'),
    'Teacher': ('Reed', 'teacher', 'books, practice, ink, stories'),
    'Healer': ('Willow', 'healer', 'herbs, tea, garden, water'),
    'Guard': ('Briar', 'guard', 'lanterns, boots, walls, bells'),
    'Herald': ('Bell', 'herald', 'voices, bells, square, tales'),
    'Trainer': ('Moss', 'animal trainer', 'horses, hay, fields, stables'),
    'Bank': ('Fern', 'bank clerk', 'ink, books, desk, paper'),
    'Official': ('Cedar', 'town official', 'garden, streets, paper, bells'),
    'Courier': ('Swift', 'courier', 'letters, roads, boots, rain'),
    'Story': ('Quill', 'storyteller', 'legends, tales, songs, ink'),
    'Citizen': ('Hearth', 'townsfolk', 'streets, bread, garden, neighbors'),
    'Artisan': ('Oak', 'artisan', 'workshop, hands, tools, work'),
    'Traveler': ('Sky', 'traveler', 'sky, road, camp, wind'),
    'EnRoute': ('Elm', 'wanderer', 'woods, boots, birds, trail'),
    'Double': ('Wren', 'fictional traveling understudy', 'stories, trails, road, music'),
    'Henchman': ('Rook', 'hired companion', 'boots, campfire, company, rest'),
}
TOPICS = {
    'Joy': 'What brings you joy?',
    'Sound': 'What sound do you enjoy most?',
    'Taste': 'What do you like to eat?',
    'Rest': 'How do you like to unwind?',
    'Journey': 'What do you like about a long journey?',
    'Craft': 'What do you like about your craft?',
    'Song': 'What music do you like?',
    'Company': 'What makes good company?',
    'Season': 'What is your favorite season?',
    'Wish': 'What do you dream about?',
    'Scent': 'What is your favorite smell?',
    'Tale': 'What kind of tale do you enjoy?',
    'Why': 'What do you love most about it?',
}
SCENES = frozenset('Quiet Road Company Work Rest Market Tavern Town Outdoors Duty'.split())


def prompt(line):
    insist(type(line) is str and line.isascii() and 0 < len(line) <= 90, "input")
    fields = line.split("|")
    insist(len(fields) == 4, "input")
    role, topic, scene, detail = fields
    insist(role in ROLES and topic in TOPICS and topic != "Why" and scene in SCENES and detail == "-", "input")
    alias, job, images = ROLES[role]
    cues = images.replace(",", "")
    topics = {
        'Joy': cues,
        'Sound': 'sound singing laughter hearing bells',
        'Taste': 'bread apples cheese honey soup stew tea',
        'Rest': 'sitting resting evening hearth reading watching',
        'Journey': 'road stars trail walking journey',
        'Craft': 'work hands tools shaping craft',
        'Song': 'music songs melody singing',
        'Company': 'friends laughter stories company',
        'Season': 'winter spring summer autumn',
        'Wish': 'stars dreams home friends',
        'Scent': 'smell scent aroma',
        'Tale': 'tales stories legends',
        'Why': cues,
    }
    focus = topics[topic]
    other = ('a an the my of on in by with at and after near under around over '
             'warm soft bright gentle quiet first fresh sweet light cold '
             'evening morning fire air rain together hearing sharing seeing ' + cues)
    options = ' '.join(w for w in dict.fromkeys(other.split()) if w not in focus.split())
    insist(set((focus + ' ' + options).split()) <= VOCAB, 'input')
    instruction = (
        f'You are {alias}, a {job}. Mood {scene.lower()}. Write one sensory preference. '
        'Start exactly with I love or I enjoy. Add 4 to 8 lowercase words, then a period. '
        'No names, commands, advice, prices, game facts, quotes or other text. '
        f'Include a word from [{focus}]. Use ONLY these extra words [{options}].'
    )
    question = TOPICS[topic]
    insist(len(instruction) + len(question) <= 600, "input")
    body = dict(model=MODEL, messages=[dict(role="system", content=instruction),
                dict(role="user", content=question)], max_completion_tokens=OUTPUT_BOUND,
                chat_template_kwargs={"enable_thinking": False}, temperature=0.2, stream=False)
    return json.dumps(body, ensure_ascii=True, separators=(",", ":")).encode("ascii")

# Free combinations of sensory details, first person only. No instructions, prices,
# locations for services, commitments, claims about actual people, or action requests.
VOCAB = frozenset("""
a an the my our their its me of at in by to on near after before over through from under around
with beside during between into along as when while against beneath above and or for that like
warm cool cold fresh sweet soft quiet bright deep first last little old new light long slow fine
gentle simple distant early late crisp clear golden good small rich dim blue green red white dark
clean wild sleepy smooth rolling crackling humming glowing hot still steady tiny faint softest
windy rainy snowy sunny dusty fragrant sharp softest best most more especially outside together
well home far away down back slowly softly gently quietly brightly every each day night morning
evening noon midnight dawn dusk sunrise sunset twilight dark shadows sunlight moonlight starlight
moon sun breeze air cloud clouds sky stars star rain storm storms snow mist frost drops raindrops
spring summer autumn fall winter wind winds fire flame flames embers smoke hearth campfire candle
candlelight glow water lake river stream waves sea shore woods trees forest grass leaves leaf paths
fields hills mountains flowers garden roses pine oak earth soil birds birdsong song songs notes tune
tunes melody music flute lute laughter laughing heart joy kindness company friends friendship voices
stories story tales legends dreams adventure journey travel walk walks home tales smell scent aroma
taste flavor sound sounds sight feel warmth rhythm ring ringing clink clinking hiss hissing beat tap
tapping crackle patter pattering whisper rustle rustling hum singing chirping roar whistle whistling
echo splash rush drum chime silence thud clang clatter drip drop falling shining dancing rising
drifting blowing flowing burning cooling warming listening hearing seeing watching walking sitting
reading sharing telling working making crafting building cooking baking playing feeling finding
holding sipping resting enjoying looking thinking talking wandering cutting carving shaping turning
across mingled mixed just right well baked roasted steaming pouring strong honey apples apple cheese
crust crusty butter pie coffee fruit berries milk fresh loaf bowl cup bread tea soup stew spice
hearty food meal simple hands feet hands face eyes heart ears mind fingers boots shoulders skin
wooden leather metal steel blades tools day work town village square home roof roofs tavern barn
lantern lanterns torches lights horses bells stone rain cobblestones road roads trail stories inn
is are falls hits meets sings fills smells sounds tastes feels rings dances shines rises sets blows
burns crackles turns warms drifts spark sparks piece pieces hard patient patience craft well made
""".split()) | frozenset(word for _, _, images in ROLES.values() for word in images.split(', '))


def clean(value):
    insist(type(value) is str and 1 <= len(value) <= 120 and value.isascii() and value.isprintable(), 'content')
    line = value.strip()
    insist(re.fullmatch(r'I (?:love|enjoy|like|prefer|cherish|adore|favor|fancy|find|dream of) [a-z]+(?:,? [a-z]+){1,14}[.!]', line), 'content')
    words = line[:-1].replace(',', '').split()
    insist(5 <= len(words) <= 16 and all(word in VOCAB for word in words[2:]) and
           all(a != b for a, b in zip(words, words[1:])) and len(set(words)) >= 5, 'content')
    return line


def decode(raw):
    """Return only validated speech, a fixed outcome and usable billing counters."""
    try:
        insist(len(raw) <= 65536, 'response')
        doc = json.loads(raw.decode('utf-8'))
        insist(isinstance(doc, dict) and not doc.get('error'), 'response')
        usage = doc.get('usage') or {}
        counts = None
        if type(usage) is dict:
            pair = usage.get('prompt_tokens'), usage.get('completion_tokens')
            if all(type(n) == int and 0 < n < 1000000 for n in pair):
                counts = pair
        choices = doc.get('choices')
        if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
            return 'response', '', counts
        option = choices[0]
        msg = option.get('message')
        if (option.get('finish_reason') != 'stop' or not isinstance(msg, dict) or
                msg.get('role') != 'assistant' or msg.get('tool_calls') or msg.get('function_call') or msg.get('refusal')):
            return 'response', '', counts
        try:
            return 'ok', clean(msg.get('content')), counts
        except Off:
            return 'content', '', counts
    except (UnicodeError, ValueError, TypeError, RecursionError, Off):
        return 'response', '', None


class Credential(ct.Structure):
    _fields_ = [
        ("Flags", wt.DWORD), ("Type", wt.DWORD), ("TargetName", wt.LPWSTR),
        ("Comment", wt.LPWSTR), ("LastWritten", wt.FILETIME),
        ("CredentialBlobSize", wt.DWORD), ("CredentialBlob", ct.c_void_p),
        ("Persist", wt.DWORD), ("AttributeCount", wt.DWORD),
        ("Attributes", ct.c_void_p), ("TargetAlias", wt.LPWSTR), ("UserName", wt.LPWSTR),
    ]


def credential(target):
    api = ct.WinDLL("Advapi32.dll", use_last_error=True)
    ptr = ct.POINTER(Credential)()
    api.CredReadW.argtypes = (wt.LPCWSTR, wt.DWORD, wt.DWORD, ct.POINTER(type(ptr)))
    api.CredReadW.restype = wt.BOOL
    api.CredFree.argtypes = (ct.c_void_p,)
    api.CredFree.restype = None
    insist(api.CredReadW(target, 1, 0, ct.byref(ptr)), "credentials")
    try:
        record = ptr.contents
        size = record.CredentialBlobSize
        insist(record.CredentialBlob and 0 < size <= 512 and size % 2 == 0, "credentials")
        key = ct.wstring_at(record.CredentialBlob, size // 2).removesuffix("\0")
        account = record.UserName
        insist(re.fullmatch(r"[0-9a-fA-F]{32}", account or "") and
               re.fullmatch(r"[a-zA-Z0-9._~-]{30,256}", key), "credentials")
        return account.lower(), key
    finally:
        if ptr.contents.CredentialBlob:
            ct.memset(ptr.contents.CredentialBlob, 0, ptr.contents.CredentialBlobSize)
        api.CredFree(ptr)


def signature(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Site:
    def __init__(self, root, user):
        # Versioned, per-Windows-user configuration outside the checkout and world.
        self.root = root
        self.id = signature(str(root).lower())[:24]
        self.target = "Confictura.LivingWorld.WorkersAI." + self.id
        self.home = user / "Confictura" / "LivingWorld"
        self.ready = self.home / (self.id + ".v1")
        insist(self.home.is_absolute() and not self.home.is_relative_to(root) and
               self.home.resolve() == self.home, "credentials")

    def config(self, account):
        return "\n".join([VERSION, sys.executable, signature(account)]) + "\n"

    def meter(self, account):
        # All installs using the same Windows identity and Cloudflare account
        # draw from one ledger. Its name and records contain no credentials.
        return self.home / signature(account) / "usage.sqlite3"

    def approved(self):
        insist(self.ready.is_file() and self.ready.stat().st_size <= 1024 and
               self.ready.resolve() == self.ready, "credentials")
        account, token = credential(self.target)
        insist(self.ready.read_bytes() == self.config(account).encode("utf-8"), "credentials")
        return account, token


def connect(path):
    insist(path.is_file() and path.resolve() == path)
    conn = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=0.15, isolation_level=None)
    try:
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("BEGIN IMMEDIATE")
        return conn
    except Exception:
        conn.close()
        raise


@contextmanager
def transaction(path, now):
    with closing(connect(path)) as db:
        row = db.execute("SELECT day, baseline, attempts, last, retry, locked FROM meter WHERE id=1").fetchone()
        insist(row and all(type(value) is int and value >= 0 for value in row))
        day, baseline, attempts, last, retry, locked = row
        insist(day == last // 86400 and last <= now and baseline <= 10000 and
               attempts <= MAX_CALLS and locked in (0, 1))
        if day < now // 86400:
            baseline = attempts = 0
        state = dict(day=now // 86400, baseline=baseline, attempts=attempts, last=now,
                     retry=retry, locked=locked)
        yield state
        db.execute("UPDATE meter SET day=:day,baseline=:baseline,attempts=:attempts,"
                   "last=:last,retry=:retry,locked=:locked WHERE id=1", state)
        db.commit()


def provision(site, account, observed, now):
    insist(type(observed) is int and 0 <= observed <= CEILING - CHARGE)
    path = site.meter(account)
    if not path.parent.exists():
        # Explicit operator initialization only. Lost or damaged state never
        # makes the reply path assume an unused day.
        insist(not site.ready.exists())
        path.parent.mkdir(parents=True, exist_ok=False)
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE meter(id INTEGER PRIMARY KEY, day, baseline, attempts, last, retry, locked)")
            db.execute("INSERT INTO meter VALUES(1,?,?,0,?,0,0)", (now // 86400, observed, now))
            db.commit()
    with transaction(path, now) as state:
        state["baseline"] = max(state["baseline"], observed)
        # Reconfirmation can clear a credential refusal. It cannot buy quota.
        state["locked"] = 0
    stage = site.ready.with_suffix(".new")
    with stage.open("xb") as file:
        file.write(site.config(account).encode("utf-8"))
        file.flush()
        os.fsync(file.fileno())
    os.replace(stage, site.ready)


def reserve(path, now):
    with transaction(path, now) as state:
        insist(not state["locked"] and now // 86400 == (now + 6) // 86400)
        insist(state["attempts"] < MAX_CALLS and
               state["baseline"] + (state["attempts"] + 1) * CHARGE <= CEILING)
        insist(now >= state["retry"], "backoff")
        state["attempts"] += 1
        state["retry"] = now + 60
        return state["day"], state["attempts"]


def settle(path, ticket, result, now):
    reason, answer, usage, retry = result
    with transaction(path, now) as state:
        insist((state["day"], state["attempts"]) == ticket)
        if usage is not None and (usage[0] > INPUT_BOUND or usage[1] > OUTPUT_BOUND):
            reason = "limit"
            state["locked"] = 1
        if reason == "ok" and usage is None:
            reason = "response"
        if reason in ("credentials", "paid"):
            state["locked"] = 1
            reason = "credentials"
        if reason == "exhausted":
            retry = (state["day"] + 1) * 86400 - now
            reason = "limit"
        state["retry"] = now + (1 if reason == "ok" else max(60, retry))
    return reason, answer if reason == "ok" else ""


def delay(header, now):
    try:
        if header and header.isascii() and header.isdecimal():
            seconds = int(header)
        else:
            seconds = int(parsedate_to_datetime(header).timestamp()) - now + 1
        if seconds > 365 * 86400:
            return 365 * 86400
        return max(300, seconds)
    except (TypeError, ValueError, AttributeError, OverflowError):
        return 300


def service_response(response, now):
    # Never follow a redirect or surface a provider message. Read at most 64 KiB.
    if response.getheader("Content-Encoding", "identity").lower() != "identity" or (
            response.length is not None and response.length > 65536):
        return "response", "", None, 60
    raw = response.read(65537)
    if response.status == 200:
        return (*decode(raw), 0)
    codes = set()
    if len(raw) <= 65536 and response.status in (403, 429):
        try:
            items = json.loads(raw.decode("utf-8")).get("errors")
            if isinstance(items, list):
                codes = {item.get("code") for item in items[:16] if isinstance(item, dict)
                         and type(item.get("code")) is int}
        except (ValueError, AttributeError, RecursionError):
            pass
    if response.status == 429:
        if 3036 in codes:
            return "exhausted", "", None, 0
        return "capacity", "", None, delay(response.getheader("Retry-After"), now)
    if response.status in (401, 403):
        return ("paid" if 5035 in codes else "credentials"), "", None, 60
    return "unavailable", "", None, 60


def send(account, key, body):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    connection = http.client.HTTPSConnection(HOST, timeout=2.9, context=context)
    try:
        path = "/client/v4/accounts/" + account + "/ai/v1/chat/completions"
        connection.request("POST", path, body, {"Authorization": "Bearer " + key,
                                              "Content-Type": "application/json"})
        return service_response(connection.getresponse(), int(time.time()))
    finally:
        connection.close()


def answer(site, frame):
    body = prompt(frame)
    account, key = site.approved()
    path = site.meter(account)
    ticket = reserve(path, int(time.time()))
    try:
        result = send(account, key, body)
    except TimeoutError:
        result = ("timeout", "", None, 60)
    except Exception:
        result = ("unavailable", "", None, 60)
    return settle(path, ticket, result, int(time.time()))


def reply(site):
    deadline = threading.Timer(3.45, os._exit, args=(24,))
    deadline.daemon = True
    deadline.start()
    try:
        data = sys.stdin.buffer.read(121)
        insist(data.startswith(b"installed|v1|") and data.count(b"\n") == 1 and data.endswith(b"\n") and
               len(data) < 121 and data.isascii(), "input")
        status, text = answer(site, data[13:-1].decode("ascii"))
    except Off as exc:
        status, text = str(exc), ""
    except Exception:
        status, text = "unavailable", ""
    # No diagnostics, traces or transcript on stderr.
    sys.stdout.buffer.write((status + "|" + text + "\n").encode("ascii"))
    sys.stdout.buffer.flush()


def main():
    insist(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
           sys.version_info >= (3, 13) and os.name == "nt", "Use Windows Python 3.13+ with -I -S -B.")
    site = Site(Path(__file__).resolve().parents[2], Path(os.environ["LOCALAPPDATA"]))
    if sys.argv[1:] == ["--reply"]:
        reply(site)
    elif sys.argv[1:] == ["--target"]:
        print("Windows Generic Credential target for this installation:", site.target)
    elif sys.argv[1:] == ["--prepare"]:
        insist(sys.stdin.isatty(), "Interactive setup only.")
        account = credential(site.target)[0]
        print("Confirm a dedicated Workers Free account and unchanged model rates. No paid access.")
        print("Include unreported usage. No inference or plan lookup is performed here.")
        day = datetime.now(timezone.utc).date().isoformat()
        confirm = input("Type FREE followed by a space and " + day + " to confirm: ")
        insist(confirm == "FREE " + day, "Setup cancelled.")
        used = int(input("Upper bound on neurons already used today (UTC), including other callers: "))
        insist(day == datetime.now(timezone.utc).date().isoformat())
        provision(site, account, used, int(time.time()))
        print("Prepared. Assistance stays off until an Administrator turns it on.")
    elif sys.argv[1:] == ["--status"]:
        account = site.approved()[0]
        with closing(connect(site.meter(account))) as db:
            day, attempts, locked = db.execute("SELECT day,attempts,locked FROM meter WHERE id=1").fetchone()
        print("Prepared. Credential present. Today's reserved calls:",
              attempts if day == int(time.time()) // 86400 else 0, "of", MAX_CALLS,
              "Locked:", bool(locked), "No network check.")
    else:
        raise Off("Specify --target, --prepare or --status.")


if __name__ == "__main__":
    try:
        main()
    except Off as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit("Workers AI unavailable. Check the service account, Python, setup and meter.")
