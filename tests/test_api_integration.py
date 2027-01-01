import http.cookiejar
import io
import json
import re
import time
import urllib.error
import urllib.request

import pytest


def api(client, tokens, role, method, path, expected, **kwargs):
    headers = kwargs.pop("headers", {})
    if role:
        headers["Authorization"] = "Bearer " + tokens[role]
    response = client.open(path, method=method, headers=headers, **kwargs)
    assert response.status_code == expected, (method, path, response.status_code, response.get_data(as_text=True)[:500] if response.is_json else "")
    return response


def test_public_and_authentication(app, tokens):
    client = app.test_client()
    assert client.get("/api/health").json == {"status": "ok"}
    assert client.post("/api/auth/login", json={}).status_code == 400
    assert client.post("/api/auth/login", json={"email": "admin@test.invalid", "password": "wrong"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid"}).status_code in (401, 422)
    for role in tokens:
        response = api(client, tokens, role, "GET", "/api/auth/me", 200)
        assert response.json["role"] in ("admin", "guru", "siswa", "orang_tua")
    api(client, tokens, "admin", "PUT", "/api/auth/me", 200, json={"name": "Admin Uji"})


def test_every_backend_route_requires_auth(app):
    client = app.test_client()
    for rule in app.url_map.iter_rules():
        if rule.rule in ("/api/health", "/api/auth/login") or not rule.rule.startswith("/api/"):
            continue
        path = re.sub(r"<[^>]+>", "00000000-0000-0000-0000-000000000000", rule.rule)
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            assert client.open(path, method=method).status_code in (401, 422), (method, path)


def test_user_management(app, tokens):
    client = app.test_client()
    api(client, tokens, "guru", "GET", "/api/users/", 403)
    api(client, tokens, "admin", "GET", "/api/users/?role=guru&search=guru&page=1", 200)
    api(client, tokens, "admin", "GET", "/api/users/sync/student-summary", 200)
    api(client, tokens, "admin", "POST", "/api/users/sync/students", 200)
    payload = {"nama": "Pengguna Uji", "email": "new@test.invalid", "password": "test-password", "role": "guru"}
    user = api(client, tokens, "admin", "POST", "/api/users/", 201, json=payload).json
    api(client, tokens, "admin", "POST", "/api/users/", 409, json=payload)
    api(client, tokens, "admin", "PUT", "/api/users/" + user["id"], 200, json={"nama": "Diubah"})
    api(client, tokens, "admin", "DELETE", "/api/users/" + user["id"], 200)


def test_students_dashboard_and_prediction(app, tokens, seeded):
    client = app.test_client()
    for role in ("admin", "guru", "ortu"):
        api(client, tokens, role, "GET", "/api/dashboard/stats", 200)
        api(client, tokens, role, "GET", "/api/students?sort_by=predicted_score&sort_dir=desc&page_size=1", 200)
    api(client, tokens, "guru", "GET", "/api/students?search=Siswa&risk_status=Aman&sort_by=risk_status", 200)
    api(client, tokens, "siswa", "GET", "/api/students", 403)
    api(client, tokens, "siswa", "GET", "/api/students/" + seeded["student"], 200)
    api(client, tokens, "siswa", "GET", "/api/students/" + seeded["student2"], 403)
    api(client, tokens, "ortu", "POST", "/api/predict/single", 403, json={})
    result = api(client, tokens, "guru", "POST", "/api/predict/single", 201,
                 json={"student_id": seeded["student"], "jam_belajar_per_hari": 3}).json
    assert result["risk_status"] in ("Aman", "Beresiko", "Sangat Aman")
    assert result["shap_analysis"]
    api(client, tokens, "siswa", "GET", "/api/predict/insight/" + seeded["student"], 200)
    api(client, tokens, "siswa", "GET", "/api/predict/insight/" + seeded["student2"], 403)


def test_interventions_notifications_and_exports(app, tokens, seeded):
    client = app.test_client()
    student = seeded["student"]
    api(client, tokens, "siswa", "POST", "/api/interventions/" + student, 403, json={"note": "Uji"})
    api(client, tokens, "guru", "POST", "/api/interventions/" + student, 400, json={})
    api(client, tokens, "guru", "POST", "/api/interventions/" + student, 201, json={"note": "Pendampingan uji"})
    notes = api(client, tokens, "guru", "GET", "/api/interventions/" + student, 200).json
    note_id = notes[0]["id"]
    api(client, tokens, "guru", "PUT", "/api/interventions/edit/" + note_id, 200, json={"note": "Diperbarui"})
    api(client, tokens, "siswa", "GET", "/api/interventions/my-notes", 200)
    notifications = api(client, tokens, "siswa", "GET", "/api/notifications", 200).json
    assert notifications
    api(client, tokens, "siswa", "PUT", "/api/notifications/read/" + notifications[0]["id"], 200)
    api(client, tokens, "guru", "DELETE", "/api/interventions/delete/" + note_id, 200)
    for role in ("admin", "guru", "siswa", "ortu"):
        for fmt, signature in (("pdf", b"%PDF"), ("excel", b"PK")):
            response = api(client, tokens, role, "GET", f"/api/export/{fmt}?student_id={student}", 200)
            assert response.data.startswith(signature), (role, fmt)
    assert api(client, tokens, "admin", "GET", "/api/export/pdf", 200).data.startswith(b"%PDF")
    api(client, tokens, "siswa", "GET", "/api/export/pdf", 403)
    api(client, tokens, "ortu", "GET", "/api/export/pdf?student_id=" + seeded["student2"], 403)


def test_parent_dashboard_and_shap(app, tokens, seeded):
    client = app.test_client()
    dashboard = api(client, tokens, "ortu", "GET", "/api/orangtua/dashboard", 200).json
    assert [item["id"] for item in dashboard] == [seeded["student"]]
    api(client, tokens, "ortu", "GET", "/api/orangtua/shap/" + seeded["student"], 200)
    api(client, tokens, "siswa", "GET", "/api/orangtua/dashboard", 403)


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_dataset_background_processing(app, tokens, extension):
    client = app.test_client()
    nisn = "0000000091" if extension == "csv" else "0000000092"
    if extension == "csv":
        data = io.BytesIO(f"nisn,nama_siswa,nilai_rata_rata_raport\n{nisn},Dataset Uji,82\n".encode())
    else:
        from openpyxl import Workbook
        data = io.BytesIO()
        book = Workbook()
        book.active.append(["nisn", "nama_siswa", "nilai_rata_rata_raport"])
        book.active.append([nisn, "Dataset Uji", 82])
        book.save(data)
        data.seek(0)
    response = api(client, tokens, "admin", "POST", "/api/dataset/upload", 202,
                   data={"file": (data, "uji." + extension)}, content_type="multipart/form-data")
    dataset_id = response.json["dataset_id"]
    for _ in range(120):
        status = api(client, tokens, "admin", "GET", "/api/dataset/" + dataset_id, 200).json
        if status["status"] in ("completed", "failed"):
            break
        time.sleep(1)
    assert status["status"] == "completed" and status["row_count"] == 1 and not status["errors"], status
    api(client, tokens, "guru", "GET", "/api/dataset/" + dataset_id, 403)


def test_socket_join(app, tokens, seeded):
    from app import socketio
    client = socketio.test_client(app)
    try:
        assert client.emit("join", {"token": "invalid"}, callback=True)["ok"] is False
        assert client.emit("join", {"token": tokens["siswa"], "user_id": seeded["siswa"]}, callback=True)["ok"] is True
        assert client.emit("join", {"token": tokens["siswa"], "user_id": seeded["siswa2"]}, callback=True)["ok"] is False
    finally:
        client.disconnect()


@pytest.mark.parametrize("path", [
    "/api/students/{student2}",
    "/api/predict/insight/{student2}",
    "/api/orangtua/shap/{student2}",
    "/api/interventions/{student2}",
])
def test_parent_cannot_read_unlinked_student(app, tokens, seeded, path):
    api(app.test_client(), tokens, "ortu", "GET", path.format(**seeded), 403)


@pytest.mark.parametrize("path, key, id_key", [
    ("/api/students", "items", "id"),
    ("/api/dashboard/stats", "top_risky_students", "student_id"),
])
def test_parent_list_excludes_unlinked_students(app, tokens, seeded, path, key, id_key):
    response = app.test_client().get(path, headers={"Authorization": "Bearer " + tokens["ortu"]})
    if response.status_code == 403:
        return
    assert response.status_code == 200
    assert seeded["student2"] not in {item[id_key] for item in response.json[key]}


class WebClient:
    def __init__(self, base):
        self.base = base
        # Browsers treat loopback as a secure context. urllib needs this explicitly
        # to send production Secure cookies to the isolated HTTP test server.
        policy = http.cookiejar.DefaultCookiePolicy(secure_protocols=("https", "wss", "http"))
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar(policy=policy)))

    def request(self, method, path, expected, payload=None, raw=None, content_type=None):
        data = json.dumps(payload).encode() if payload is not None else raw
        headers = {"Content-Type": "application/json"} if payload is not None else {}
        if content_type:
            headers["Content-Type"] = content_type
        request = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            response = self.opener.open(request, timeout=120)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            body = response.read()
            assert response.status == expected, (method, path, response.status, body[:400])
            return body

    def login(self, role):
        self.request("POST", "/api/auth/login", 200, {"email": f"{role}@test.invalid", "password": "test-password"})
        return self


