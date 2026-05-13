import getpass
import httpx
import json
import threading
from typing import Optional

SERVER_URL = "http://127.0.0.1:8001"


def register(username: str, password: str) -> bool:
    with httpx.Client(timeout=10.0) as client:
        response = client.post(
            f"{SERVER_URL}/register",
            json={"username": username, "password": password},
        )
    if response.status_code == 201:
        print("✅ Registration successful.")
        return True

    print(f"❌ Register failed: {response.status_code} {response.text}")
    return False


def login(username: str, password: str) -> Optional[str]:
    with httpx.Client(timeout=10.0) as client:
        response = client.post(
            f"{SERVER_URL}/login",
            json={"username": username, "password": password},
        )

    if response.status_code != 200:
        print(f"❌ Login failed: {response.status_code} {response.text}")
        return None

    token = response.json().get("access_token")
    if not token:
        print("❌ No access token received.")
        return None

    return token


def display_history(token: str) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(timeout=10.0) as client:
        response = client.get(f"{SERVER_URL}/messages", headers=headers)

    if response.status_code != 200:
        print(f"⚠️ Could not load history: {response.status_code} {response.text}")
        return

    messages = response.json()
    if not messages:
        print("No messages yet.")
        return

    print("\n=== Message history ===")
    for item in messages:
        created = item.get("created_at", "?")
        sender = item.get("sender", "?")
        recipient = item.get("recipient", "?")
        content = item.get("content", "")
        print(f"[{created}] {sender} -> {recipient}: {content}")
    print("=== End of history ===\n")


def listen_for_messages(token: str) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    try:
        with httpx.Client(timeout=None) as client:
            with client.stream("GET", f"{SERVER_URL}/stream", headers=headers) as response:
                if response.status_code != 200:
                    print(f"⚠️ SSE stream failed: {response.status_code} {response.text}")
                    return

                for raw_line in response.iter_lines():

                    if raw_line is None:
                        continue

                    if isinstance(raw_line, bytes):
                        line = raw_line.decode("utf-8", errors="ignore").strip()
                    else:
                        line = str(raw_line).strip()

                    if not line or not line.startswith("data:"):
                        continue

                    data = line.removeprefix("data:").strip()

                    try:
                        message = json.loads(data)
                    except json.JSONDecodeError:
                        continue

                    sender = message.get("sender", "?")
                    recipient = message.get("recipient", "?")
                    content = message.get("content", "")
                    print(f"\n🔔 New message: {sender} -> {recipient}: {content}")
                    print("> ", end="", flush=True)
    except KeyboardInterrupt:
        return
    except Exception as exc:
        print(f"⚠️ SSE listener stopped: {exc}")


def send_message(token: str, recipient: str, content: str) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(timeout=10.0) as client:
        response = client.post(
            f"{SERVER_URL}/messages",
            headers=headers,
            json={"recipient": recipient, "content": content},
        )

    if response.status_code != 201:
        print(f"❌ Send failed: {response.status_code} {response.text}")
        return

    print("✅ Message sent.")


def authenticate() -> tuple[str, str]:
    print("=== Secure Messenger CLI ===")
    while True:
        choice = input("[1] Register  [2] Login  Choose: ").strip()
        if choice not in {"1", "2"}:
            print("Please choose 1 or 2.")
            continue

        username = input("Username: ").strip()
        password = getpass.getpass("Password: ")
        if not username or not password:
            print("Username and password cannot be empty.")
            continue

        if choice == "1":
            if not register(username, password):
                continue
            print("Logging in after registration...")

        token = login(username, password)
        if token:
            return username, token

        print("Try again.")


def main() -> None:
    username, token = authenticate()
    print(f"\nWelcome, {username}! Type messages as recipient: message")
    print("Type 'quit' or 'exit' to leave.\n")

    display_history(token)

    listener = threading.Thread(target=listen_for_messages, args=(token,), daemon=True)
    listener.start()

    try:
        while True:
            text = input("> ").strip()
            if not text:
                continue
            if text.lower() in {"quit", "exit"}:
                print("Goodbye!")
                break
            if ":" not in text:
                print("Use the format: recipient: message")
                continue

            recipient, content = map(str.strip, text.split(":", 1))
            if not recipient or not content:
                print("Both recipient and message are required.")
                continue

            send_message(token, recipient, content)
    except KeyboardInterrupt:
        print("\nGoodbye!")


if __name__ == "__main__":
    main()
