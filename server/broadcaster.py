"""
broadcaster.py — Real-time message broadcasting for SSE.

╔══════════════════════════════════════════════════════════════╗
║  When a message is sent, this module publishes it to all     ║
║  connected clients instantly via Server-Sent Events (SSE).   ║
╚══════════════════════════════════════════════════════════════╝

HOW IT WORKS:

  1. Each connected client calls GET /stream and "subscribes"
  2. The broadcaster creates a Queue for that client
  3. When a new message is sent via POST /messages:
     - The message is encrypted and saved to the database
     - Then it's published to the broadcaster
     - The broadcaster sends it to ALL subscribed clients
  4. Each client receives the message instantly (no polling)

WHY asyncio.Queue?

  - Thread-safe: Multiple async tasks can use it simultaneously
  - Non-blocking: If the queue is empty, await queue.get() waits
             without blocking other tasks
  - Fast: In-memory, no database lookups

EXAMPLE FLOW:

  Alice logs in:
    broadcaster.subscribe("alice")
    → broadcaster.subscribers["alice"] = asyncio.Queue()

  Bob sends a message to alice:
    message = {"sender": "bob", "content": "hello", ...}
    await broadcaster.publish(message)
    → Broadcaster iterates all subscribers
    → Puts message in each queue
    → alice's queue now has the message
    → alice's SSE stream receives it

  Alice logs out:
    broadcaster.unsubscribe("alice")
    → Removes the queue
"""

import asyncio
import json
import logging
from typing import Dict

logger = logging.getLogger(__name__)


class Broadcaster:
    """
    Manages concurrent subscriptions and publishes messages to all of them.
    """

    def __init__(self):
        # Dictionary: { username: asyncio.Queue }
        # Each queue holds messages for one connected client
        self.subscribers: Dict[str, asyncio.Queue] = {}

    async def subscribe(self, username: str) -> asyncio.Queue:
        """
        Register a new client (subscriber).
        Returns the queue that will receive messages for this client.

        Called when: GET /stream is called
        """
        queue = asyncio.Queue()
        self.subscribers[username] = queue
        logger.debug("subscribe username=%s", username)
        return queue

    def unsubscribe(self, username: str) -> None:
        """
        Unregister a client (they disconnected).

        Called when: Client closes the connection or logs out
        """
        if username in self.subscribers:
            del self.subscribers[username]
            logger.debug("unsubscribe username=%s", username)

    async def publish(self, message: dict) -> None:
        """
        Broadcast a message to all connected subscribers.

        Called when: POST /messages is called

        Args:
            message: The message dict to broadcast
                    Example: {
                        "id": 1,
                        "sender": "alice",
                        "recipient": "bob",
                        "content": "hello",
                        "created_at": "2026-05-09T12:34:56"
                    }
        """
        # Iterate over all connected clients
        logger.debug("subscribers=%s", list(self.subscribers.keys()))
        logger.debug("message=%s", message)
        for username, queue in list(self.subscribers.items()):
            # Only deliver the message to relevant users
            if username != message.get("sender") and username != message.get("recipient"):
                continue

            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                pass


# Global broadcaster instance — shared across all routes
broadcaster = Broadcaster()
