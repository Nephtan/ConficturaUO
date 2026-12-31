"""One read-only, account-free projection of the owner's completed local world."""
from collections import deque
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import struct

import lab
import observer_policy as policy
from observer_records import Stream, need, encode, numbers, fingerprint


SOURCE = Path(r"D:\ConficturaUO-main\Saves")
PIN = "d09a63d6b9a0d609793ba34ea6b5c6b35eb465548bc97794ce8b30266f4885de"
# Only the 11 native world payloads. Never enumerate an account or chat directory.
FAMILIES = {"Items": ("bin","idx","tdb"), "Mobiles": ("bin","idx","tdb"),
            "Guilds": ("bin","idx"), "Attachments": ("bin","fpi","ima")}
TOTALS = {"Items": 800483, "Mobiles": 66993, "Guilds": 8}
PAYLOAD = {f"{key}/{key}.{ext}" for key, exts in FAMILIES.items() for ext in exts}
ENVELOPE = [
    ("memory < (192L << 20) && address < (512L << 20)",
     "memory < (1792L << 20) && address < (1792L << 20)")]


def checked(path, directory):
    entry = path.lstat()
    need(not entry.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT and
         (stat.S_ISDIR(entry.st_mode) if directory else
          stat.S_ISREG(entry.st_mode) and entry.st_nlink == 1) and path == path.resolve(), "world-path")
    return entry


def inventory(src, original):
    checked(src.parent, True)
    checked(src, True)
    need(not os.path.lexists(src.parent/"ShardfolkState") and
         {d.name for d in src.iterdir()} == set(FAMILIES) | ({"Accounts", "ChatBeta8"} if original else set()),
         "not-unpaired-legacy-world")
    facts = {}
    for family, extensions in FAMILIES.items():
        folder = src/family
        checked(folder, True)
        need({p.name for p in folder.iterdir()} == {family+"."+e for e in extensions}, "world-inventory")
        for e in extensions:
            key = family+"/"+family+"."+e
            path = src/key
            start = checked(path, False)
            digest = fingerprint(path)
            end = checked(path, False)
            need(start.st_size == end.st_size > 0 and start.st_mtime_ns == end.st_mtime_ns and
                 start.st_ino == end.st_ino, "moving-input")
            facts[key] = [end.st_size, end.st_mtime_ns, digest]
    need(set(facts) == PAYLOAD, "incomplete-world")
    if original:
        need(hashlib.sha256(encode(facts)).hexdigest() == PIN, "changed-world")
    return facts


def check_indices(src):
    # No reading character names, contents, messages or logins. Validate the native
    # type tables and every byte range before passing a copy to World.Load.
    ids = set()
    for name, expected in TOTALS.items():
        root = src/name/name
        data = root.with_suffix(".idx").read_bytes()
        need(len(data) == 4 + 20*expected and struct.unpack_from("<i",data)[0] == expected, "index-count")
        if name != "Guilds":
            with root.with_suffix(".tdb").open("rb") as table:
                count, = struct.unpack("<i",table.read(4))
                need(0 < count < 20000, "type-count")
                for _ in range(count):
                    n = 0
                    for shift in range(0,35,7):
                        b = table.read(1)[0]
                        n |= (b & 127) << shift
                        if b < 128:
                            break
                    need(b < 128 and 0 < n < 4096 and len(table.read(n)) == n, "type-table")
                need(not table.read(1), "type-tail")
        size = root.with_suffix(".bin").stat().st_size
        high = 0
        for key, serial, off, length in struct.iter_unpack("<iiqi",data[4:]):
            need(0 <= off <= size and 0 <= length <= size-off, "index-range")
            if name != "Guilds":
                need(0 <= key < count and serial not in ids, "index-key")
                ids.add(serial)
            high = max(high, off+length)
        need(high == size, "index-tail")


def check_copy(src, orig):
    replica = inventory(src, False)
    need(all((replica[k][0], replica[k][2]) == (orig[k][0], orig[k][2]) for k in PAYLOAD),
         "changed-world-copy")


def stage():
    before = inventory(SOURCE, True)
    destination = lab.safe(lab.stage/"Saves")
    destination.mkdir()
    for key in sorted(PAYLOAD):
        source = SOURCE/key
        checked(source, False)
        dest = lab.safe(destination/key)
        dest.parent.mkdir(exist_ok=True)
        with source.open("rb") as inp, dest.open("xb") as out:
            shutil.copyfileobj(inp, out)
    check_copy(destination, before)
    check_indices(destination)
    need(inventory(SOURCE, True) == before, "input-changed-during-copy")
    return dict(pin=PIN, native=dict(TOTALS), bytes=sum(x[0] for x in before.values()),
                files=len(before), accounts=0, chat=0, savedResidents=0, temporaryResidents=4,
                projection={key:v[2] for key,v in before.items()})


