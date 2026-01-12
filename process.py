#!/usr/bin/env python3
"""Nightly processing job to classify captures using Claude API."""
import json
import os
from datetime import date, datetime
from typing import Optional

import anthropic
from dotenv import load_dotenv

from app.database import SessionLocal, init_db
from app.models import Capture, DailyDigest, Project

load_dotenv()

CLASSIFICATION_PROMPT = """You are a classification system for a personal knowledge management tool.

## Context
The user works in healthcare data analytics, managing projects including:
- Member360 Salesforce implementation
- LangGraph autonomous agents
- Contact center analytics (Cisco UCCE, Acqueon)
- Medicare enrollment campaigns
- Team management and QBRs

## Available Projects
{projects}

## Task
For each captured thought below, return a JSON object with:
- id: The original capture ID (integer)
- summary: One sentence, max 15 words
- category: One of [project, idea, action, person, admin]
- project_tag: Best matching project from the list above, or "general"
- next_action: If actionable, the specific next step. Otherwise null.
- due_date: If a deadline is mentioned or implied, YYYY-MM-DD format. Otherwise null.
- confidence: Your confidence in this classification, 0.0 to 1.0

## Captures to Process
{captures}

## Output Format
Return ONLY a JSON array of objects, one per capture. No markdown, no explanation."""


def get_unprocessed_captures(db) -> list[Capture]:
    """Get all unprocessed captures."""
    return db.query(Capture).filter(Capture.processed == False).all()


def get_project_names(db) -> list[str]:
    """Get all project names."""
    projects = db.query(Project).all()
    return [p.name for p in projects]


def format_captures_for_prompt(captures: list[Capture]) -> str:
    """Format captures for the Claude prompt."""
    lines = []
    for c in captures:
        lines.append(f"[ID: {c.id}] {c.raw_text}")
    return "\n".join(lines)


def classify_captures(captures: list[Capture], project_names: list[str]) -> list[dict]:
    """Send captures to Claude API for classification."""
    client = anthropic.Anthropic()

    prompt = CLASSIFICATION_PROMPT.format(
        projects=", ".join(project_names),
        captures=format_captures_for_prompt(captures),
    )

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = message.content[0].text

    # Parse JSON response
    try:
        return json.loads(response_text)
    except json.JSONDecodeError:
        # Try to extract JSON from response if wrapped in markdown
        import re

        match = re.search(r"\[.*\]", response_text, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError(f"Could not parse response: {response_text}")


def update_captures(db, classifications: list[dict]) -> int:
    """Update captures with classification results."""
    updated = 0
    for item in classifications:
        capture = db.query(Capture).filter(Capture.id == item["id"]).first()
        if not capture:
            continue

        capture.summary = item.get("summary")
        capture.category = item.get("category")
        capture.project_tag = item.get("project_tag")
        capture.next_action = item.get("next_action")
        capture.confidence = item.get("confidence")
        capture.processed = True

        # Parse due date
        due_date_str = item.get("due_date")
        if due_date_str:
            try:
                capture.due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date()
            except ValueError:
                pass

        # Low confidence items go to inbox
        if capture.confidence and capture.confidence < 0.7:
            capture.category = "inbox"

        updated += 1

    db.commit()
    return updated


def generate_daily_digest(db) -> Optional[str]:
    """Generate a daily digest summary."""
    client = anthropic.Anthropic()

    # Get today's processed captures
    today = date.today()
    captures = (
        db.query(Capture)
        .filter(Capture.processed == True)
        .order_by(Capture.created_at.desc())
        .limit(20)
        .all()
    )

    if not captures:
        return None

    captures_text = "\n".join(
        [f"- [{c.category or 'uncategorized'}] {c.summary or c.raw_text}" for c in captures]
    )

    prompt = f"""Create a brief daily digest (max 150 words) summarizing these captured thoughts.
Focus on:
1. Key actions to take
2. Important ideas or insights
3. People to follow up with

Captures:
{captures_text}

Write the digest in a friendly, actionable tone. Use bullet points."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )

    digest_content = message.content[0].text

    # Save or update today's digest
    existing = db.query(DailyDigest).filter(DailyDigest.digest_date == today).first()
    if existing:
        existing.content = digest_content
    else:
        db.add(DailyDigest(digest_date=today, content=digest_content))
    db.commit()

    return digest_content


def main():
    """Run the nightly processing job."""
    init_db()
    db = SessionLocal()

    try:
        # Get unprocessed captures
        captures = get_unprocessed_captures(db)
        if not captures:
            print("No unprocessed captures found.")
            return

        print(f"Found {len(captures)} unprocessed capture(s)")

        # Get project names for classification
        project_names = get_project_names(db)

        # Classify in batches of 20 to stay within token limits
        batch_size = 20
        total_updated = 0

        for i in range(0, len(captures), batch_size):
            batch = captures[i : i + batch_size]
            print(f"Processing batch {i // batch_size + 1}...")

            classifications = classify_captures(batch, project_names)
            updated = update_captures(db, classifications)
            total_updated += updated

        print(f"Updated {total_updated} capture(s)")

        # Generate daily digest
        print("Generating daily digest...")
        digest = generate_daily_digest(db)
        if digest:
            print("Daily digest generated:")
            print("-" * 40)
            print(digest)
            print("-" * 40)

    finally:
        db.close()


if __name__ == "__main__":
    main()
