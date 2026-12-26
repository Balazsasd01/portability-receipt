import unittest
from pathlib import Path
from unittest.mock import patch

from portability_receipt.cli import InputError
from portability_receipt.local import stream


class LocalProtocolTests(unittest.TestCase):
    @patch("http.client.HTTPConnection")
    def test_sse(self, connect):
        server = connect.return_value
        response = server.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"data":[{"id":"local"}]}'
        response.readline.side_effect = [
            b'data: {"choices":[{"delta":{"content":"a"}}]}',
            b"data: [DONE]",
        ]
        self.assertEqual(list(stream(Path("sample/report.json"), "lm-studio")), ["a"])
        connect.assert_called_with("127.0.0.1", 1234, timeout=90)
        self.assertNotIn("teams.csv", server.request.call_args.args[2])
        response.readline.side_effect = [b""]
        with self.assertRaises(InputError):
            list(stream(Path("sample/report.json"), "ollama", "foo"))