def test_next_auth_and_read_routes(frontend, seeded):
    anonymous = WebClient(frontend)
    anonymous.request("GET", "/api/auth/me", 401)
    anonymous.request("POST", "/api/auth/login", 401, {"email": "admin@test.invalid", "password": "wrong"})
    admin = WebClient(frontend).login("admin")
    guru = WebClient(frontend).login("guru")
    student = WebClient(frontend).login("siswa")
    parent = WebClient(frontend).login("ortu")
    for client, paths in [
        (admin, ["/api/auth/me", "/api/dashboard/stats", "/api/users", "/api/users/student-sync-summary",
                 "/api/students", "/api/export/pdf"]),
        (guru, ["/api/students", "/api/students/" + seeded["student"],
                "/api/predict/insight/" + seeded["student"], "/api/interventions/" + seeded["student"]]),
        (student, ["/api/auth/me", "/api/auth/socket-token", "/api/notifications", "/api/interventions/my-notes",
                   "/api/export/pdf?student_id=" + seeded["student"], "/api/export/excel?student_id=" + seeded["student"]]),
        (parent, ["/api/orangtua/dashboard", "/api/orangtua/shap/" + seeded["student"]]),
    ]:
        for path in paths:
            client.request("GET", path, 200)
    admin.request("POST", "/api/auth/update", 200, {"name": "Admin Frontend Uji"})
    student.request("POST", "/api/auth/logout", 200)
    student.request("GET", "/api/auth/me", 401)


