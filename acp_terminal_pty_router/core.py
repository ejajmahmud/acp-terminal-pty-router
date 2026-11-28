"""Multiplexes ACP terminal sessions, strips ANSI escapes, and bounds output buffers."""
import re
import uuid
from dataclasses import dataclass, field
from typing import Dict, Optional


_ANSI_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~]|\][^\x07\x1B]*(?:\x07|\x1B\\))")


def strip_ansi_sequences(text: str) -> str:
    """Removes ANSI CSI/OSC escape codes and collapses carriage-return spinner overwrites."""
    cleaned = _ANSI_RE.sub("", text)
    out_lines = []
    for line in cleaned.split("\n"):
        if "\r" in line:
            line = line.rsplit("\r", 1)[-1]
        out_lines.append(line)
    return "\n".join(out_lines)


class AcpTerminalError(ValueError):
    """Raised on unknown terminal IDs or invalid ACP terminal operations."""


@dataclass
class TerminalSession:
    terminal_id: str
    command: str
    cwd: str
    max_buffer_bytes: int
    output: str = ""
    truncated: bool = False
    exited: bool = False
    exit_code: Optional[int] = None
    signal: Optional[str] = None
    read_cursor: int = 0


class AcpTerminalRouter:
    """Routes and sanitizes concurrent ACP terminal streams."""

    def __init__(self, max_buffer_bytes: int = 65536):
        if max_buffer_bytes < 256:
            raise AcpTerminalError("max_buffer_bytes must be >= 256")
        self.max_buffer_bytes = max_buffer_bytes
        self._sessions: Dict[str, TerminalSession] = {}

    def create_terminal(self, command: str, cwd: str = ".") -> str:
        if not command.strip():
            raise AcpTerminalError("Terminal command cannot be empty")
        tid = f"term_{uuid.uuid4().hex[:10]}"
        self._sessions[tid] = TerminalSession(
            terminal_id=tid,
            command=command,
            cwd=cwd,
            max_buffer_bytes=self.max_buffer_bytes,
        )
        return tid

    def _get(self, terminal_id: str) -> TerminalSession:
        s = self._sessions.get(terminal_id)
        if s is None:
            raise AcpTerminalError(f"Unknown terminal_id: {terminal_id}")
        return s

    def append_output(self, terminal_id: str, chunk: str) -> TerminalSession:
        s = self._get(terminal_id)
        clean = strip_ansi_sequences(chunk)
        combined = s.output + clean
        encoded = combined.encode("utf-8", errors="replace")
        if len(encoded) > s.max_buffer_bytes:
            s.truncated = True
            tail = encoded[-s.max_buffer_bytes:]
            s.output = tail.decode("utf-8", errors="ignore")
            s.read_cursor = min(s.read_cursor, len(s.output))
        else:
            s.output = combined
        return s

    def mark_exited(self, terminal_id: str, exit_code: Optional[int] = None, signal: Optional[str] = None) -> TerminalSession:
        s = self._get(terminal_id)
        s.exited = True
        s.exit_code = exit_code
        s.signal = signal
        return s

    def read_output(self, terminal_id: str, incremental: bool = False) -> Dict[str, object]:
        s = self._get(terminal_id)
        if incremental:
            data = s.output[s.read_cursor:]
            s.read_cursor = len(s.output)
        else:
            data = s.output
        return {
            "terminalId": s.terminal_id,
            "output": data,
            "truncated": s.truncated,
            "exitStatus": {"exitCode": s.exit_code, "signal": s.signal} if s.exited else None,
        }

    def release(self, terminal_id: str) -> None:
        self._get(terminal_id)
        del self._sessions[terminal_id]
