#!/usr/bin/env python3
"""
Seed script to populate the database with sample users and messages.
Run this after starting the server to have some data for testing.
"""

import sys
import os
from pathlib import Path

# Add server directory to path so we can import modules
server_dir = Path(__file__).parent / "server"
sys.path.insert(0, str(server_dir))

from server.models import User, Message, SessionLocal
from server.auth import hash_password
from datetime import datetime


def seed_database():
    """Populate the database with sample data."""
    db = SessionLocal()

    try:
        # Check if already seeded
        if db.query(User).count() > 0:
            print("Database already has users. Skipping seed.")
            return

        # Create sample users
        users_data = [
            {"username": "alice", "password": "alice123"},
            {"username": "bob", "password": "bob123"},
            {"username": "charlie", "password": "charlie123"},
        ]

        users = {}
        for user_data in users_data:
            user = User(
                username=user_data["username"],
                password_hash=hash_password(user_data["password"])
            )
            db.add(user)
            users[user_data["username"]] = user

        db.commit()

        # Create sample messages
        messages_data = [
            {"sender": "alice", "recipient": "bob", "content": "Hey Bob, how are you?"},
            {"sender": "bob", "recipient": "alice", "content": "Hi Alice! I'm good, thanks. You?"},
            {"sender": "alice", "recipient": "charlie", "content": "Charlie, want to join our chat?"},
            {"sender": "charlie", "recipient": "alice", "content": "Sure Alice! What's up?"},
            {"sender": "bob", "recipient": "charlie", "content": "Hey Charlie, nice to meet you!"},
        ]

        for msg_data in messages_data:
            sender = users[msg_data["sender"]]
            recipient = users[msg_data["recipient"]]
            message = Message(
                sender_id=sender.id,
                recipient_id=recipient.id,
                content=msg_data["content"],
                created_at=datetime.utcnow()
            )
            db.add(message)

        db.commit()
        print("✅ Database seeded with sample users and messages.")
        print("Users: alice, bob, charlie (passwords: alice123, bob123, charlie123)")
        print("Messages: 5 sample messages between them.")

    except Exception as e:
        db.rollback()
        print(f"❌ Error seeding database: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
