"""search and execAgent against the Tactet REST API.

Usage:
    python3 tactet.py search '{"request": "..."}'
    python3 tactet.py execAgent '{"agentName": "...", "inputs": {"request": "..."}}'
    python3 tactet.py execAgent '[{"agentName": "..."}, {"agentName": "..."}]'

Reads the server address from TACTET_SERVER or ~/.tactet/server, and the integration
token from TACTET_TOKEN or ~/.tactet/token. Waits up to 60 minutes for an answer, or the
number of seconds in TACTET_TIMEOUT or ~/.tactet/timeout. Prints one JSON object on success. On failure it
prints a message to stderr and exits non-zero, so the assistant sees what went wrong.
Given a JSON array, it makes all the calls at the same time and prints a JSON array of the
results in the same order; a call that failed is {"error": "<message>"} in its place.
"""

import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

TIMEOUT = 3600
TOKEN_FILE = "~/.tactet/token"
SERVER_FILE = "~/.tactet/server"
TIMEOUT_FILE = "~/.tactet/timeout"
CA_FILES = ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt")


class Failed(Exception):
    pass


def stop(message):
    raise Failed(message)


def server():
    value = (os.environ.get("TACTET_SERVER") or "").strip() or read(SERVER_FILE)
    if not value:
        stop(f"No agent server address. Set TACTET_SERVER, or put the address in "
             f"{SERVER_FILE}, such as https://tactet.example.com.")
    return value.rstrip("/")


def read(where):
    try:
        return open(os.path.expanduser(where), encoding="utf-8").read().strip()
    except OSError:
        return ""


def token():
    value = (os.environ.get("TACTET_TOKEN") or "").strip() or read(TOKEN_FILE)
    if not value:
        stop(f"No integration token. Set TACTET_TOKEN, or put the token in {TOKEN_FILE}. "
             "Create one from your profile in the Tactet UI.")
    return value


def timeout():
    value = (os.environ.get("TACTET_TIMEOUT") or "").strip() or read(TIMEOUT_FILE)
    if not value:
        return TIMEOUT
    try:
        seconds = float(value)
    except ValueError:
        seconds = 0
    if seconds <= 0:
        stop(f"The timeout must be a number of seconds above zero, not {value!r}. It is set in "
             f"TACTET_TIMEOUT or {TIMEOUT_FILE}.")
    return seconds


def tls():
    context = ssl.create_default_context()
    if context.cert_store_stats()["x509_ca"]:
        return context
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    for path in CA_FILES:
        if os.path.exists(path):
            return ssl.create_default_context(cafile=path)
    return context


def call(path, body):
    wait = timeout()
    request = urllib.request.Request(
        f"{server()}/api/exec/{path}",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=wait, context=tls()) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        stop(http_message(error))
    except urllib.error.URLError as error:
        stop(f"Could not reach the Tactet agent server at {server()}: {error.reason}")
    except TimeoutError:
        stop(f"The agent did not answer within {wait:g} seconds. It may still be running in Tactet, "
             "and running it again could repeat what it does. Set TACTET_TIMEOUT to wait longer next time.")
    except ValueError:
        stop(f"The answer from {server()} was not JSON. Check that the address is the Tactet "
             "agent server.")
    except OSError as error:
        stop(f"The connection to the Tactet agent server at {server()} failed: {error}")
    if not isinstance(result, dict):
        stop(f"The answer from {server()} was not a JSON object. Check that the address is "
             "the Tactet agent server.")
    return result


def http_message(error):
    try:
        payload = json.loads(error.read().decode())
    except Exception:
        payload = {}
    message = ((payload.get("error") or {}).get("message") or str(error.reason)).rstrip(".")
    if error.code == 401:
        return f"The Tactet token was refused: {message}. Ask the person for a new token."
    if error.code == 403:
        return (f"The Tactet token is not allowed to do this: {message}. An integration "
                "token can search, run agents and manage that person's own conversations.")
    return f"Tactet refused the call ({error.code}): {message}"


def one(path, body):
    if not isinstance(body, dict):
        stop("Each call must be a JSON object.")
    if path == "execAgent":
        body["stream"] = False
    result = call(path, body)
    if result.get("resultCode") == "mustLogin":
        stop("The Tactet token expired during the run. Ask the person for a new token.")
    return result


def each(path, body):
    try:
        return one(path, body)
    except Failed as error:
        return {"error": str(error)}


def run():
    if len(sys.argv) != 3 or sys.argv[1] not in ("search", "execAgent"):
        stop('Usage: tactet.py search \'{"request": "..."}\' | '
             'tactet.py execAgent \'{"agentName": "...", "inputs": {"request": "..."}}\'')
    try:
        body = json.loads(sys.argv[2])
    except json.JSONDecodeError as error:
        stop(f"The second argument must be a JSON object or array: {error}")
    if isinstance(body, list):
        if not body:
            stop("The array of calls is empty.")
        with ThreadPoolExecutor(len(body)) as pool:
            return list(pool.map(lambda b: each(sys.argv[1], b), body))
    if not isinstance(body, dict):
        stop("The second argument must be a JSON object or array.")
    return one(sys.argv[1], body)


def main():
    try:
        print(json.dumps(run()))
    except Failed as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
