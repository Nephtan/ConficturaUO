"""Read retained synthetic speech evidence. No server, provider imports or secrets."""
from collections import Counter
from hashlib import sha256
import ast
import json
import re
from zipfile import ZipFile

import lab

E = lab.research / "Evidence"
S = "Data/Scripts/Custom/Shardfolk/"
PINS = {
    "10/dy3-voice": "d00b98a4e102773731c820aba89b47bd968ad692f2b2654cbddb104c2093e6c6",
    "10/dy4-voice": "8058af19bcf87554f51256a5102da7803f2dfda771a278eaffd6af19233ff7ed",
    "09/night-eq7": "75a7556ebbdd4d6b4b209cd693d9205ed64db5bf06b6810c72827484e965918f",
    "11/return-eo8": "c07afdbf0e0922c3b2c2a654694781329ae58b83af6785f6d1c13ab0e6869219",
    "11/return-eo9": "49af7c98aac031645259fa764c8a528e6846cc46d7e387293dd0b3c797a6f572",
    "10/checkpoint-b132335ab574": "e374c3361af2217b3464e226dab4ffaeddc876b5af51a11851c08af5230be43d",
    "11/checkpoint-72a09b933e44": "ad56dd246dae8e65678953980c374d1970d9de2002b2b32d442996614463744e",
    "11/checkpoint-c4a982d8b0bd": "2c9c2dba584ce174f9943d5bac1bbff8c157af9375b08fea17e24972baf8b138",
    "10/worker-4695b8d0d3a4": "e07ef09ff1517b183beabf955f6e7ec71653b5e63b1f91e3c742d37d63b8a25c",
    "10/topics-36f51fd08f37": "29236249550c7869ceaf04d01640e53cbb653e3851d76fde774058662be89647"
}


def read(stem):
    file = E/(stem+".json")
    assert lab.sha(file) == PINS[stem]
    return json.loads(file.read_text("utf-8-sig"))


def sources(checkpoint):
    scope = checkpoint["candidate"][:12]
    result = {}
    with ZipFile(lab.research/"Recovery/Source"/scope/"delta.zip") as archive:
        for file in ("SocialTalk", "LocalTalk", "DialogueProvider", "ResidentRegistry", "Acquaintance"):
            path = S+file+".cs"
            data = archive.read("TestShard/"+path)
            assert sha256(data).hexdigest() == checkpoint["delta"][path]
            result[file] = data.decode("utf-8-sig").replace("\r\n","\n")
    return result


def visit(key, base):
    data = read(key)
    assert data["candidate"] == base["candidate"]
    assert len(data["clients"]) == 2
    for name,digest in data["sessions"]:
        assert lab.sha(E/"00"/name/"session.json") == digest
    pictures = data.get("art") or data.get("views") or data["photos"]
    for image,digest in pictures.items():
        name = "eq7-"+image+".jpg" if "photos" in data else image
        assert lab.sha(E/key[:2]/name) == digest
    if "journals" in data:
        assert set(data["journals"]) == {"player","player2"} and len(set(data["journals"].values())) == 2
    print(key,"sessions",len(data["sessions"]),"image hashes",len(pictures))
    return data


def events(early, later):
    normal = visit("10/dy3-voice",early)
    stalled = visit("10/dy4-voice",early)
    assert (normal["questions"],normal["delivered"],normal["crossPlayerMs"]) == (12,10,39248)
    assert [r[0] for r in normal["timing"]] == "detail ok detail content backoff topic ok topic ok".split()
    assert (stalled["questions"],stalled["delivered"]) == (7,4)
    assert [r[0] for r in stalled["timing"]] == "topic timeout backoff topic discarded topic discarded".split()
    for tag,shift in (("eo8","early"),("eo9","late")):
        data = visit("11/return-"+tag,later)
        assert data["shift"] == shift
        speech = data["speaking"]
        assert sorted(Counter(r[1] for r in speech).values()) == [3,5]
        assert Counter(r[3] for r in speech) == {"Resident/Memory":6,"Resident/Work":1,"Resident/Day":1}
    party = visit("09/night-eq7",later)
    assert lab.sha(lab.research/"Lab/PartyNight.cs") == party["probe"]
    assert lab.sha(lab.research/"Lab/party_night.py") == party["validator"]
    order = ["reply","slow","before-late","after-late"]
    stages = [r for r in party["rows"] if r[1] in order]
    assert [r[1] for r in stages] == order
    reply,pending,before,after = stages
    assert len(party["rows"]) == 64 and int(reply[0]) < int(pending[0]) < int(before[0]) <= int(after[0])
    assert pending[6] == "False" and pending[53:57] == ["True"]*3+["1"]
    assert before[6] == "True" and before[53:57] == ["False"]*3+["1"] and before[2:] == after[2:]
    assert all(r[56] == "1" for r in party["rows"][party["rows"].index(reply):])


def method(source, name):
    signature = r"^        (?:internal|private|public) static [^\n(]+ \b"+name+r"\([^\n]*\n        \{.*?^        \}"
    hit, = re.findall(signature,source,re.M|re.S)
    return hit


