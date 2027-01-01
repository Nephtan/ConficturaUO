"""Offline check of the approved frame grammar. Never run the worker or read its vault."""
from contextlib import chdir
from itertools import product
import ast
import json
import sys

import free_component as f
import lab


def check():
    assert __debug__
    script = f.build(lab.research)
    assert f.digest(script) == f.WORKER
    # Reverse all three edits, including the new function. No change to the
    # actual request, authorization, quota, timing, refusal or decoding paths.
    extra = (f.ROOT/"word_choices.py.txt").read_text("utf-8").strip()
    restored = (script.decode().replace(extra+"\n\n\n", "")
                .replace("ROOT/'LivingWorldFree/worker.py'", "ROOT/'Dialogue/worker.py'")
                .replace("    body = guided_prompt(line)\n", "    body = prompt(line)\n"))
    assert (lab.research/"Dialogue/worker.py").read_text("utf-8") == restored
    tree = ast.parse(script)
    only = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "guided_prompt"]
    assert len(only) == 1
    with chdir(lab.research):
        sys.path[:0] = [str(lab.research/name) for name in ("Dialogue", "Lab")]
        import voices
    assert f.digest((lab.research/"Dialogue/voices.py").read_bytes()) == "4695b8d0d3a42c3de67b8fcbeaa6e21049c10720d46df47cef3bb0cd2f63e051"
    ctx = dict(json=json, prompt=voices.prompt, insist=voices.insist)
    exec(compile(ast.Module(body=only, type_ignores=[]), "words", "exec"), ctx)
    guided = ctx["guided_prompt"]
    checks = longest = 0
    for fields in product(voices.ROLES, voices.TOPICS, voices.SCENES, ["-"]+sorted(voices.DETAILS)):
        line = "|".join(fields)
        old, data = json.loads(voices.prompt(line)), json.loads(guided(line))
        system = data["messages"][0].pop("content")
        original = old["messages"][0].pop("content")
        assert old == data and system != original and system.isascii()
        assert data["max_completion_tokens"] == 64 and not data["stream"]
        n = len(system) + len(data["messages"][1]["content"])
        assert n <= 600
        longest = max(longest, n)
        checks += 1
    assert checks == 31*13*10*18
    for line in ("", "Socialite|Joy|Quiet|word", "Name|Joy|Quiet|-", "Double|Joy|Here|-",
                 "Double|Purchase|Quiet|-", "Guard|Joy|Market|tea|word", "Guard|Joy|Quiet|2"):
        try:
            guided(line)
        except voices.Off:
            continue
        raise AssertionError("Accepted invalid parameter")
    text = "I love hearing laughter by the fire."
    for fields, reason in [({}, "ok"), ({"role": "system"}, "response"),
                           ({"refusal": "declined"}, "response"), ({"tool_calls": [1]}, "response"),
                           ({"content": "I will sell you a house."}, "content"),
                           ({"content": "I love the price of gold."}, "content"),
                           ({"content": "I love rain rain rain."}, "content"),
                           ({"content": "I love hearing " + "soft " * 23 + "rain."}, "content")]:
        message = dict(role="assistant", content=text) | fields
        body = dict(choices=[dict(finish_reason="stop", message=message)])
        assert voices.decode(json.dumps(body).encode())[:2] == (reason, text if reason == "ok" else "")
    assert not set(sys.modules) & {"worker", "CloudflareCheck"}
    print("worker", f.WORKER, "frames", checks, "maximum prompt", longest,
          "7 rejected inputs, 8 decoder controls. Offline only.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Requires assertions")
    check()