class OwnerEnvelope(policy.Observer):
    """O1.1 handle warnings and hard stops with full-world memory and mixed queues."""
    process_limits = (48, 1792*policy.MIB, 1792*policy.MIB)

    def __init__(self, server):
        super().__init__(server)
        self.all_waiting = deque(maxlen=13)

    def pulse(self, server, number, meter, town, facts):
        if self.stop or self.closed:
            return super().pulse(server, number, meter, town, facts)
        if number:
            need(type(town) is tuple and len(town) == 4 and all(policy.nat(x) for x in town)
                 and town[3] >= town[0], "waiting-size")
            self.all_waiting.append(town[3])
            town = town[:3]
        verdict = super().pulse(server, number, meter, town, facts)
        if policy.rising(self.all_waiting):
            self.stop = policy.decide(list(verdict.why)+["waiting-total"], [])
            return self.stop
        return verdict


class OwnerStream(Stream):
    model_type = OwnerEnvelope

    @classmethod
    def town(cls, n, w, r, s, mobiles):
        if not n:
            return super().town(n, w, r, s, mobiles)
        parts = w.split(":")
        need(len(parts) == 4 and all(v.isascii() and v.isdecimal() and len(v) <= 10
             and str(int(v)) == v for v in parts[1:]), "waiting-schema")
        residents = super().town(n, parts[0], r, s, mobiles)
        active, inactive, total = map(int, parts[1:])
        need(residents[0] + active + inactive == total <= mobiles, "waiting-count")
        return (*residents, total)

    def feed(self, kind, stamp, raw, facts, now, extra):
        if kind == "setup":
            disabled, loaded_items, loaded_mobiles, *roles = numbers(raw.replace(",", " "), 3 + self.resident_count)
            need(not self.setup and 0 < disabled <= 1504 and loaded_items == TOTALS["Items"]
                 and loaded_mobiles == TOTALS["Mobiles"], "owner-world")
            self.expected_accounts = disabled + 1
            raw = ",".join(map(str,roles))
        super().feed(kind, stamp, raw, facts, now, extra)

    def terminal(self):
        return dict(super().terminal(), purpose="owner-visit", input=PIN,
                    disabled=self.expected_accounts - 1 if self.setup else None)


def isolate(meta, rewrite, *, staff_toolbar=False):
    """Both profiles block external services. Real staff keep the native toolbar."""
    scripts = lab.SCRIPT
    a = scripts + "Custom/XMLSpawner/XmlAttach/XmlAttach.cs"
    rewrite(meta, a, [
        ("private class DeserErrorDetails", "internal static bool OwnerLoaded;\n\n        private class DeserErrorDetails"),
        ('"Error deserializing particular attachments."\n                    );\n                }',
         '"Error deserializing particular attachments."\n                    );\n                }\n'
         '                else\n                    OwnerLoaded = true;')])
    rewrite(meta, scripts + "System/Misc/Remote.cs", [
        ('PacketHandlers.Register(0xF1, 0, false, new OnPacketReceive(OnReceive));',
         '// Remote administration is unavailable in this private world.')])
    for path, login in (("System/Misc/ShardPoller.cs", "EventSink_Login"),
                        ("Custom/ThirdParty/Staff Toolbar [2.0]/Toolbar.cs", "OnLogin")):
        if staff_toolbar and login == "OnLogin":
            continue
        rewrite(meta, scripts+path, [(f"EventSink.Login += new LoginEventHandler({login});", "")])


