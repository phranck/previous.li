#!/usr/bin/env python3
"""A backend for the admin's interface that answers from a recording.

The page's pictures of the admin are taken with no Raspberry Pi on the
network. This module serves an interface's `web/` folder and answers every
question the interface asks from answers recorded once from a real admin, so
the interface draws the desk it draws on a Pi.

A recording is a JSON file in RECORDINGS, one for each version of Previously.
It maps a request, such as `GET /api/status`, to the answer the admin gave:
its status, its content type, and its body. A stream, such as Activity
Monitor's, is kept as the chunks the admin sent and the seconds between them,
and played again from its start whenever it runs out.

`Replay` answers from a recording. `Recorder` stands in front of a real admin,
passes every question on, and writes down what the admin answered. Both serve
the interface from a folder of their own, so the interface pictured is the one
a release pins, whatever the admin behind the recorder serves itself.

`interface/answers.d.ts` of the interface is the contract: `contract_routes`
reads the routes it names in `GetAnswers`, and `missing_routes` says which of
them a recording has no answer for.
"""

import base64
import http.client
import http.server
import json
import mimetypes
import pathlib
import re
import socket
import subprocess
import threading
import time
import urllib.parse

HERE = pathlib.Path(__file__).parent

#: Where the recordings live, one JSON file for each version: beside site/
#: rather than in it, since every file in site/ but code is published.
RECORDINGS = HERE.parent / "recordings"

#: The repository the interface comes from, which every backend pins as a
#: submodule at the folder of the same name.
ADMIN_REPOSITORY = "https://github.com/phranck/previously-admin.git"

#: The folder of the interface that a backend serves.
WEB = "web"

#: The interface's file that says what a backend answers.
CONTRACT = "interface/answers.d.ts"

#: The loopback address both servers listen on.
LOOPBACK = "127.0.0.1"

#: Where every question to the admin's JSON API starts.
API = "/api/"

#: The content type of a stream of server-sent events.
EVENT_STREAM = "text/event-stream"

#: The content type of an answer whose body the recording keeps as JSON.
JSON_TYPE = "application/json"

#: How long the recorder waits for the admin behind it, in seconds.
UPSTREAM_SECONDS = 30

#: How long one of the admin's addresses may take to take a connection before
#: the next is tried, in seconds.
CONNECT_SECONDS = 3

#: How many bytes the recorder reads of a stream at a time.
STREAM_CHUNK_BYTES = 65536

#: The block of answers.d.ts that names every route the interface reads, and
#: one route in it.
GET_ANSWERS = re.compile(r"export interface GetAnswers \{(.*?)\n\}", re.S)
ROUTE = re.compile(r'"(/api/[^"]*)"\s*:')

#: The headers the recorder does not pass on to the admin: the browser's own
#: address and cookies, and a compression the recording would have to undo.
NOT_PASSED_ON = {"host", "origin", "referer", "cookie", "accept-encoding", "connection"}

#: The headers of the admin's answer the recorder does not pass back, because
#: it sends the body whole and keeps the session to itself.
NOT_PASSED_BACK = {"set-cookie", "transfer-encoding", "connection", "content-length",
                   "content-encoding", "keep-alive"}


def answering_address(host, port):
    """The first of a host's addresses that takes a connection.

    A router names a Pi with IPv6 addresses it no longer has as well, and a
    connection to one of those waits seconds before it fails, so the recorder
    connects to the address that answers rather than to the name.

    Raises:
        OSError: where none of them takes a connection.
    """
    failure = OSError(f"{host} resolves to nothing")
    for *_, place in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
        try:
            socket.create_connection(place[:2], timeout=CONNECT_SECONDS).close()
            return place[0]
        except OSError as error:
            failure = error
    raise failure


def request_key(method, target):
    """The key a request is recorded under, such as `GET /api/status`.

    Args:
        method: The request's method.
        target: Its path and query, as the request line names them.
    """
    return f"{method} {target}"


def contract_routes(contract_text):
    """The routes the interface reads, as answers.d.ts names them in GetAnswers.

    Raises:
        ValueError: where the text holds no GetAnswers, so an interface that
            renamed it stops the shot rather than passing every check.
    """
    found = GET_ANSWERS.search(contract_text)
    if found is None:
        raise ValueError("answers.d.ts names no GetAnswers")
    return ROUTE.findall(found.group(1))


def missing_routes(recording, routes):
    """The routes of a contract that a recording has no answer for."""
    return [route for route in routes if request_key("GET", route) not in recording["answers"]]


