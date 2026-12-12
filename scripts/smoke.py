"""Exercise the installed stdio server with an isolated macOS user dictionary."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def check(binary, home):
    data = home / "Library/Application Support/com.karukan.karukan-im"
    words = data / "user_dicts"
    words.mkdir(parents=True)
    expected = "仮名変換試験"
    (words / "smoke.tsv").write_text(f"かな\t{expected}\t名詞\t\n", encoding="utf8")
    (data / "config.toml").write_text(
        '[conversion]\nlive_conversion = false\nstrategy = "main"\nmodel = "local"\n'
        f'[models]\nlocal = {json.dumps(str(home / "absent.gguf"))}\n'
        '[learning]\nenabled = false\n'
    )

    calls = [("init", {})]
    calls.extend(("process_key", {"keysym": ord(key)}) for key in "kana ")
    # An exact user dictionary entry is the first candidate.
    calls.extend([("select_candidate", {"page_index": 0}), ("status", {})])
    requests = [dict(jsonrpc="2.0", id=i, method=method, params=params)
                for i, (method, params) in enumerate(calls)]
    result = subprocess.run(
        [binary], input="".join(json.dumps(req) + "\n" for req in requests),
        env={**os.environ, "HOME": str(home), "HF_HOME": str(home / "hf")},
        stdout=subprocess.PIPE, text=True, timeout=30, check=True,
    )
    replies = [json.loads(line) for line in result.stdout.splitlines()]
    if len(replies) != len(requests):
        raise ValueError(f"Expected {len(requests)} replies, got {len(replies)}")
    for req, reply in zip(requests, replies):
        if reply.get("jsonrpc") != "2.0" or reply.get("id") != req["id"] or "result" not in reply:
            raise ValueError(f"{req['method']} failed: {reply}")
    results = [reply["result"] for reply in replies]
    shown = [a["candidates"] for a in results[-3]["actions"] if a["type"] == "show_candidates"]
    committed = [a["text"] for a in results[-2]["actions"] if a["type"] == "commit"]
    if (not shown or shown[-1][0]["text"] != expected or committed != [expected]
            or results[-1]["state"] != "empty" or not results[-1]["initialized"]):
        raise ValueError(f"Conversion failed: {results}")
    print(f"JSON-RPC {results[0]['engine_version']}: かな → {expected} (confirmed)")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(sys.argv[1], Path(directory))
