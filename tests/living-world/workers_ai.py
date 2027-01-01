"""All transport, identity and clock inputs here are synthetic. Never opens the vault."""
import io
import itertools
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ops/living-world"))
import WorkersAI as worker

NOW = 2_000_000_000
FRAME = "Socialite|Joy|Quiet|-"
LINE = "I enjoy the warm tea."
ACCOUNT = "1" * 32
VALID = ("ok", LINE, (131, 7), 0)


class Response:
    def __init__(self, status, doc, headers=None):
        self.status = status
        self.data = json.dumps(doc).encode()
        self.length = len(self.data)
        self.headers = headers or {}

    def read(self, n):
        return self.data[:n]

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


def result(status, code, headers=None):
    return worker.service_response(Response(status, {"errors":[{"code": code}]}, headers), NOW)


def completion(text):
    return {"usage":{"prompt_tokens":131,"completion_tokens":7}, "choices":[
        {"finish_reason":"stop","message":{"role":"assistant","content":text}}]}


class WorkersTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        folder = Path(self.temp.name).resolve()
        self.site = worker.Site(folder / "install", folder / "profile")
        self.path = self.site.meter(ACCOUNT)
        self.vault = self.enterContext(patch.object(worker, "credential", return_value=(ACCOUNT,"opaque")))
        self.send = self.enterContext(patch.object(worker, "send", return_value=VALID))
        self.clock = self.enterContext(patch.object(worker.time, "time", return_value=NOW))

    def opt(self, used=0):
        worker.provision(self.site, ACCOUNT, used, int(self.clock()))

    def answer(self):
        return worker.answer(self.site, FRAME)

    def test_shapes_and_private_data(self):
        for role, topic, mood in itertools.product(worker.ROLES, set(worker.TOPICS)-{"Why"}, worker.SCENES):
            data = json.loads(worker.prompt("|".join([role,topic,mood,"-"])))
            self.assertEqual(data["messages"][1]["content"], worker.TOPICS[topic])
            self.assertEqual(data["model"], "@cf/google/gemma-4-26b-a4b-it")
            self.assertEqual(data["max_completion_tokens"], 64)
            self.assertEqual(len(data["messages"]), 2)
        for frame in ("raw", FRAME+"|extra", FRAME.replace("Socialite","My Name"), FRAME[:-1]+"tea",
                      FRAME.replace("Quiet","home 50"), FRAME.replace("Joy","Why"),
                      FRAME.replace("Joy","Trade"), FRAME.replace("Joy","Attack"),
                      "Double|Joy|Quiet|[staff", FRAME+"\n"):
            with self.assertRaises(worker.Off):
                worker.answer(self.site, frame)
        self.vault.assert_not_called()
        self.send.assert_not_called()

    def test_responses(self):
        accept = lambda s: worker.service_response(Response(200, completion(s)), NOW)
        self.assertEqual(accept(LINE), VALID)
        for reply in ("I love gold payments here.", "[Save", "I will pay you now.", "Hello. " + LINE,
                      "I enjoy the warm tea.\n", "I enjoy " + "tea "*80, "I enjoy my 2 cups."):
            self.assertEqual(accept(reply)[0:2], ("content",""))
        self.assertEqual(result(429,3036)[0],"exhausted")
        self.assertEqual(result(429,3040,{"Retry-After":"777"})[3],777)
        self.assertEqual(result(429,3040)[3],300)
        self.assertEqual(result(403,5035)[0],"paid")
        for status in (302,401,403,429,500,503):
            self.assertEqual(result(status,0)[1],"")
        self.assertEqual(result(200,0)[0],"response")
        self.assertEqual(worker.service_response(Response(200, completion("a"*70000)),NOW)[0],"response")

    def test_off_and_setup(self):
        with self.assertRaises(worker.Off):
            self.answer()
        self.vault.assert_not_called()
        self.opt()
        self.send.assert_not_called()
        self.assertEqual(self.answer(), VALID[:2])
        self.vault.assert_called_once_with(self.site.target)
        self.assertEqual(self.send.call_args.args[2],worker.prompt(FRAME))
        self.vault.return_value = ("2"*32,"other")
        with self.assertRaises(worker.Off):
            self.answer()
        self.assertEqual(self.send.call_count,1)
        for f in self.path, self.site.ready:
            self.assertNotIn(b"opaque", f.read_bytes())
            self.assertNotIn(ACCOUNT.encode(), f.read_bytes())
            self.assertNotIn(LINE.encode(), f.read_bytes())

    def test_timeout_and_retry_after(self):
        self.opt()
        self.send.side_effect = TimeoutError
        self.assertEqual(self.answer(), ("timeout",""))
        self.clock.return_value += 2
        with self.assertRaisesRegex(worker.Off,"backoff"):
            self.answer()
        self.send.side_effect = None
        self.send.return_value = result(429,3040,{"Retry-After":"888"})
        self.clock.return_value = NOW+60
        self.assertEqual(self.answer(), ("capacity",""))
        self.clock.return_value += 887
        with self.assertRaisesRegex(worker.Off,"backoff"):
            self.answer()
        self.assertEqual(self.send.call_count,2)
        self.clock.return_value += 1
        self.send.side_effect = OSError
        self.assertEqual(self.answer(), ("unavailable",""))

    def test_free_only(self):
        self.opt()
        self.send.return_value = result(429,3036)
        self.assertEqual(self.answer(), ("limit",""))
        self.clock.return_value += 600
        self.opt()
        with self.assertRaises(worker.Off):
            self.answer()
        self.clock.return_value = (NOW//86400+1)*86400
        self.send.return_value = result(403,5035)
        self.assertEqual(self.answer(), ("credentials",""))
        self.clock.return_value += 86400
        with self.assertRaises(worker.Off):
            self.answer()
        self.assertEqual(self.send.call_count,2)

    def test_debit_before_network_and_no_reset(self):
        self.opt(worker.CEILING-worker.CHARGE)
        worker.reserve(self.path,NOW)  # A stopped child never settled.
        self.clock.return_value += 120
        self.opt(0)
        with self.assertRaises(worker.Off):
            self.answer()
        self.send.assert_not_called()
        self.clock.return_value += 86400
        for i in range(worker.MAX_CALLS):
            self.clock.return_value += 2
            self.assertEqual(self.answer(), VALID[:2])
        self.clock.return_value += 2
        with self.assertRaises(worker.Off):
            self.answer()
        self.assertEqual(self.send.call_count,100)

    def test_meter_fault(self):
        self.opt()
        self.path.write_bytes(b"invalid")
        with self.assertRaises((worker.Off,sqlite3.Error)):
            self.answer()
        self.path.unlink()
        with self.assertRaises(worker.Off):
            self.answer()
        with self.assertRaises(worker.Off):
            self.opt()
        self.send.assert_not_called()

    def test_bad_billing_or_clock(self):
        self.opt()
        self.clock.return_value -= 1
        with self.assertRaises(worker.Off):
            self.answer()
        self.clock.return_value = NOW
        self.send.return_value = ("ok",LINE,(1025,64),0)
        self.assertEqual(self.answer(),("limit",""))
        self.clock.return_value += 1000
        with self.assertRaises(worker.Off):
            self.answer()
        self.assertEqual(self.send.call_count,1)

    def test_bad_pipe(self):
        process = subprocess.run([sys.executable,"-I","-S","-B",worker.__file__,"--reply"],
                                 input=b"installed|v1|Socialite|Joy|Quiet|-\nagain\n",
                                 capture_output=True,timeout=7)
        self.assertEqual((process.stdout,process.stderr,process.returncode), (b"input|\n",b"",0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
