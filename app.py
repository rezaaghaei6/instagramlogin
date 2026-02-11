from flask import Flask, request, jsonify
from instagrapi import Client
import os
import json
import random
import time
from pathlib import Path
from datetime import datetime

app = Flask(__name__)

SESSIONS_DIR = Path("sessions")
SESSIONS_DIR.mkdir(exist_ok=True)

def human_delay(min_sec=2.5, max_sec=7.0):
    time.sleep(random.uniform(min_sec, max_sec))

def get_client(proxy=None):
    cl = Client()
    cl.delay_range = [random.randint(4, 10), random.randint(11, 20)]
    cl.request_timeout = 25

    cl.set_device({
        "app_version": "330.0.0.0.0",
        "android_version": 14,
        "android_release": "14.0.0",
        "dpi": "480dpi",
        "resolution": "1080x2400",
        "manufacturer": "Google",
        "device": "Pixel 8 Pro",
        "model": "Pixel 8 Pro",
        "cpu": "arm64-v8a",
    })

    ua_list = [
        "Instagram 330.0.0.0.0 Android (34/14; 480dpi; 1080x2400; Google; Pixel 8 Pro; pixel8pro; qcom; en_US; 567067343)",
        "Instagram 329.0.0.0.0 Android (33/13; 440dpi; 1080x2340; samsung; SM-S928B; x1s; fa_IR; 566000000)",
    ]
    cl.set_user_agent(random.choice(ua_list))

    if proxy:
        cl.set_proxy(proxy)
        print(f"Proxy set: {proxy}")

    return cl

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    username = data.get('username')
    password = data.get('password')
    proxy = data.get('proxy')  # optional: "http://user:pass@ip:port" or "socks5://..."
    code_2fa = data.get('verification_code')

    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    session_file = SESSIONS_DIR / f"{username.replace('.', '_').replace('@', '')}.json"
    cl = get_client(proxy)

    # Step 1: Try existing session first
    if session_file.exists():
        try:
            cl.load_settings(str(session_file))
            human_delay(1.5, 4.0)
            cl.get_timeline_feed()  # real check if session is alive
            print(f"[{datetime.now()}] Reusing valid session for @{username}")
            cookies = cl.get_settings().get("cookies", {})
            return jsonify({
                "status": "success",
                "reused_session": True,
                "sessionid": cookies.get("sessionid"),
                "cookies": cookies,
                "username": cl.username,
                "user_id": cl.user_id
            })
        except Exception as e:
            print(f"Session invalid: {e} → will login fresh")

    # Step 2: Fresh login
    try:
        human_delay(3, 8)
        if code_2fa:
            cl.login(username, password, verification_code=code_2fa)
        else:
            cl.login(username, password)

        cl.dump_settings(str(session_file))
        print(f"[{datetime.now()}] New login & session saved for @{username}")

        cookies = cl.get_settings().get("cookies", {})
        return jsonify({
            "status": "success",
            "reused_session": False,
            "sessionid": cookies.get("sessionid"),
            "cookies": cookies,
            "username": cl.username,
            "user_id": cl.user_id
        })

    except Exception as e:
        err = str(e).lower()
        resp = {"status": "error", "message": str(e)}

        if "two-factor" in err or "verification_code" in err:
            resp["needs_2fa"] = True
        if "challenge" in err:
            resp["needs_challenge"] = True

        return jsonify(resp), 401

if __name__ == '__main__':
    print("Starting Instagram Private API Login Server (with proxy & session cache)")
    app.run(debug=True, host='0.0.0.0', port=5000)