def code(starts, day, current, checkpoint):
    compiled = read("10/topics-36f51fd08f37")
    assert compiled["result"] == "subjects=17 uniqueLines=34 checks=187"
    for name in ("SocialTalk","LocalTalk","DialogueProvider"):
        path = S+name+".cs"
        assert (lab.root/path).read_text("utf-8-sig") == current[name]
        assert compiled["source"][name+".cs"] == checkpoint["delta"][path]
    for key, names in (("ResidentRegistry",("IsHumanOnline",)), ("Acquaintance",("Key","Recognizable","Spoke"))):
        candidate = (lab.root/S/(key+".cs")).read_text("utf-8-sig")
        for name in names:
            assert all(method(old[key],name) == method(candidate,name) for old in (starts,day,current)), name
    assert current["DialogueProvider"] == day["DialogueProvider"]
    for name in ("SetTalk","Reset","Opted","ContinueWith","Prior","ClearConversations"):
        assert method(starts["SocialTalk"],name) == method(day["SocialTalk"],name) == method(current["SocialTalk"],name), name
    for name in ("Interrupt","Disconnected","Deliver"):
        assert method(day["LocalTalk"],name) == method(current["LocalTalk"],name)
    # Check the shared pending work and late reply path, not just its public name.
    start = "private sealed class CompanionReply"
    def block(s):
        return s[s.index(start):s.index("private static void Heard(")]
    assert block(day["LocalTalk"]) == block(current["LocalTalk"])


def vocabulary(game, checkpoint):
    trial = read("10/worker-4695b8d0d3a4")
    policy = trial["policy"]
    assert policy["candidate"] == checkpoint["candidate"]
    supplement = lab.research/"Recovery/Source/worker-4695b8d0d3a4.zip"
    assert lab.sha(supplement) == "928071609182aaef91dffced308dc498a26af019ffec53cd4c850bff1a33c952"
    for module in ("allowance.py","worker.py","voices.py"):
        key = "Dialogue/"+module
        assert lab.sha(lab.research/key) == trial["code"][module]
        if module != "voices.py":
            assert checkpoint["dialogue"][key] == trial["code"][module]
        else:
            assert checkpoint["dialogue"][key] == policy["before"]
    with ZipFile(supplement) as z:
        source = z.read("Dialogue/voices.py")
        assert sha256(source).hexdigest() == trial["code"]["voices.py"]
    # Read literal keys only. Never load the worker or an allowance record.
    table = {s.targets[0].id:s.value for s in ast.parse(source).body if isinstance(s,ast.Assign)}
    roles, topics = [set(ast.literal_eval(table[x])) for x in ("ROLES","TOPICS")]
    def words(name):
        return set(table[name].args[0].func.value.value.split())
    def enum(name):
        values = game["LocalTalk"].split("enum "+name,1)[1].split("{",1)[1].split("}",1)[0]
        return [s.strip() for s in values.split(",")]
    def script(name):
        return (lab.root/S/(name+".cs")).read_text("utf-8-sig")
    voices = set(enum("Voice")) - {"None","Resident","Hostile","Animal"}
    jobs = set(re.findall(r'"(\w+)"',script("ResidentRegistry").split("string[] SavedJobs =",1)[1].split(";",1)[0]))
    trades = set(re.findall(r"SkillName\.(\w+)",script("CraftChoice").split("SkillName[] Trades =",1)[1].split(";",1)[0]))
    assert 'return Logger(person) ? "Woodcutter" : person.Job;' in method(script("FieldWork"),"Occupation")
    assert roles == set(policy["incoming"]) == voices | jobs | trades | {"Woodcutter"}
    local = game["LocalTalk"]
    social = game["SocialTalk"]
    subjects = enum("Topic")
    assert set(subjects[subjects.index("Joy"):subjects.index("Why")+1]) == topics
    assert 'topic <= (int)Topic.Why' in method(social,"Personal")
    assert "social && topic != Topic.Why && e.Type == MessageType.Regular && Opted(visitor)" in method(local,"Listen")
    assert 'answer.Occupation + "|" + topic + "|" + answer.Scene + "|" + noun' in method(local,"Listen")
    nouns = set(re.findall(r'"(\w+)"',social.split("string[] Nouns =",1)[1].split(";",1)[0]))
    scenes = set(re.findall(r'return "(\w+)";',method(social,"Mood")))
    assert words("DETAILS") == nouns and scenes <= words("SCENES")
    cases = trial["cases"]
    assert len(cases) == 12 and cases["good"]["code"] == "ok"
    assert all(c["code"] != "ok" for mode,c in cases.items() if mode != "good")
    assert policy["localTransportCalls"] == 0 and policy["blockedInputs"] == 15 and policy["blockedOutputs"] == 20
    print("Vocabulary",len(roles),"role labels incl. legacy,",len(topics)-1,"eligible topics,",
          len(scenes),"moods,",len(nouns),"possible one-use words")


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    a = read("10/checkpoint-b132335ab574")
    b = read("11/checkpoint-72a09b933e44")
    c = read("11/checkpoint-c4a982d8b0bd")
    events(a,b)
    current = sources(c)
    code(sources(a),sources(b),current,c)
    vocabulary(current,c)
    print("Historical controls and shared paths only. No client, worker or provider launched.")


if __name__ == "__main__":
    main()