def install(meta, rewrite):
    """Build the full-world overlay in the private stage only. No environment switch."""
    scripts = lab.SCRIPT
    isolate(meta, rewrite)
    book = "public static void {}(NetState state, PacketReader pvSrc)\n        {{"
    rewrite(meta, scripts+"Items/Books/BaseBook.cs", [
        (book.format(method), book.format(method)+"\n            if (state != null) return;")
        for method in ("HeaderChange", "OldHeaderChange", "ContentChange")])
    for name in ("OwnerVisit", "Slots"):
        lab.install(meta, name)
    rewrite(meta, scripts+"LWSlots.cs", [
        ('[CallPriority(-100000)]\n        public static void Initialize()', 'internal static void BindDisabled()'),
        ('File.WriteAllText("_lw/locked.tsv", bound.ToString());', '')])
    watch = scripts + "LWWatchBritain.cs"
    text = (lab.stage/watch).read_text("utf-8-sig")
    factory = text[text.index("        // Ordinary shop constructors"):text.index("        internal static void Start(")]
    shops = text[text.index("            Place(new Carpenter()"):text.index("            PlayerMobile staff = ")]
    lab.require(shops.count("Place(new ") == 8 and "shop.OnAfterSpawn();" in factory, "vendor placement")
    rewrite(meta, watch, [
        (factory, ""), (shops, ""), ("int Shops, Logins;", "int Logins;"),
        ("Session.Locked == 1", "Session.Locked > 0 && OwnerVisit.Intact(account)"),
        ("account.AccessLevel == AccessLevel.GameMaster && World.Mobiles.Count == 0",
         "account.AccessLevel == AccessLevel.Owner && Server.Engines.XmlSpawner2.XmlAttach.OwnerLoaded"),
        ("p.AccessLevel = AccessLevel.GameMaster;", "p.AccessLevel = AccessLevel.Owner;"),
        ('p.Name = "Observer";', 'p.Name = "Local Owner";'),
        ("Guest.AccessLevel == AccessLevel.GameMaster && Accounts.Count == 1",
         "Guest.AccessLevel == AccessLevel.Owner && OwnerVisit.Intact(Guest.Account as Account)"),
        ("Guest != null && Guest.AccessLevel == AccessLevel.GameMaster &&",
         "Guest != null && Guest.AccessLevel == AccessLevel.Owner &&"),
        ('Local Britain only. [BotList   [Where   [Go 3010 1010 5 to return.',
         'Dec 23 world copy. Owner. Four temporary residents. [Go   [Tele   [Where   [BotList   [BotStats')])
    station = scripts + "LWObserverStation.cs"
    rewrite(meta, station, [
        ('string id = Environment.GetEnvironmentVariable("SF_NAME_player");',
         'OwnerVisit.Bind();\n            string id = Environment.GetEnvironmentVariable("SF_NAME_player");'),
        ('GetEnvironmentVariable("LW_STERILE") == "1"', 'GetEnvironmentVariable("LW_STERILE") == "0"'),
        ('NetState.Instances.Count == 0 && Accounts.Count == 0', 'NetState.Instances.Count == 0 && Accounts.Count == Locked'),
        ("Account.AccessLevel = AccessLevel.GameMaster;", "Account.AccessLevel = AccessLevel.Owner;"),
        ("Locked = 1;", 'Check(OwnerVisit.Intact(Account), "owner-only");'),
        ('Emit("setup", String.Join(",", ids));', 'Emit("setup", OwnerVisit.Census() + String.Join(",", ids));'),
        ("m.AccessLevel != AccessLevel.GameMaster", "m.AccessLevel != AccessLevel.Owner"),
        ("Accounts.Count == 1 && Account.Count == 1", "OwnerVisit.Intact(Account) && Account.Count == 1"),
        ("Account.AccessLevel == AccessLevel.GameMaster", "Account.AccessLevel == AccessLevel.Owner"),
        ('case "where":', '''case "gettype":
                case "stats":
                case "world":
                    ++Activity[10];
                    return args.Length == 0;
                case "botroads":
                    ++Activity[10];
                    if (args.Length != 1)
                        return false;
                    string action = args[0].ToLowerInvariant();
                    return action == "tile" || action == "route" || action == "info";
                case "tele":
                case "teleport":
                    ++Activity[11];
                    return args.Length == 0;
                case "botstats":
                    ++Activity[10];
                    return args.Length == 0 || (args.Length == 1 && args[0].ToLowerInvariant() == "fights");
                case "where":'''),
        ('case "go":\n                    ++Activity[11];\n                    return true;',
         '''case "go":
                    ++Activity[11];
                    if (OwnerVisit.Travel(m, args))
                        return true;
                    m.SendMessage("Use [Go for locations, [Go X Y Z or a serial from [BotList.");
                    return false;'''),
        ('Use [Go, [Where, [BotList, [BotWatch or [ObserveClose.',
         'Local Owner. [Go  [Tele  [Where  [BotList  [BotWatch  [BotStats  [ObserveClose')])
    rewrite(meta, scripts+"LWObserverEnvelope.cs", ENVELOPE)
    for name in ("WatchBritain", "ObserverStation", "ObserverEnvelope", "Slots", "OwnerVisit"):
        meta["probes"][name] = lab.sha(lab.stage/scripts/("LW"+name+".cs"))
