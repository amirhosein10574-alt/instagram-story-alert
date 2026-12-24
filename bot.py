import os, json, time, base64, datetime
import requests

GH_TOKEN = os.environ["GITHUB_TOKEN"]
TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
IG_KEY = os.environ["IGRAMAPI_KEY"]
REPO = os.environ["GITHUB_REPOSITORY"]
FILE = "data.json"
TG = f"https://api.telegram.org/bot{TG_TOKEN}"
GH = f"https://api.github.com/repos/{REPO}/contents/{FILE}"
HEADERS = {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}

def load_state():
    r = requests.get(GH, headers=HEADERS, timeout=20)
    if r.status_code == 404:
        return {"chats": {}, "offset": 0}, None
    r.raise_for_status()
    obj = r.json()
    raw = base64.b64decode(obj["content"]).decode()
    return json.loads(raw), obj["sha"]

def save_state(state, sha):
    payload = json.dumps(state, ensure_ascii=False, indent=2)
    body = {"message": "Update bot state", "content": base64.b64encode(payload.encode()).decode()}
    if sha:
        body["sha"] = sha
    r = requests.put(GH, headers=HEADERS, json=body, timeout=20)
    r.raise_for_status()

def send(chat_id, text):
    r = requests.post(f"{TG}/sendMessage", json={"chat_id": chat_id, "text": text}, timeout=20)
    r.raise_for_status()

def username_clean(value):
    value = value.strip().lstrip("@").lower()
    if not value or len(value) > 30 or not value.replace(".", "").replace("_", "").isalnum():
        return None
    return value

def handle_updates(state):
    r = requests.get(f"{TG}/getUpdates", params={"offset": state.get("offset", 0), "timeout": 0}, timeout=20)
    r.raise_for_status()
    for update in r.json().get("result", []):
        state["offset"] = update["update_id"] + 1
        msg = update.get("message") or update.get("edited_message")
        if not msg or not msg.get("text"):
            continue
        chat_id = str(msg["chat"]["id"])
        parts = msg["text"].strip().split()
        cmd = parts[0].split("@")[0].lower()
        chat = state.setdefault("chats", {}).setdefault(chat_id, {"accounts": ["poursamadi"], "seen": {}, "last_check": ""})
        if cmd == "/start":
            send(chat_id, "ربات هشدار استوری فعاله.\nبرای افزودن پیج: /add username\nبرای حذف: /remove username\nبرای فهرست: /list")
        elif cmd == "/add" and len(parts) == 2:
            u = username_clean(parts[1])
            if not u:
                send(chat_id, "نام کاربری معتبر نیست.")
            elif u in chat["accounts"]:
                send(chat_id, f"@{u} از قبل اضافه شده.")
            else:
                chat["accounts"].append(u)
                send(chat_id, f"@{u} اضافه شد. بررسی استوری طبق سهمیه رایگان انجام می‌شود.")
        elif cmd == "/remove" and len(parts) == 2:
            u = username_clean(parts[1])
            if u and u in chat["accounts"]:
                chat["accounts"].remove(u)
                chat["seen"].pop(u, None)
                send(chat_id, f"@{u} حذف شد.")
            else:
                send(chat_id, "این پیج در فهرستت نیست.")
        elif cmd == "/list":
            accounts = chat["accounts"]
            send(chat_id, "پیج‌های تحت بررسی:\n" + ("\n".join("@" + x for x in accounts) if accounts else "هیچ پیجی اضافه نشده."))
        elif cmd == "/help":
            send(chat_id, "/add username — افزودن پیج\n/remove username — حذف پیج\n/list — نمایش فهرست")
        else:
            send(chat_id, "دستور رو متوجه نشدم. برای راهنما /help رو بفرست.")
    return state

def story_ids(data):
    items = data.get("items") or []
    return {str(x.get("story_id")) for x in items if x.get("story_id")}

def check_stories(state):
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    # One daily check per chat; calls are deduplicated across chats below.
    due = {}
    for chat_id, chat in state.get("chats", {}).items():
        if chat.get("accounts") and chat.get("last_check") != today:
            for username in chat["accounts"]:
                due.setdefault(username, set()).add(chat_id)
    results = {}
    for username, chat_ids in due.items():
        url = f"https://api.igramapi.com/v1/profiles/{username}/stories"
        try:
            r = requests.get(url, headers={"Authorization": f"Bearer {IG_KEY}"}, timeout=35)
            if r.status_code == 429:
                raise RuntimeError("محدودیت درخواست سرویس؛ بررسی بعداً تکرار می‌شود.")
            r.raise_for_status()
            results[username] = (story_ids(r.json()), None)
        except Exception as e:
            results[username] = (None, str(e)[:250])
    for chat_id, chat in state.get("chats", {}).items():
        if chat.get("last_check") == today:
            continue
        had_error = False
        for username in chat.get("accounts", []):
            ids, error = results.get(username, (None, "نتیجه دریافت نشد"))
            if error:
                had_error = True
                send(chat_id, f"خطا در بررسی @{username}: {error}")
                continue
            old = set(chat.get("seen", {}).get(username, []))
            new = ids - old
            if old and new:
                send(chat_id, f"استوری جدید برای @{username} منتشر شده است.\nhttps://www.instagram.com/{username}/")
            # First successful check creates a baseline and does not alert for old stories.
            chat.setdefault("seen", {})[username] = sorted(ids)
        if not had_error:
            chat["last_check"] = today

def main():
    state, sha = load_state()
    state = handle_updates(state)
    check_stories(state)
    save_state(state, sha)

if __name__ == "__main__":
    main()
