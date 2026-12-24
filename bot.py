import os, json, base64, datetime
from urllib.parse import quote
import requests

GH_TOKEN = os.environ["GITHUB_TOKEN"]
TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
IG_KEY = os.environ["IGRAMAPI_KEY"]
ALLOWED_CHAT_ID = os.environ["ALLOWED_CHAT_ID"].strip()
REPO = os.environ["GITHUB_REPOSITORY"]
FILE = "data.json"
TG = f"https://api.telegram.org/bot{TG_TOKEN}"
GH = f"https://api.github.com/repos/{REPO}/contents/{FILE}"
GH_HEADERS = {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}

def load_state():
    r = requests.get(GH, headers=GH_HEADERS, timeout=20)
    if r.status_code == 404:
        return {"chats": {}, "offset": 0}, None
    r.raise_for_status()
    obj = r.json()
    raw = base64.b64decode(obj["content"]).decode("utf-8")
    return json.loads(raw), obj["sha"]

def save_state(state, sha):
    payload = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    body = {"message": "Update bot state", "content": base64.b64encode(payload.encode()).decode()}
    if sha:
        body["sha"] = sha
    r = requests.put(GH, headers=GH_HEADERS, json=body, timeout=30)
    r.raise_for_status()

def tg(method, data):
    r = requests.post(f"{TG}/{method}", data=data, timeout=60)
    r.raise_for_status()
    result = r.json()
    if not result.get("ok"):
        raise RuntimeError(result.get("description", "Telegram API error"))
    return result.get("result")

def send(chat_id, text):
    tg("sendMessage", {"chat_id": str(chat_id), "text": text, "disable_web_page_preview": "true"})

def send_story(chat_id, username, item):
    media_url = item.get("media_url")
    story_id = str(item.get("story_id", ""))
    kind = (item.get("type") or "").lower()
    caption = f"استوری جدید از @{username}"
    if item.get("taken_at"):
        stamp = datetime.datetime.fromtimestamp(int(item["taken_at"]), datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        caption += f"\nزمان: {stamp}"
    caption += f"\nشناسه: {story_id}"
    try:
        if media_url and kind == "image":
            tg("sendPhoto", {"chat_id": str(chat_id), "photo": media_url, "caption": caption[:1024]})
        elif media_url and kind == "video":
            tg("sendVideo", {"chat_id": str(chat_id), "video": media_url, "caption": caption[:1024], "supports_streaming": "true"})
        else:
            send(chat_id, caption + ("\n" + media_url if media_url else "\nلینک رسانه در پاسخ API موجود نبود."))
    except Exception:
        # Fallback if Telegram cannot fetch the temporary Instagram CDN URL.
        send(chat_id, caption + ("\n" + media_url if media_url else "\nارسال مستقیم رسانه ناموفق بود."))

def username_clean(value):
    value = value.strip().lstrip("@").lower()
    if not value or len(value) > 30 or not value.replace(".", "").replace("_", "").isalnum():
        return None
    return value

def handle_updates(state):
    r = requests.get(f"{TG}/getUpdates", params={"offset": state.get("offset", 0), "timeout": 0, "allowed_updates": json.dumps(["message"])}, timeout=20)
    r.raise_for_status()
    for update in r.json().get("result", []):
        state["offset"] = update["update_id"] + 1
        msg = update.get("message") or update.get("edited_message")
        if not msg or not msg.get("text"):
            continue
        chat_id = str(msg["chat"]["id"])
        if chat_id != ALLOWED_CHAT_ID:
            continue
        parts = msg["text"].strip().split()
        cmd = parts[0].split("@")[0].lower()
        chat = state.setdefault("chats", {}).setdefault(chat_id, {"accounts": ["poursamadi"], "seen": {}, "last_check_by_account": {}})
        if cmd == "/start":
            send(chat_id, "ربات هشدار استوری فعاله. پیج @poursamadi در فهرست قرار دارد.\n/add username برای افزودن\n/remove username برای حذف\n/list برای فهرست\n/help برای راهنما")
        elif cmd == "/add" and len(parts) == 2:
            u = username_clean(parts[1])
            if not u:
                send(chat_id, "نام کاربری معتبر نیست.")
            elif u in chat["accounts"]:
                send(chat_id, f"@{u} از قبل اضافه شده.")
            else:
                chat["accounts"].append(u)
                chat["last_check_by_account"].pop(u, None)
                send(chat_id, f"@{u} اضافه شد.")
        elif cmd == "/remove" and len(parts) == 2:
            u = username_clean(parts[1])
            if u and u in chat["accounts"]:
                chat["accounts"].remove(u)
                chat["seen"].pop(u, None)
                chat["last_check_by_account"].pop(u, None)
                send(chat_id, f"@{u} حذف شد.")
            else:
                send(chat_id, "این پیج در فهرستت نیست.")
        elif cmd == "/list":
            accounts = chat["accounts"]
            send(chat_id, "پیج‌های تحت بررسی:\n" + ("\n".join("@" + x for x in accounts) if accounts else "هیچ پیجی اضافه نشده."))
        elif cmd == "/help":
            send(chat_id, "/add username — افزودن پیج\n/remove username — حذف پیج\n/list — نمایش فهرست\nاستوری جدید به‌صورت عکس یا ویدیو ارسال می‌شود. بررسی هر پیج روزی یک بار است.")
        else:
            send(chat_id, "دستور را متوجه نشدم. /help را بفرست.")
    return state

def check_stories(state):
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    due = {}
    for chat_id, chat in state.get("chats", {}).items():
        if chat_id != ALLOWED_CHAT_ID:
            continue
        checks = chat.setdefault("last_check_by_account", {})
        for username in chat.get("accounts", []):
            if checks.get(username) != today:
                due.setdefault(username, set()).add(chat_id)

    for username, chat_ids in due.items():
        url = f"https://api.igramapi.com/v1/profiles/{quote(username, safe='')}/stories"
        try:
            r = requests.get(url, headers={"Authorization": f"Bearer {IG_KEY}"}, timeout=40)
            r.raise_for_status()
            items = r.json().get("items") or []
        except Exception as e:
            for chat_id in chat_ids:
                send(chat_id, f"بررسی @{username} انجام نشد: {str(e)[:180]}")
            continue

        current_ids = {str(x.get("story_id")) for x in items if x.get("story_id")}
        for chat_id in chat_ids:
            chat = state["chats"][chat_id]
            old = set(chat.get("seen", {}).get(username, []))
            new_items = [x for x in items if str(x.get("story_id")) in current_ids - old]
            # First successful check only records the current stories as a baseline.
            if old:
                for item in new_items:
                    send_story(chat_id, username, item)
            chat.setdefault("seen", {})[username] = sorted(current_ids)[-300:]
            chat.setdefault("last_check_by_account", {})[username] = today

def main():
    state, sha = load_state()
    handle_updates(state)
    check_stories(state)
    save_state(state, sha)

if __name__ == "__main__":
    main()
