"""Exercise the .NET client against a loopback fixture. This does not execute q."""

import os
import socket
import struct
import subprocess
from pathlib import Path


def check():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.settimeout(15)
        listener.listen()
        env = os.environ | {
            "KDB_LOCAL_PORT": str(listener.getsockname()[1]),
            "KDB_USER": "",
            "KDB_PASSWORD": "",
        }
        with subprocess.Popen(
            ["dotnet", "bin/Debug/net10.0/KdbPreview.dll", "--probe"],
            cwd=Path(__file__).parent,
            env=env,
        ) as process:
            connection, _ = listener.accept()
            with connection, connection.makefile("rb") as reader:
                connection.settimeout(10)
                while reader.read(1) not in (b"\0", b""):
                    pass
                connection.sendall(b"\3")
                header = reader.read(8)
                size = struct.unpack_from("<i", header, 4)[0]
                request = reader.read(size - 8)
                assert b"from target_state where i>=0" in request
                result = b'[{"daynum":9500,"ms":34200000,"id_server":1,"id_target":1001,"state":"Working"}]'
                body = struct.pack("<BBi", 10, 0, len(result)) + result
                connection.sendall(
                    struct.pack("<BBBBi", 1, 2, 0, 0, len(body) + 8) + body
                )
            assert process.wait(timeout=10) == 0


if __name__ == "__main__":
    check()