def read_recording(path):
    """A recording as RECORDINGS keeps it."""
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def write_recording(path, recording):
    """Writes a recording with its keys in order, so a new one differs from
    the last only where the admin answered differently."""
    pathlib.Path(path).write_text(json.dumps(recording, indent=1, sort_keys=True, ensure_ascii=False)
                                  + "\n", encoding="utf-8")


def pinned_interface(commit, destination):
    """Fetches the interface at one commit, with its `web/` and its contract.

    The `web/` folder is built and committed in the interface's repository,
    so the commit holds what a backend serves at that pin.

    Args:
        commit: The commit a release pins as its submodule.
        destination: An empty folder the interface is checked out into.

    Returns:
        The folder.
    """
    destination = pathlib.Path(destination)
    for arguments in (["init", "--quiet"],
                      ["fetch", "--quiet", "--depth", "1", ADMIN_REPOSITORY, commit],
                      ["-c", "advice.detachedHead=false", "checkout", "--quiet", "FETCH_HEAD"]):
        subprocess.run(["git", "-C", str(destination), *arguments], check=True)
    return destination


def body_of(record):
    """The bytes of a recorded answer."""
    if "json" in record:
        return json.dumps(record["json"], ensure_ascii=False).encode()
    return base64.b64decode(record.get("base64", ""))


def recorded(status, content_type, body):
    """An answer as a recording keeps it: JSON as JSON, anything else as
    Base64, so a person can read what the admin said about itself."""
    record = {"status": status, "type": content_type}
    if content_type.split(";")[0].strip() == JSON_TYPE:
        try:
            record["json"] = json.loads(body)
            return record
        except ValueError:
            pass
    record["base64"] = base64.b64encode(body).decode()
    return record


def as_released(key, body, release):
    """An answer changed to name the release being pictured.

    `GET /api/pi` names the release in `version`, which About shows, and
    `GET /api/update` names it as installed and published, so nothing on the
    desk offers an update to it.

    Args:
        key: The request's key.
        body: The recorded answer's JSON.
        release: The release as the page writes it, such as 0.3.0.
    """
    path = key.split(" ", 1)[1].split("?", 1)[0]
    if path == "/api/pi":
        return {**body, "version": release}
    if path == "/api/update":
        return {**body, "installed": release, "published": release, "newer": False}
    return body


class Interface(http.server.BaseHTTPRequestHandler):
    """Serves the interface's files from the server's `web` folder. The two
    servers below answer the admin's JSON API on top of it."""

    def log_message(self, format, *arguments):
        """Says nothing for each request, as the job's log is about pictures."""

    def path_only(self):
        """The request's path without its query."""
        return urllib.parse.urlsplit(self.path).path

    def serve_file(self):
        """Answers with a file of the interface, or 404 for none."""
        web = self.server.web.resolve()
        relative = self.path_only().lstrip("/") or "index.html"
        place = (web / urllib.parse.unquote(relative)).resolve()
        if web not in place.parents or not place.is_file():
            self.answer(404, "text/plain", b"not found")
            return
        self.answer(200, mimetypes.guess_type(place.name)[0] or "application/octet-stream",
                    place.read_bytes())

    def answer(self, status, content_type, body):
        """Sends a whole answer."""
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def asked_body(self):
        """The body the browser sent, or nothing."""
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""


class Replaying(Interface):
    """Answers the admin's JSON API from the server's recording."""

    def do_GET(self):
        self.respond()

    def do_HEAD(self):
        self.respond()

    def do_POST(self):
        self.asked_body()
        self.respond()

    def respond(self):
        """Answers one request from the recording, or with a file."""
        if not self.path_only().startswith(API):
            self.serve_file()
            return
        key = request_key(self.command, self.path)
        record = self.server.recording["answers"].get(key)
        if record is None:
            self.server.unanswered.add(key)
            self.answer(404, JSON_TYPE, b'{"error": "not recorded"}')
            return
        if "stream" in record:
            self.play(record)
            return
        body = body_of(record)
        if "json" in record:
            body = json.dumps(as_released(key, record["json"], self.server.release),
                              ensure_ascii=False).encode()
        self.answer(record["status"], record["type"], body)

    def play(self, record):
        """Plays a recorded stream from its start, again and again, until the
        browser goes away."""
        self.send_response(record["status"])
        self.send_header("Content-Type", record["type"])
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            while True:
                for seconds, chunk in record["stream"]:
                    time.sleep(seconds)
                    self.wfile.write(chunk.encode())
                    self.wfile.flush()
                if not record["stream"]:
                    return
        except OSError:
            return


