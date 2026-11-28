"""CLI for ACP Terminal PTY Router."""
import argparse
import json
from .core import AcpTerminalRouter


def main():
    parser = argparse.ArgumentParser(description="Sanitize and frame ACP terminal output")
    parser.add_argument("--raw", default="\x1b[33mBuilding...\r\x1b[32mDone!\x1b[0m", help="Raw PTY text")
    args = parser.parse_args()

    router = AcpTerminalRouter()
    tid = router.create_terminal("demo")
    router.append_output(tid, args.raw)
    router.mark_exited(tid, exit_code=0)
    print(json.dumps(router.read_output(tid), indent=2))


if __name__ == "__main__":
    main()