def test_next_write_routes(frontend, seeded):
    admin = WebClient(frontend).login("admin")
    guru = WebClient(frontend).login("guru")
    student = WebClient(frontend).login("siswa")
    payload = {"nama": "Frontend Uji", "email": "frontend@test.invalid", "password": "test-password", "role": "guru"}
    user = json.loads(admin.request("POST", "/api/users", 201, payload))
    admin.request("PUT", "/api/users/" + user["id"], 200, {"nama": "Frontend Diubah"})
    admin.request("DELETE", "/api/users/" + user["id"], 200)
    admin.request("POST", "/api/users/sync-students", 200)
    guru.request("POST", "/api/interventions/" + seeded["student"], 201, {"note": "Catatan frontend"})
    notes = json.loads(guru.request("GET", "/api/interventions/" + seeded["student"], 200))
    note_id = notes[0]["id"]
    guru.request("PUT", "/api/interventions/edit/" + note_id, 200, {"note": "Diperbarui"})
    notifications = json.loads(student.request("GET", "/api/notifications", 200))
    student.request("PUT", "/api/notifications/read/" + notifications[0]["id"], 200)
    guru.request("DELETE", "/api/interventions/delete/" + note_id, 200)
    result = json.loads(guru.request("POST", "/api/predict/single", 201, {"student_id": seeded["student"]}))
    assert result["shap_analysis"]
    boundary = "vocavision-test-boundary"
    csv = b"nisn,nama_siswa,nilai_rata_rata_raport\n0000000093,Frontend Dataset,82\n"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"uji.csv\"\r\nContent-Type: text/csv\r\n\r\n".encode()
            + csv + f"\r\n--{boundary}--\r\n".encode())
    upload = json.loads(admin.request("POST", "/api/dataset/upload", 202, raw=body,
                                     content_type="multipart/form-data; boundary=" + boundary))
    for _ in range(120):
        status = json.loads(admin.request("GET", "/api/dataset/" + upload["dataset_id"], 200))
        if status["status"] in ("completed", "failed"):
            break
        time.sleep(1)
    assert status["status"] == "completed" and status["row_count"] == 1, status


@pytest.mark.parametrize("role, paths", [
    ("admin", ["/admin/dashboard", "/admin/analytics", "/admin/dataset", "/admin/monitoring",
               "/admin/predictions", "/admin/reports", "/admin/users/guru",
               "/admin/users/ortu", "/admin/users/siswa"]),
    ("guru", ["/guru/dashboard", "/guru/analytics", "/guru/predictions", "/guru/students",
              "/guru/students/{student}", "/guru/reports/{student}"]),
    ("siswa", ["/siswa/dashboard", "/siswa/insight", "/siswa/prediksi/{student}",
               "/siswa/catatan-guru", "/siswa/profile", "/siswa/update-data"]),
    ("ortu", ["/orangtua/dashboard"]),
])
def test_role_pages(frontend, seeded, role, paths):
    client = WebClient(frontend).login(role)
    for template in paths:
        path = template.format(**seeded)
        with client.opener.open(frontend + path, timeout=60) as response:
            body = response.read()
            assert response.geturl() == frontend + path, (path, response.geturl())
            assert response.status == 200 and b"<html" in body, path
            assert b"__next_error__" not in body, path


def test_sign_in_and_role_redirects(frontend):
    anonymous = WebClient(frontend)
    anonymous.request("GET", "/auth/sign-in", 200)
    with anonymous.opener.open(frontend + "/admin/dashboard", timeout=60) as response:
        assert "/auth/sign-in" in response.geturl()
    student = WebClient(frontend).login("siswa")
    with student.opener.open(frontend + "/admin/dashboard", timeout=60) as response:
        assert response.geturl() == frontend + "/siswa/dashboard"
    with student.opener.open(frontend + "/siswa/prediksi", timeout=60) as response:
        assert "/siswa/prediksi/" in response.geturl()
    admin = WebClient(frontend).login("admin")
    with admin.opener.open(frontend + "/admin/users", timeout=60) as response:
        assert response.geturl() == frontend + "/admin/users/siswa"