class Recording(Interface):
    """Passes the admin's JSON API on to a real admin and writes down what it
    answers, signed in where the server holds a session cookie."""

    def do_GET(self):
        self.respond()

    def do_HEAD(self):
        self.respond()

    def do_POST(self):
        self.respond(self.asked_body())

    def respond(self, body=None):
        """Passes one request on, or answers with a file."""
        if not self.path_only().startswith(API):
            self.serve_file()
            return
        headers = {name: value for name, value in self.headers.items()
                   if name.lower() not in NOT_PASSED_ON}
        upstream = self.server.upstream
        if self.command == "POST":
            headers["Origin"] = f"{upstream.scheme}://{upstream.netloc}"
        if self.server.cookie:
            headers["Cookie"] = self.server.cookie
        # One request to a connection, as the browser's own to the admin are
        # not: an answer the admin sends without a length ends only when the
        # connection closes.
        headers["Connection"] = "close"
        headers["Host"] = upstream.netloc
        connection = http.client.HTTPConnection(self.server.address, upstream.port,
                                                timeout=UPSTREAM_SECONDS)
        try:
            connection.request(self.command, self.path, body=body, headers=headers)
            answer = connection.getresponse()
            content_type = answer.getheader("Content-Type") or "application/octet-stream"
            if content_type.startswith(EVENT_STREAM):
                self.pass_stream(answer, content_type)
                return
            data = answer.read()
            self.send_response(answer.status)
            for name, value in answer.getheaders():
                if name.lower() not in NOT_PASSED_BACK:
                    self.send_header(name, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
            self.server.keep(request_key(self.command, self.path),
                             recorded(answer.status, content_type, data))
        except OSError:
            return
        finally:
            connection.close()

    def pass_stream(self, answer, content_type):
        """Passes a stream on as it arrives, and keeps each chunk with the
        seconds since the one before, until either side ends it."""
        self.send_response(answer.status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        chunks = []
        last = time.monotonic()
        try:
            while chunk := answer.read1(STREAM_CHUNK_BYTES):
                now = time.monotonic()
                chunks.append([round(now - last, 3), chunk.decode()])
                last = now
                self.wfile.write(chunk)
                self.wfile.flush()
        except OSError:
            pass
        finally:
            if chunks:
                self.server.keep(request_key(self.command, self.path),
                                 {"status": answer.status, "type": content_type, "stream": chunks})


class Replay(http.server.ThreadingHTTPServer):
    """The interface at `web`, answering from a recording, on the loopback
    address and a free port.

    Attributes:
        web: The interface's `web/` folder.
        recording: The recording, as read_recording reads it.
        release: The release being pictured, as the page writes it.
        unanswered: Every request the recording held no answer for, which
            makes a picture taken from it a picture of a broken desk.
    """

    daemon_threads = True

    def __init__(self, web, recording, release):
        super().__init__((LOOPBACK, 0), Replaying)
        self.web = pathlib.Path(web)
        self.recording = recording
        self.release = release
        self.unanswered = set()

    @property
    def url(self):
        """Where the interface answers, ending in a slash."""
        return f"http://{LOOPBACK}:{self.server_address[1]}/"

    def start(self):
        """Serves in a thread of its own until the process ends."""
        threading.Thread(target=self.serve_forever, daemon=True).start()
        return self


class Recorder(Replay):
    """The interface at `web`, answering through a real admin and recording
    every answer, on the loopback address and a free port.

    Attributes:
        upstream: Where the admin answers, split by urllib.
        cookie: The admin's session cookie, or None for an admin that keeps
            its readings open.
        recording: What was recorded so far.
    """

    def __init__(self, web, upstream, cookie=None):
        http.server.ThreadingHTTPServer.__init__(self, (LOOPBACK, 0), Recording)
        self.web = pathlib.Path(web)
        self.upstream = urllib.parse.urlsplit(upstream)
        self.address = answering_address(self.upstream.hostname, self.upstream.port)
        self.cookie = cookie
        self.recording = {"answers": {}}
        self.lock = threading.Lock()

    def keep(self, key, record):
        """Records an answer, the last one to a request winning, since a
        reading asked again is the newer one."""
        with self.lock:
            self.recording["answers"][key] = record
