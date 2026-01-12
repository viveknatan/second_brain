#!/usr/bin/env python3
"""CLI tool for capturing thoughts directly to the database."""
import argparse
import sys
from datetime import datetime


def capture_thought(text: str) -> int:
    """Capture a thought directly to the SQLite database.

    Returns the capture ID.
    """
    from app.database import SessionLocal, init_db
    from app.models import Capture

    init_db()
    db = SessionLocal()

    try:
        capture = Capture(raw_text=text.strip())
        db.add(capture)
        db.commit()
        db.refresh(capture)
        return capture.id
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(
        description="Capture a thought to your Second Brain",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    capture "Need to follow up with Sarah about the Member360 timeline"
    capture "Idea: use LangGraph for automated report generation"
    echo "Quick thought" | capture -

Interactive mode:
    capture
    (then type your thought and press Enter)
        """,
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="The thought to capture (or - to read from stdin)",
    )

    args = parser.parse_args()

    # Determine the text to capture
    if args.text and args.text[0] == "-":
        # Read from stdin
        text = sys.stdin.read().strip()
    elif args.text:
        # Join all arguments
        text = " ".join(args.text)
    else:
        # Interactive mode
        print("Enter your thought (press Enter when done):")
        text = input().strip()

    if not text:
        print("Error: No text provided", file=sys.stderr)
        sys.exit(1)

    capture_id = capture_thought(text)
    print(f"Captured! (ID: {capture_id})")


if __name__ == "__main__":
    main()
