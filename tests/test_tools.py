"""Command line, voice, web server and MCP server."""

import http.client
import io
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mathphrase import mcp, voice
from mathphrase.cli import main
from mathphrase.server import make_server


def run(*args, stdin=""):
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdin", io.StringIO(stdin)), redirect_stdout(out), redirect_stderr(err):
        try:
            code = main(list(args))
        except SystemExit as error:
            code = error.code
    return code, out.getvalue(), err.getvalue()


class CommandTests(unittest.TestCase):
    def test_formats(self):
        for kind, expected in {
            "text": "x squared",
            "overview": "x squared",
            "braille": "⠭⠘⠆",
            "tree": "script ^\n  id x\n  num 2",
        }.items():
            with self.subTest(kind=kind):
                self.assertEqual(run("--format", kind, "x^2"), (0, expected + "\n", ""))
        self.assertIn("<msup>", run("--format", "mathml", "x^2")[1])
        self.assertEqual(run("--lang", "de", "x+y")[1], "x plus y\n")
        self.assertEqual(run("--from", "asciimath", "x/2")[1], "x over 2\n")

    def test_latex(self):
        self.assertEqual(run("latex", "x squared")[1], "x^{2}\n")
        self.assertEqual(run("latex", stdin="start fraction 1 over x end fraction")[1],
                         "\\frac{1}{x}\n")  # fmt: skip

    def test_read(self):
        with tempfile.TemporaryDirectory() as folder:
            page, target = Path(folder) / "a.md", Path(folder) / "b.txt"
            page.write_text("# T\n\n$x^2$\n", encoding="utf-8")
            self.assertEqual(run("read", str(page))[1], "T.\n\nx squared\n")
            self.assertEqual(run("read", str(page), "--keep-markup")[1], "# T\n\nx squared\n")
            self.assertEqual(run("read", str(page), "-o", str(target)), (0, "", ""))
            self.assertEqual(target.read_text(encoding="utf-8"), "T.\n\nx squared\n")
        self.assertEqual(run("read", "-", stdin="$x$ a")[1], "x a\n")
        code, _, err = run("read", "missing.md")
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

    def test_explore(self):
        code, out, _ = run("explore", r"\frac{a}{b}", stdin="down\nright\nright\nup\nq\n")
        self.assertEqual(code, 0)
        self.assertIn("numerator: a", out)
        self.assertIn("denominator: b", out)
        self.assertIn("nothing further", out)

    def test_say(self):
        with patch("mathphrase.cli.say") as speak_aloud:
            self.assertEqual(run("say", "x^2", "--rate", "1")[:2], (0, "x squared\n"))
        speak_aloud.assert_called_once_with("x squared", lang="en", wav=None, rate=1)
        self.assertEqual(run("say")[0], 2)

    def test_help_and_errors(self):
        self.assertIn("read a Markdown", run("--help")[1])
        code, _, err = run(r"\alpa")
        self.assertEqual(code, 2)
        self.assertIn(r"did you mean \alpha?", err)


