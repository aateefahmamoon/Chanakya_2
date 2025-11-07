# app.py
from flask import Flask, render_template_string, request, redirect, url_for, session, jsonify
import sqlite3
import requests
import html
import google.generativeai as genai
from langdetect import detect  # 👈 NEW import for language detection

app = Flask(__name__)
app.secret_key = "chanakya_secret"

# ==== SET YOUR GEMINI API KEY HERE ====
# Replace safely
genai.configure(api_key="YOUR_GEMINI_API_KEY_HERE")

# ---- language setup ----
LANG_LABELS = {
    "en": "English", "hi": "हिन्दी", "te": "తెలుగు", "bn": "বাংলা", "mr": "मराठी"
}

# ---- translate helper (Google endpoint) ----
_cache = {}


def gtranslate(text, target="en"):
    key = (text, target)
    if key in _cache:
        return _cache[key]
    if target == "en":
        _cache[key] = text
        return text
    try:
        r = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "auto",
                    "tl": target, "dt": "t", "q": text},
            timeout=6)
        result = r.json()[0][0][0]
    except Exception:
        result = text
    _cache[key] = result
    return result


# ---- CSS ----
STYLE = """
<style>
body{
  font-family:'Segoe UI',sans-serif;background:linear-gradient(135deg,#e3fdf5,#ffe6fa);
  margin:0;padding:0;display:flex;flex-direction:column;align-items:center;min-height:100vh;
}
.header{text-align:center;margin-top:30px;}
h1{color:#128c7e;font-size:2.4em;margin-bottom:4px;}
.subtitle{color:#555;font-size:1em;margin-top:0;}
.lang-bar{text-align:center;margin:20px;}
.lang-btn{
  background:#fff;border:2px solid #128c7e;color:#128c7e;border-radius:20px;
  padding:6px 14px;margin:3px;font-weight:600;cursor:pointer;transition:all .2s ease;
}
.lang-btn:hover{background:#128c7e;color:white;}
.card{
  background:white;padding:25px 40px;border-radius:16px;
  box-shadow:0 6px 18px rgba(0,0,0,0.1);width:360px;text-align:center;margin-top:20px;
}
input,select{
  width:100%;padding:10px;margin:8px 0;border:1px solid #ccc;border-radius:8px;font-size:14px;
}
button{
  background:#128c7e;color:white;border:none;padding:10px 15px;border-radius:8px;
  font-size:15px;cursor:pointer;transition:0.3s;
}
button:hover{background:#0f7a6e;}
.grid{
  display:flex;flex-wrap:wrap;justify-content:center;gap:20px;margin:40px auto;max-width:1000px;
}
.cat-card{
  background:white;border-radius:14px;padding:25px;width:200px;height:120px;
  box-shadow:0 6px 18px rgba(0,0,0,0.08);display:flex;align-items:center;justify-content:center;
  font-weight:600;color:#128c7e;transition:all .3s;cursor:pointer;font-size:1.1em;text-align:center;
}
.cat-card:hover{transform:translateY(-4px) scale(1.03);background:#eafff8;}
.scheme{
  background:white;margin:15px;padding:18px;border-radius:12px;
  box-shadow:0 4px 12px rgba(0,0,0,0.06);width:80%;max-width:800px;
}
.scheme h3{color:#128c7e;margin-bottom:6px;}
.chatbot-btn{
  position:fixed;bottom:25px;right:25px;background:#128c7e;color:white;
  border:none;border-radius:50%;width:60px;height:60px;font-size:28px;
  cursor:pointer;box-shadow:0 4px 10px rgba(0,0,0,0.3);z-index:999;
}
.chat-window{
  position:fixed;bottom:100px;right:25px;width:350px;max-height:500px;
  background:white;border-radius:12px;box-shadow:0 4px 14px rgba(0,0,0,0.2);
  display:none;flex-direction:column;overflow:hidden;z-index:999;
}
.chat-header{
  background:#128c7e;color:white;padding:10px;text-align:center;font-weight:600;
}
.chat-body{
  flex:1;padding:10px;overflow-y:auto;font-size:14px;background:#f8fffd;
}
.chat-msg{
  margin:8px 0;padding:8px;border-radius:8px;max-width:85%;
}
.chat-msg.user{background:#e6fff9;align-self:flex-end;}
.chat-msg.bot{background:#f1f6f5;align-self:flex-start;}
.chat-input{
  display:flex;border-top:1px solid #eee;padding:8px;
}
.chat-input input{
  flex:1;padding:8px;border:1px solid #ddd;border-radius:8px;margin-right:8px;
}
.chat-input button{
  background:#128c7e;color:white;border:none;padding:8px 12px;border-radius:8px;cursor:pointer;
}
</style>
"""

# ---- DB Helpers ----


def get_categories():
    conn = sqlite3.connect("chanakya.db")
    cur = conn.cursor()
    cur.execute(
        "SELECT DISTINCT schemeCategory FROM schemes WHERE schemeCategory!='' AND schemeCategory IS NOT NULL")
    cats = [r[0] for r in cur.fetchall()]
    conn.close()
    return cats


def search_schemes(keyword, limit=5):
    conn = sqlite3.connect("chanakya.db")
    cur = conn.cursor()
    q = f"%{keyword.lower()}%"
    cur.execute("""SELECT scheme_name, benefits, eligibility 
                   FROM schemes 
                   WHERE lower(scheme_name) LIKE ? OR lower(benefits) LIKE ? 
                   OR lower(eligibility) LIKE ? 
                   LIMIT ?""", (q, q, q, limit))
    rows = cur.fetchall()
    conn.close()
    return rows


