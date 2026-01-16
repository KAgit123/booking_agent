from flask import Flask, request, jsonify, render_template_string
import json

from agent import (
    call_llm,
    availability,
    bookings,
    save_availability,
    save_bookings,
    BUSINESS_CONTEXT,
    SYSTEM_PROMPT,
    handle_booking_confirmation,
)

app = Flask(__name__)

messages = [{"role": "system", "content": SYSTEM_PROMPT}]

CONFIG_FILE = "business_config.json"

def load_business_config():
    try:
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
            return data.get("instructions", "")
    except FileNotFoundError:
        return ""

def save_business_config(text):
    with open(CONFIG_FILE, "w") as f:
        json.dump({"instructions": text}, f)

business_instructions = load_business_config()

HTML = """
<!doctype html>
<html>
<head>
  <title>Booking Chat</title>
  <style>
    body {
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #f3f4f6;
      display: flex;
      justify-content: center;
      align-items: center;
      height: 100vh;
      margin: 0;
    }
    .chat-wrapper {
      width: 380px;
      height: 600px;
      border-radius: 20px;
      overflow: hidden;
      box-shadow: 0 10px 30px rgba(0,0,0,0.15);
      background: #ffffff;
      display: flex;
      flex-direction: column;
    }
    .chat-header {
      padding: 16px;
      color: #fff;
      background: linear-gradient(135deg,#6366f1,#ec4899,#f97316);
    }
    .chat-header-title {
      font-weight: 600;
      font-size: 20px;
    }
    .chat-header-sub {
      font-size: 12px;
      opacity: 0.9;
      margin-top: 4px;
    }
    .chat-body {
      flex: 1;
      padding: 16px;
      background: #f9fafb;
      overflow-y: auto;
    }
    .msg {
      max-width: 80%;
      margin-bottom: 10px;
      padding: 10px 14px;
      border-radius: 16px;
      font-size: 14px;
    }
    .msg-user {
      margin-left: auto;
      background: #4f46e5;
      color: #fff;
      border-bottom-right-radius: 4px;
    }
    .msg-bot {
      margin-right: auto;
      background: #e5e7eb;
      border-bottom-left-radius: 4px;
    }
    .chat-input {
      display: flex;
      padding: 10px;
      border-top: 1px solid #e5e7eb;
      background: #fff;
    }
    .chat-input input {
      flex: 1;
      border: none;
      outline: none;
      padding: 10px;
      border-radius: 999px;
      background: #f3f4f6;
      font-size: 14px;
    }
    .chat-input button {
      margin-left: 8px;
      border: none;
      border-radius: 999px;
      padding: 0 16px;
      background: #4f46e5;
      color: #fff;
      cursor: pointer;
      font-weight: 600;
    }
  </style>
</head>
<body>
  <div class="chat-wrapper">
    <div class="chat-header">
      <div class="chat-header-title">Smart Bot</div>
      <div class="chat-header-sub">Chat with the assistant</div>
    </div>
    <div id="chat" class="chat-body"></div>
    <div class="chat-input">
      <input id="msg" placeholder="Type your message..." onkeydown="if(event.key==='Enter'){sendMsg();}">
      <button onclick="sendMsg()">Send</button>
    </div>
  </div>

<script>
const chat = document.getElementById('chat');

function addMsg(text, who) {
  const div = document.createElement('div');
  div.className = 'msg ' + (who === 'user' ? 'msg-user' : 'msg-bot');
  div.textContent = text;
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
}

async function sendMsg() {
  const input = document.getElementById('msg');
  const text = input.value.trim();
  if (!text) return;
  addMsg(text, 'user');
  input.value = '';

  const res = await fetch('/chat', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({message: text})
  });
  const data = await res.json();
  addMsg(data.reply, 'bot');
}

// initial greeting
window.onload = () => {
  addMsg("Hi, how can I help you today?", "bot");
};
</script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/admin-42")
def admin():
    rows = ""
    for b in bookings:
        rows += (
            "<tr>"
            f"<td>{b.get('date','')}</td>"
            f"<td>{b.get('time','')}</td>"
            f"<td>{b.get('name','')}</td>"
            f"<td>{b.get('email','')}</td>"
            f"<td>{b.get('reason','')}</td>"
            "</tr>"
        )

    html = f"""
    <html>
    <head>
      <title>Admin - Bookings</title>
      <style>
        body {{
          font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          background: #f3f4f6;
          display: flex;
          justify-content: center;
          align-items: flex-start;
          padding: 40px 0;
          margin: 0;
        }}
        .admin-card {{
          width: 900px;
          background: #ffffff;
          border-radius: 16px;
          box-shadow: 0 10px 30px rgba(0,0,0,0.12);
          padding: 24px 28px;
        }}
        h1 {{
          margin-top: 0;
          margin-bottom: 16px;
        }}
        h2 {{
          margin-top: 24px;
          margin-bottom: 8px;
        }}
        textarea {{
          font-family: inherit;
          width: 100%;
        }}
        form {{
          margin-bottom: 8px;
        }}
        table {{
          width: 100%;
          border-collapse: collapse;
          margin-top: 8px;
        }}
        th, td {{
          border: 1px solid #e5e7eb;
          padding: 8px 10px;
          text-align: left;
        }}
        th {{
          background: #f9fafb;
        }}
        button {{
          margin-top: 6px;
          padding: 6px 12px;
          border-radius: 999px;
          border: none;
          background: #4f46e5;
          color: #fff;
          font-weight: 600;
          cursor: pointer;
        }}
        label {{
          display: inline-block;
          margin-top: 4px;
        }}
        input[type="date"], input[type="time"] {{
          margin-left: 4px;
        }}
      </style>
    </head>
    <body>
      <div class="admin-card">
        <h1>Admin – Bookings</h1>

        <h2>Business instructions</h2>
        <form method="post" action="/admin-42/config">
          <textarea name="instructions" rows="6">{business_instructions}</textarea><br>
          <button type="submit">Save instructions</button>
        </form>

        <h2>Add availability</h2>
        <form method="post" action="/admin-42/availability">
          <label>Date:
            <input type="date" name="date" required>
          </label>
          <br>
          <label>Start time:
            <input type="time" name="start" required>
          </label>
          <br>
          <label>End time:
            <input type="time" name="end" required>
          </label>
          <br>
          <button type="submit">Add slots</button>
        </form>

        <h2>Bookings</h2>
        <table>
          <tr>
            <th>Date</th>
            <th>Time</th>
            <th>Name</th>
            <th>Email</th>
            <th>Reason</th>
          </tr>
          {rows}
        </table>
      </div>
    </body>
    </html>
    """
    return html

@app.route("/admin-42/config", methods=["POST"])
def admin_config():
    global business_instructions
    text = request.form.get("instructions", "")
    business_instructions = text
    save_business_config(text)
    return "Saved. <a href='/admin-42'>Back to admin</a>"

@app.route("/admin-42/availability", methods=["POST"])
def admin_availability():
    date = request.form.get("date", "")
    start = request.form.get("start", "")
    end = request.form.get("end", "")

    if not date or not start or not end:
        return "Missing fields. <a href='/admin-42'>Back</a>"

    # Generate slots from start to end, hourly, like add_owner_slots
    try:
        start_hour = int(start.split(":")[0])
        end_hour = int(end.split(":")[0])
    except ValueError:
        return "Invalid time format. <a href='/admin-42'>Back</a>"

    if end_hour < start_hour:
        return "End time must be after start time. <a href='/admin-42'>Back</a>"

    slots = [f"{h:02d}:00" for h in range(start_hour, end_hour + 1)]

    if date not in availability:
        availability[date] = []

    for s in slots:
        if s not in availability[date]:
            availability[date].append(s)

    availability[date] = sorted(availability[date])
    save_availability()

    return f"Added slots for {date}: {', '.join(slots)}. <a href='/admin-42'>Back to admin</a>"

@app.route("/chat", methods=["POST"])
def chat_route():
    user = request.json.get("message", "")
    if not user:
        return jsonify({"reply": "Please type a message."})

    context = (
        business_instructions
        + "\n\nCurrent availability: "
        + json.dumps(availability)
        + "\n\nUser message: "
        + user
    )

    messages.append({"role": "user", "content": context})
    reply = call_llm(messages)
    messages.append({"role": "assistant", "content": reply})

    if "BOOKING_CONFIRMED" in reply:
        handle_booking_confirmation(reply)

    return jsonify({"reply": reply})

if __name__ == "__main__":
    app.run(debug=True)