class VoiceTests(unittest.TestCase):
    def test_commands(self):
        for platform, tool, first in (
            ("darwin", "say", "say"),
            ("linux", "espeak-ng", "espeak-ng"),
            ("win32", "powershell", "powershell"),
        ):
            with (
                self.subTest(platform=platform),
                patch("sys.platform", platform),
                patch("shutil.which", lambda name, tool=tool: name if name == tool else None),
            ):
                arguments, extra = voice.command("es", "out.wav", 1)
                self.assertEqual(arguments[0], first)
                self.assertTrue(
                    "out.wav" in arguments or extra["MATHPHRASE_WAV"].endswith("out.wav")
                )
        with patch("shutil.which", lambda name: None), self.assertRaises(voice.VoiceError):
            voice.command()

    def test_text_goes_through_stdin(self):
        done = subprocess.CompletedProcess([], 0, b"", b"")
        with (
            patch.object(voice, "command", return_value=(["engine"], {})),
            patch("subprocess.run", return_value=done) as call,
        ):
            voice.say("x; rm -rf /")
        self.assertEqual(call.call_args.args[0], ["engine"])
        self.assertEqual(call.call_args.kwargs["input"], b"x; rm -rf /")
        with self.assertRaises(ValueError):
            voice.say("x", wav="-o.wav")
        with self.assertRaises(ValueError):
            voice.say("x", rate=50)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(port=0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, body=None, headers=None):
        link = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        link.request(method, path, body, headers or {})
        reply = link.getresponse()
        data = reply.read()
        link.close()
        return reply.status, data

    def test_page(self):
        status, page = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Hear the shape", page)
        self.assertEqual(self.request("GET", "/../secret")[0], 404)

    def test_api(self):
        status, data = self.request("POST", "/api/speak", json.dumps({"latex": "x^2"}))
        reply = json.loads(data)
        self.assertEqual((status, reply["speech"], reply["braille"]), (200, "x squared", "⠭⠘⠆"))
        self.assertEqual(
            json.loads(self.request("GET", "/api/speak?latex=x%5E3")[1])["speech"], "x cubed"
        )
        status, data = self.request("POST", "/api/read", json.dumps({"text": "Let $x$ be"}))
        self.assertEqual(json.loads(data)["speech"], "Let x be\n")

    def test_bad_requests(self):
        status, data = self.request("POST", "/api/speak", json.dumps({"latex": "x^"}))
        self.assertEqual((status, json.loads(data)["error"]["position"]), (422, 2))
        for body in ("[]", "{", "{}", '{"latex": 5}', '{"latex": "x", "lang": "zz"}'):
            with self.subTest(body=body):
                self.assertEqual(self.request("POST", "/api/speak", body)[0], 400)
        big = {"Content-Length": "99999999"}
        self.assertEqual(self.request("POST", "/api/speak", b"", big)[0], 413)
        self.assertEqual(self.request("GET", "/", headers={"Host": "evil.example"})[0], 403)


class McpTests(unittest.TestCase):
    def talk(self, *messages):
        source = io.StringIO("".join(
            (m if isinstance(m, str) else json.dumps(m)) + "\n" for m in messages))  # fmt: skip
        target = io.StringIO()
        mcp.serve(source, target)
        return [json.loads(line) for line in target.getvalue().splitlines()]

    def call(self, name, **arguments):
        params = {"name": name, "arguments": arguments}
        return self.talk({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params})[0]

    def test_handshake(self):
        replies = self.talk(
            {"jsonrpc": "2.0", "id": 0, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 2, "method": "nope"},
            "{broken",
        )  # fmt: skip
        self.assertEqual(replies[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(replies[1]["result"]["tools"]), 6)
        self.assertEqual([r["error"]["code"] for r in replies[2:]], [-32601, -32700])

    def test_tools(self):
        cases = {
            "speak_math": ({"latex": "x^2"}, "x squared"),
            "read_document": ({"text": "Let $x$."}, "Let x.\n"),
            "describe_math": (
                {"latex": r"\frac{a}{b}"},
                "a fraction\n- numerator: a\n- denominator: b",
            ),
            "math_to_braille": ({"latex": "x"}, "⠭"),
            "speech_to_latex": ({"speech": "x squared"}, "x^{2}"),
        }
        for name, (arguments, expected) in cases.items():
            with self.subTest(name=name):
                result = self.call(name, **arguments)["result"]
                self.assertEqual(result["content"][0]["text"], expected)
        self.assertIn(
            "alttext", self.call("math_to_mathml", latex="x")["result"]["content"][0]["text"]
        )

    def test_problems_are_reported_to_the_model(self):
        for arguments in ({"latex": "x^"}, {}, {"latex": 5}, {"latex": "x", "path": "/etc/passwd"}):
            with self.subTest(arguments=arguments):
                self.assertTrue(self.call("speak_math", **arguments)["result"]["isError"])
        self.assertEqual(self.call("unknown")["error"]["code"], -32602)

    def test_as_a_process(self):
        message = json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"}) + "\n"
        result = subprocess.run([sys.executable, "-m", "mathphrase", "mcp"], input=message,
                                capture_output=True, text=True, check=True)  # fmt: skip
        self.assertEqual(json.loads(result.stdout), {"jsonrpc": "2.0", "id": 7, "result": {}})


if __name__ == "__main__":
    unittest.main()
