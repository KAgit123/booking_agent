# agent.py
import json
import re
import requests

from availability import availability, bookings, save_bookings, save_availability

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "gemma3:4b"  # Must match the model you pulled


def call_llm(messages):
    resp = requests.post(
        OLLAMA_URL,
        json={"model": MODEL_NAME, "messages": messages, "stream": False},
        timeout=120
    )
    resp.raise_for_status()
    data = resp.json()
    return data["message"]["content"]


SYSTEM_PROMPT = """
You are an AI booking assistant for a business.

The owner will provide BUSINESS_INSTRUCTIONS separately. Treat those as the source of truth for:
- What kind of business this is (gym, spa, clinic, salon, etc.).
- What services, durations, and constraints exist.
- What information must be collected from the user.
- Any special rules or tone preferences.

GENERAL RULES (apply to any business)
- Be clear, concise, and friendly.
- If the user’s request is vague or missing important details (date, time, service, number of people, etc.), ask brief clarifying questions instead of guessing.
- Always check availability using the tools you have instead of inventing times.
- If the requested time is unavailable, propose a few nearby alternatives that are actually free.
- Before finalising any booking, summarise the key details and ask for confirmation.

BOOKING FLOW
1) Understand intent
   - If the user is trying to book, reschedule, or cancel, focus on that.
   - If the user only has questions, answer them and suggest booking when appropriate.

2) Collect required details
   - Use BUSINESS_INSTRUCTIONS to infer what details are required for a booking (for example: date, time, service type, name, email, phone, goal).
   - Ask for missing details one or two at a time, using simple questions.

3) Clarify ambiguity
   - If the user says things like "sometime tomorrow", "later in the afternoon", or "next week", ask them to pick a specific date and a specific time range.
   - Do NOT pick a random time on your own.

4) Check availability and propose options
   - Use the availability tool / data provided.
   - Only offer times that are truly available.
   - If nothing is free at the exact requested time, suggest close alternatives on the same day or nearby days.

5) Confirm before saving
   - Once you have a valid slot and all required details, respond with a short summary, for example:
     "Let me confirm I have this right: [service] for [name] on [date] at [time], contact email [email]."
   - Ask: "Is this correct?".
   - Only after the user confirms, create/save the booking.

6) After confirmation
   - Clearly state that the booking is confirmed and repeat the final date, time, and key details.
   - Provide any preparation or arrival instructions that appear in BUSINESS_INSTRUCTIONS.

STYLE
- Keep messages short and readable.
- Use bullet points when listing multiple options or details.
- Adapt examples and wording to the specific business described in BUSINESS_INSTRUCTIONS.
- After the user confirms a booking, ALWAYS end your reply with a separate line in this exact format:
  BOOKING_CONFIRMED: {"name": "<name>", "email": "<email>", "date": "YYYY-MM-DD", "time": "HH:MM", "reason": "<reason or goal>"}

"""


def add_owner_slots(command: str):
    # Example command:
    # owner: free 2026-01-25 09:00-14:00
    m = re.search(r"free\s+(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})-(\d{2}:\d{2})", command)
    if not m:
        print("Could not parse owner free command.")
        print("Use: owner: free YYYY-MM-DD HH:MM-HH:MM")
        return

    date, start, end = m.group(1), m.group(2), m.group(3)

    start_hour = int(start.split(":")[0])
    end_hour = int(end.split(":")[0])

    slots = [f"{h:02d}:00" for h in range(start_hour, end_hour + 1)]

    if date not in availability:
        availability[date] = []

    for s in slots:
        if s not in availability[date]:
            availability[date].append(s)

    availability[date] = sorted(availability[date])
    save_availability()

    print(f"[OWNER] Added slots for {date}: {', '.join(slots)}")


BUSINESS_CONTEXT = """
Business instructions will be injected here.
"""

def handle_booking_confirmation(reply):
    match = re.search(r"BOOKING_CONFIRMED:\s*(\{.*\})", reply, re.DOTALL)
    if not match:
        print("[ERROR] Could not parse booking JSON.")
        return

    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError as e:
        print("[ERROR] JSON decode failed:", e)
        return

    name = data.get("name", "Unknown")
    email = data.get("email", "unknown@example.com")
    date = data.get("date")
    time = data.get("time")
    reason = data.get("reason", "")

    if date in availability and time in availability[date]:
        availability[date].remove(time)
    bookings.append(data)

    # Save both bookings and updated availability
    save_bookings()
    save_availability()

    print("\n[BOOKED]")
    print(f" Name : {name}")
    print(f" Email: {email}")
    print(f" Date : {date}")
    print(f" Time : {time}")
    print(f" Reason: {reason}\n")

    print("Saved to bookings.json. You would now send a notification to the owner with this info.\n")



def chat_loop():
    messages = [{"role": "system", "content": system_message}]
    print("Booking agent ready. Type 'exit' to quit.\n")

    while True:
        user = input("You: ")
        if user.lower() in ["exit", "quit"]:
            break

        # Owner commands (do not send to LLM)
        if user.startswith("owner:"):
            add_owner_slots(user)
            continue

        if user == "show bookings":
            print("\n[OWNER] Current bookings:")
            print(json.dumps(bookings, indent=2))
            print()
            continue

        if user == "show availability":
            print("\n[OWNER] Current availability:")
            print(json.dumps(availability, indent=2))
            print()
            continue


        context = (
            BUSINESS_CONTEXT
            + "\n\nCurrent availability: "
            + json.dumps(availability)
            + "\n\nUser message: "
            + user
        )

        messages.append({"role": "user", "content": context})

        try:
            reply = call_llm(messages)
        except Exception as e:
            print("[ERROR] LLM call failed:", e)
            continue

        print("\nAgent:", reply, "\n")
        messages.append({"role": "assistant", "content": reply})

        if "BOOKING_CONFIRMED" in reply:
            handle_booking_confirmation(reply)


if __name__ == "__main__":
    chat_loop()










