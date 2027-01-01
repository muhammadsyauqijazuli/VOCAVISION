import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import pytest
from werkzeug.security import generate_password_hash
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def app():
    url = urlparse(os.environ.get("DATABASE_URL", ""))
    if (os.environ.get("VOCAVISION_TEST_DB") != "1" or url.hostname != "127.0.0.1"
            or not url.path.startswith("/vocavision_test_")):
        pytest.skip("Run tests/run_integration.py to use a disposable database.")
    from app import create_app, db
    application = create_app()
    application.config.update(TESTING=True)
    with application.app_context():
        db.create_all()
    return application


@pytest.fixture(scope="session")
def seeded(app):
    from app import db
    from app.models import User, Student, ParentLink, Prediction, SHAPAnalysis

    with app.app_context():
        users = {}
        password = generate_password_hash("test-password", method="pbkdf2:sha256:1000")
        for label, role in [("admin", "admin"), ("guru", "guru"), ("siswa", "siswa"),
                            ("siswa2", "siswa"), ("ortu", "orang_tua"), ("ortu2", "orang_tua")]:
            user = User(nama=label, email=f"{label}@test.invalid", password_hash=password, role=role)
            db.session.add(user)
            users[label] = user
        db.session.flush()
        students = []
        for i, label in enumerate(("siswa", "siswa2"), 1):
            student = Student(
                user_id=users[label].id, nisn=f"000000000{i}", nama_siswa=f"Siswa Uji {i}",
                nilai_rata_rata_raport=82, jam_belajar_per_hari=3, presentase_kehadiran=95,
                jam_tidur=8, screen_time=3, motivasi_akademik=80, skor_time_management=80,
                gender="Laki-laki", kerja_sampingan="Tidak", study_environment="Kondusif",
                kompetensi_skill_level="Menengah", stress_level="Sedang", jurusan="TKJ",
            )
            db.session.add(student)
            students.append(student)
        db.session.flush()
        db.session.add(ParentLink(parent_id=users["ortu"].id, student_id=students[0].id))
        db.session.add(ParentLink(parent_id=users["ortu2"].id, student_id=students[1].id))
        for student in students:
            pred = Prediction(student_id=student.id, predicted_exam_score=83, risk_status="Aman")
            db.session.add(pred)
            db.session.flush()
            db.session.add(SHAPAnalysis(prediction_id=pred.id, feature_name="jam_belajar_per_hari",
                                       impact_value=0.1, suggestion_text="Saran uji"))
        db.session.commit()
        ids = {key: user.id for key, user in users.items()}
        ids.update(student=students[0].id, student2=students[1].id)
    return ids


@pytest.fixture(scope="session")
def tokens(app, seeded):
    result = {}
    with app.test_client() as client:
        for label in ("admin", "guru", "siswa", "siswa2", "ortu", "ortu2"):
            response = client.post("/api/auth/login", json={"email": f"{label}@test.invalid", "password": "test-password"})
            assert response.status_code == 200, response.get_data(as_text=True)
            result[label] = response.json["access_token"]
    return result


@pytest.fixture(scope="session")
def frontend(app, seeded):
    """Start a separate Next instance and Flask HTTP server against the test DB."""
    runtime = ROOT / ".runtime"
    runtime.mkdir(exist_ok=True)
    version = (ROOT / ".nvmrc").read_text().strip().lstrip("v")
    node = Path(os.environ.get("NODE_EXE", runtime / f"node-v{version}-win-x64" / "node.exe"))
    if not node.is_file():
        pytest.fail("Node executable missing. Run install-node.ps1 or set NODE_EXE.")
    backend_port, frontend_port = free_port(), free_port()
    server = make_server("127.0.0.1", backend_port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    stage = Path(tempfile.mkdtemp(prefix="api-test-next-", dir=runtime))
    link = stage / "node_modules"
    process = None
    try:
        for filename in ("package.json", "package-lock.json", "tsconfig.json", "next.config.mjs",
                         "postcss.config.js", "next-env.d.ts", "jsvectormap.d.ts"):
            shutil.copy2(ROOT / filename, stage / filename)
        shutil.copytree(ROOT / "src", stage / "src")
        shutil.copytree(ROOT / "public", stage / "public")
        # Limit Tailwind's scan to the staged source tree.
        css = stage / "src/css/style.css"
        css.write_text(css.read_text(encoding="utf-8").replace(
            '@import "tailwindcss";', '@import "tailwindcss" source(none);\n@source "../";', 1), encoding="utf-8")
        link_env = {**os.environ, "TEST_LINK": str(link), "TEST_TARGET": str(ROOT / "node_modules")}
        subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                        "New-Item -ItemType Junction -Path $env:TEST_LINK -Target $env:TEST_TARGET | Out-Null"],
                       check=True, env=link_env)
        env = {**os.environ, "NEXT_PUBLIC_BACKEND_URL": f"http://127.0.0.1:{backend_port}/api",
               "BACKEND_URL": f"http://127.0.0.1:{backend_port}/api",
               "PATH": str(node.parent) + os.pathsep + os.environ.get("PATH", "")}
        with (stage / "next.log").open("w", encoding="utf-8") as log:
            next_cli = [str(node), str(ROOT / "node_modules/next/dist/bin/next")]
            build = subprocess.run(next_cli + ["build"], cwd=stage, env=env,
                                   stdout=log, stderr=subprocess.STDOUT, timeout=180)
            if build.returncode:
                pytest.fail("Next build failed: " + (stage / "next.log").read_text()[-2500:])
            process = subprocess.Popen(
                next_cli + ["start",
                 "-H", "127.0.0.1", "-p", str(frontend_port)],
                cwd=stage, env=env, stdout=log, stderr=subprocess.STDOUT,
            )
            base = f"http://127.0.0.1:{frontend_port}"
            for _ in range(120):
                if process.poll() is not None:
                    pytest.fail("Next startup failed: " + (stage / "next.log").read_text()[-2000:])
                try:
                    with urllib.request.urlopen(base + "/api/auth/me", timeout=5):
                        break
                except urllib.error.HTTPError as error:
                    if error.code == 401:
                        break
                except (OSError, TimeoutError):
                    pass
                time.sleep(1)
            else:
                pytest.fail("Next startup timed out: " + (stage / "next.log").read_text()[-2000:])
            yield base
    finally:
        if process and process.poll() is None:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            process.wait(timeout=20)
        server.shutdown()
        thread.join(timeout=10)
        server.server_close()
        if (stage / "next.log").exists():
            shutil.copy2(stage / "next.log", runtime / "integration-next.log")
        if link.exists():
            os.rmdir(link)  # Remove the junction before removing the staging directory.
        shutil.rmtree(stage, ignore_errors=True)