# ---- Routes ----
@app.route("/", methods=["GET", "POST"])
def login():
    lang = request.args.get("lang", "en")
    if request.method == "POST":
        session["profile"] = {
            "name": request.form["name"],
            "caste": request.form["caste"],
            "age": request.form["age"],
            "gender": request.form["gender"],
            "location": request.form["location"]
        }
        return redirect(url_for("categories", lang=lang))

    def trans(t): return gtranslate(t, lang)
    html_content = f"""{STYLE}
    <div class='header'>
      <h1>{trans("CHANAKYA")}</h1>
      <p class='subtitle'>{trans("Your AI Companion for Government Schemes")}</p>
      <div class='lang-bar'>
        {''.join([f"<a href='/?lang={l}'><button class='lang-btn'>{lbl}</button></a>" for l, lbl in LANG_LABELS.items()])}
      </div>
    </div>
    <div class='card'>
      <form method='post'>
        <input name='name' placeholder='{trans("Full Name")}' required>
        <input name='caste' placeholder='{trans("Caste")}' required>
        <input name='age' placeholder='{trans("Age")}' required>
        <select name='gender'>
          <option>{trans("Gender")}</option>
          <option>{trans("Male")}</option>
          <option>{trans("Female")}</option>
        </select>
        <input name='location' placeholder='{trans("Location")}' required>
        <button type='submit'>{trans("Submit")}</button>
      </form>
    </div>
    """ + CHAT_WIDGET()
    return html_content


@app.route("/categories")
def categories():
    lang = request.args.get("lang", "en")
    cats = get_categories()
    def trans(t): return gtranslate(t, lang)
    cards = "".join(
        [f"<a href='/schemes?cat={c}&lang={lang}' style='text-decoration:none;'><div class='cat-card'>{html.escape(gtranslate(c, lang))}</div></a>" for c in cats])
    html_content = f"""{STYLE}
    <div class='header'>
      <h1>{trans("Choose a Category")}</h1>
      <div class='lang-bar'>
        {''.join([f"<a href='/categories?lang={l}'><button class='lang-btn'>{lbl}</button></a>" for l, lbl in LANG_LABELS.items()])}
      </div>
    </div>
    <div class='grid'>{cards}</div>""" + CHAT_WIDGET()
    return html_content


@app.route("/schemes")
def schemes():
    cat = request.args.get("cat")
    lang = request.args.get("lang", "en")
    profile = session.get("profile", {})
    def trans(t): return gtranslate(t, lang)
    rows = search_schemes(cat, 10)
    cards = "".join(
        [f"<div class='scheme'><h3>{r[0]}</h3><p><b>{trans('Benefits')}:</b> {r[1]}</p><p><b>{trans('Eligibility')}:</b> {r[2]}</p></div>" for r in rows])
    return f"""{STYLE}
    <div class='header'>
      <h1>{cat} {trans("Schemes")}</h1>
    </div>
    <div>{cards}</div>
    """ + CHAT_WIDGET()


# ---- Chat Route ----
@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_query = data.get("message", "").strip()

    try:
        user_lang = detect(user_query)
    except Exception:
        user_lang = "en"

    matches = search_schemes(user_query)
    context = "\n".join(
        [f"{m[0]} - Benefits: {m[1]}, Eligibility: {m[2]}" for m in matches]
    ) or "No matching schemes found in the database."

    try:
        model = genai.GenerativeModel("gemini-1.5-flash")

        prompt = f"""
You are Chanakya, an assistant that helps Indian citizens understand government welfare schemes.

Use the following scheme information to answer clearly, simply, and in the same language as the user's question.

The user has asked their question in **{user_lang}**, so respond only in **{user_lang}**, using natural expressions in that language. Do not switch languages mid-answer.

Context:
{context}

Question:
{user_query}

Answer:
"""

        response = model.generate_content(prompt)
        reply = response.text.strip(
        ) if response.text else "I couldn’t find information on that right now."

    except Exception as e:
        if matches:
            reply = "I couldn’t connect to the AI service, but here are some related schemes:\n\n" + "\n".join(
                [f"• {m[0]} — Benefits: {m[1][:100]}..." for m in matches[:3]]
            )
        else:
            reply = f"Sorry, I couldn’t reach Gemini API right now. ({e})"

    return jsonify({"reply": reply})


# ---- Chatbot UI ----
def CHAT_WIDGET():
    return """
    <button class='chatbot-btn' onclick='toggleChat()'>💬</button>
    <div class='chat-window' id='chatWin'>
      <div class='chat-header'>Chanakya Bot</div>
      <div class='chat-body' id='chatBody'></div>
      <div class='chat-input'>
        <input type='text' id='chatInput' placeholder='Ask me about schemes...'>
        <button onclick='sendMsg()'>Send</button>
      </div>
    </div>
    <script>
    function toggleChat(){
      const w=document.getElementById('chatWin');
      w.style.display=w.style.display==='flex'?'none':'flex';
    }
    async function sendMsg(){
      const inp=document.getElementById('chatInput');
      const body=document.getElementById('chatBody');
      const msg=inp.value.trim();
      if(!msg)return;
      const userDiv=document.createElement('div');
      userDiv.className='chat-msg user';
      userDiv.textContent=msg;
      body.appendChild(userDiv);
      inp.value='';
      body.scrollTop=body.scrollHeight;
      const botDiv=document.createElement('div');
      botDiv.className='chat-msg bot';
      botDiv.textContent='Chanakya is thinking...';
      body.appendChild(botDiv);
      const res=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:msg})});
      const data=await res.json();
      botDiv.textContent=data.reply;
      body.scrollTop=body.scrollHeight;
    }
    </script>
    """


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8501, debug=True)
