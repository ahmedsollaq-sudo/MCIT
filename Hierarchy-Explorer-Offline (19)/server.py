#!/usr/bin/env python3
import csv
import io
import json
import os
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "data.csv"
LOCK = threading.Lock()
MAX_BODY = 1024 * 1024
MAX_ATTACHMENT = 100 * 1024 * 1024
CSV_HEADER = ["Group Name", "Subgroup Code", "Subgroup Name", "Subgroup Type", "Subgroup Description", "Local Attachment Link"]
SERVER_HOST = os.environ.get("HOST", "0.0.0.0")
SERVER_PORT = int(os.environ.get("PORT", "8766"))


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path == "/data/data.csv":
            try:
                raw = DATA_FILE.read_bytes()
                try:
                    text = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = raw.decode("cp1252")
                rows = self.normalize_schema(list(csv.reader(io.StringIO(text, newline=""))))
                rendered = io.StringIO(newline="")
                csv.writer(rendered, lineterminator="\n").writerows(rows)
                body = rendered.getvalue().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                self.send_error(404)
            return
        super().do_GET()

    def do_POST(self):
        if self.path == "/api/attachment":
            self.save_attachment()
            return
        if self.path == "/api/group/add":
            self.add_group()
            return
        if self.path == "/api/subgroup/add":
            self.add_subgroup()
            return
        if self.path == "/api/group/delete":
            self.delete_group_request()
            return
        if self.path == "/api/subgroup/delete":
            self.delete_subgroup_request()
            return
        if self.path != "/api/subgroup":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY:
                raise ValueError("Invalid request size")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            group = str(payload["group"])
            item = int(payload["item"])
            values = [str(payload.get(key, "")).strip() for key in ("code", "name", "type", "description", "link")]
            if item < 0 or not values[0] or not values[1]:
                raise ValueError("Code and subgroup name are required")
            self.update_csv(group, item, values)
            self.send_json(200, {"ok": True})
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            self.send_json(400, {"ok": False, "error": str(error)})
        except Exception:
            self.send_json(500, {"ok": False, "error": "The CSV file could not be saved."})

    def add_group(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY:
                raise ValueError("Invalid request size")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            group = str(payload.get("group", "")).strip()
            if not group:
                raise ValueError("Group name is required.")
            self.append_group(group)
            self.send_json(200, {"ok": True})
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            self.send_json(400, {"ok": False, "error": str(error)})
        except Exception:
            self.send_json(500, {"ok": False, "error": "The group could not be saved."})

    def add_subgroup(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY:
                raise ValueError("Invalid request size")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            values = [str(payload.get(key, "")).strip() for key in ("group", "code", "name", "type", "description", "link")]
            if not values[0] or not values[1] or not values[2]:
                raise ValueError("Group, subgroup code, and subgroup name are required.")
            self.insert_subgroup(values)
            self.send_json(200, {"ok": True})
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            self.send_json(400, {"ok": False, "error": str(error)})
        except Exception:
            self.send_json(500, {"ok": False, "error": "The subgroup could not be saved."})

    def delete_group_request(self):
        try:
            payload = self.read_json_request()
            group = str(payload.get("group", "")).strip()
            if not group:
                raise ValueError("Group name is required.")
            self.delete_group(group)
            self.send_json(200, {"ok": True})
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            self.send_json(400, {"ok": False, "error": str(error)})
        except Exception:
            self.send_json(500, {"ok": False, "error": "The group could not be deleted."})

    def delete_subgroup_request(self):
        try:
            payload = self.read_json_request()
            group = str(payload.get("group", "")).strip()
            item = int(payload.get("item", -1))
            if not group or item < 0:
                raise ValueError("A valid subgroup is required.")
            self.delete_subgroup(group, item)
            self.send_json(200, {"ok": True})
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            self.send_json(400, {"ok": False, "error": str(error)})
        except Exception:
            self.send_json(500, {"ok": False, "error": "The subgroup could not be deleted."})

    def read_json_request(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > MAX_BODY:
            raise ValueError("Invalid request size")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def save_attachment(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_ATTACHMENT:
                raise ValueError("The attachment must be between 1 byte and 100 MB.")
            original = Path(unquote(self.headers.get("X-Filename", ""))).name.strip()
            safe_name = "".join("_" if char in '<>:"/\\|?*' or ord(char) < 32 else char for char in original)
            if not safe_name or safe_name in {".", ".."}:
                raise ValueError("The selected file name is not valid.")
            folder = ROOT / "attachments"
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / safe_name
            counter = 2
            while target.exists():
                target = folder / f"{Path(safe_name).stem}-{counter}{Path(safe_name).suffix}"
                counter += 1
            descriptor, temp_name = tempfile.mkstemp(prefix="upload-", dir=folder)
            try:
                with os.fdopen(descriptor, "wb") as output:
                    remaining = length
                    while remaining:
                        chunk = self.rfile.read(min(1024 * 1024, remaining))
                        if not chunk:
                            raise ValueError("The attachment upload was incomplete.")
                        output.write(chunk)
                        remaining -= len(chunk)
                os.replace(temp_name, target)
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)
            self.send_json(200, {"ok": True, "link": f"attachments/{target.name}", "name": target.name})
        except ValueError as error:
            self.send_json(400, {"ok": False, "error": str(error)})
        except Exception:
            self.send_json(500, {"ok": False, "error": "The attachment could not be saved."})

    def update_csv(self, group, item, values):
        with LOCK:
            raw = DATA_FILE.read_bytes()
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252")
            rows = self.normalize_schema(list(csv.reader(io.StringIO(text, newline=""))))
            found = -1
            target = None
            for index, row in enumerate(rows):
                if index == 0 or len(row) < 3 or row[0].strip() != group or not (row[1].strip() or row[2].strip()):
                    continue
                found += 1
                if found == item:
                    target = index
                    break
            if target is None:
                raise ValueError("The subgroup record was not found. Reload the page and try again.")
            while len(rows[target]) < 6:
                rows[target].append("")
            rows[target][1:6] = values
            descriptor, temp_name = tempfile.mkstemp(prefix="data-", suffix=".csv", dir=DATA_FILE.parent)
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as output:
                    csv.writer(output, lineterminator="\n").writerows(rows)
                os.replace(temp_name, DATA_FILE)
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)

    def append_group(self, group):
        with LOCK:
            raw = DATA_FILE.read_bytes() if DATA_FILE.exists() else b""
            if raw:
                try:
                    text = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = raw.decode("cp1252")
                rows = self.normalize_schema(list(csv.reader(io.StringIO(text, newline=""))))
            else:
                rows = [CSV_HEADER.copy()]
            if any(row and row[0].strip().casefold() == group.casefold() for row in rows[1:]):
                raise ValueError("A group with this name already exists.")
            rows.append([group, "", "", "", "", ""])
            descriptor, temp_name = tempfile.mkstemp(prefix="data-", suffix=".csv", dir=DATA_FILE.parent)
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as output:
                    csv.writer(output, lineterminator="\n").writerows(rows)
                os.replace(temp_name, DATA_FILE)
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)

    def insert_subgroup(self, values):
        group = values[0]
        with LOCK:
            raw = DATA_FILE.read_bytes()
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252")
            rows = self.normalize_schema(list(csv.reader(io.StringIO(text, newline=""))))
            matches = [index for index, row in enumerate(rows[1:], 1) if row and row[0].strip() == group]
            if not matches:
                raise ValueError("The selected group no longer exists. Return to the index and try again.")
            empty_row = next((index for index in matches if len(rows[index]) < 3 or not any(cell.strip() for cell in rows[index][1:])), None)
            if empty_row is not None:
                rows[empty_row] = values
            else:
                rows.insert(matches[-1] + 1, values)
            descriptor, temp_name = tempfile.mkstemp(prefix="data-", suffix=".csv", dir=DATA_FILE.parent)
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as output:
                    csv.writer(output, lineterminator="\n").writerows(rows)
                os.replace(temp_name, DATA_FILE)
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)

    def delete_group(self, group):
        with LOCK:
            rows = self.read_csv_rows()
            kept = [rows[0]] + [row for row in rows[1:] if not row or row[0].strip() != group]
            if len(kept) == len(rows):
                raise ValueError("The group was not found. Reload the page and try again.")
            self.write_csv_rows(kept)

    def delete_subgroup(self, group, item):
        with LOCK:
            rows = self.read_csv_rows()
            matches = [index for index, row in enumerate(rows[1:], 1) if len(row) >= 3 and row[0].strip() == group and (row[1].strip() or row[2].strip())]
            if item >= len(matches):
                raise ValueError("The subgroup was not found. Reload the page and try again.")
            target = matches[item]
            if len(matches) == 1:
                rows[target] = [group, "", "", "", "", ""]
            else:
                rows.pop(target)
            self.write_csv_rows(rows)

    def read_csv_rows(self):
        raw = DATA_FILE.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
        return self.normalize_schema(list(csv.reader(io.StringIO(text, newline=""))))

    def normalize_schema(self, rows):
        if not rows:
            return [CSV_HEADER.copy()]
        has_type = len(rows[0]) >= 6 and rows[0][3].strip().casefold() == "subgroup type"
        normalized = [CSV_HEADER.copy()]
        for row in rows[1:]:
            if has_type:
                normalized.append((row + [""] * 6)[:6])
            else:
                old = (row + [""] * 5)[:5]
                normalized.append([old[0], old[1], old[2], "", old[3], old[4]])
        return normalized

    def write_csv_rows(self, rows):
        descriptor, temp_name = tempfile.mkstemp(prefix="data-", suffix=".csv", dir=DATA_FILE.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as output:
                csv.writer(output, lineterminator="\n").writerows(rows)
            os.replace(temp_name, DATA_FILE)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)

    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    os.chdir(ROOT)
    display_host = "localhost" if SERVER_HOST in {"0.0.0.0", "127.0.0.1"} else SERVER_HOST
    print(f"Hierarchy Explorer running at http://{display_host}:{SERVER_PORT}", flush=True)
    ThreadingHTTPServer((SERVER_HOST, SERVER_PORT), Handler).serve_forever()
