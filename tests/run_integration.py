"""Run API integration tests against a disposable local MySQL database."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parents[1]


def available_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main():
    candidates = sorted(Path("C:/laragon/bin/mysql").glob("*/bin/mysqld.exe"), reverse=True)
    mysql = Path(os.environ["MYSQLD_EXE"]) if os.environ.get("MYSQLD_EXE") else next(iter(candidates), None)
    if not mysql or not mysql.is_file():
        raise SystemExit("Set MYSQLD_EXE to the MySQL server executable.")
    port = available_port()
    name = "vocavision_test_" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="vocavision-mysql-") as data:
        args = [str(mysql), "--no-defaults", f"--basedir={mysql.parent.parent}", f"--datadir={data}"]
        init = subprocess.run(args + ["--initialize-insecure"], capture_output=True, text=True, timeout=120)
        if init.returncode:
            raise SystemExit("MySQL initialization failed: " + init.stderr[-1500:])
        server = subprocess.Popen(
            args + ["--console", "--bind-address=127.0.0.1", f"--port={port}", "--mysqlx=0"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(60):
                if server.poll() is not None:
                    raise RuntimeError("MySQL exited during startup.")
                try:
                    conn = pymysql.connect(host="127.0.0.1", port=port, user="root", connect_timeout=2)
                    break
                except pymysql.MySQLError:
                    time.sleep(1)
            else:
                raise RuntimeError("MySQL startup timed out.")
            with conn.cursor() as cursor:
                cursor.execute(f"CREATE DATABASE `{name}`")
            conn.close()
            env = os.environ.copy()
            env.update({
                "DATABASE_URL": f"mysql+pymysql://root@127.0.0.1:{port}/{name}",
                "VOCAVISION_TEST_DB": "1",
                "SECRET_KEY": "integration-test-secret-key-32-characters",
                "JWT_SECRET_KEY": "integration-test-jwt-key-32-characters",
                "ENABLE_DEMO_ACCOUNTS": "false",
                "PYTHONPATH": str(ROOT / "backend"),
                "NEXT_TELEMETRY_DISABLED": "1",
            })
            return subprocess.call([sys.executable, "-m", "pytest", "-q", "tests/test_api_integration.py", *sys.argv[1:]], cwd=ROOT, env=env)
        finally:
            try:
                conn = pymysql.connect(host="127.0.0.1", port=port, user="root", connect_timeout=2)
                with conn.cursor() as cursor:
                    cursor.execute("SHUTDOWN")
                conn.close()
            except pymysql.MySQLError:
                pass
            try:
                server.wait(timeout=20)
            except subprocess.TimeoutExpired:
                server.terminate()
                server.wait(timeout=15)


if __name__ == "__main__":
    raise SystemExit(main())
