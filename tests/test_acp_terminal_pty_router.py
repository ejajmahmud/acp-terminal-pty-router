import unittest
from acp_terminal_pty_router import AcpTerminalError, AcpTerminalRouter, strip_ansi_sequences


class TestAcpTerminalPtyRouter(unittest.TestCase):
    def test_ansi_and_spinner_collapse(self):
        raw = "\x1b[36mDownloading 10%\rDownloading 50%\r\x1b[32mDone\x1b[0m\n"
        self.assertEqual(strip_ansi_sequences(raw), "Done\n")

    def test_incremental_read_and_truncation(self):
        router = AcpTerminalRouter(max_buffer_bytes=256)
        tid = router.create_terminal("echo hi")
        router.append_output(tid, "A" * 100)
        r1 = router.read_output(tid, incremental=True)
        self.assertEqual(len(r1["output"]), 100)
        router.append_output(tid, "B" * 300)
        r2 = router.read_output(tid, incremental=False)
        self.assertTrue(r2["truncated"])
        self.assertLessEqual(len(r2["output"].encode("utf-8")), 256)
        router.mark_exited(tid, exit_code=0)
        self.assertEqual(router.read_output(tid)["exitStatus"]["exitCode"], 0)
        router.release(tid)
        with self.assertRaises(AcpTerminalError):
            router.read_output(tid)


if __name__ == "__main__":
    unittest.main()
