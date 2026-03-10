from flask import Flask, render_template, request, redirect, session, url_for, flash, Response
import os
import json
import uuid
import urllib.request
import urllib.parse
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Setup Storage Paths
DATA_FILE = "data.json"
UPLOAD_FOLDER = os.path.join('static', 'images')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

# Ensure the upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def load_data():
    if not os.path.exists(DATA_FILE):
        return {"users": {}, "icons": []}
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/register", methods=["GET", "POST"])
def register():
    if "user" in session:
        return redirect(url_for(f"{session['role']}_dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        role_type = request.form.get("role_type", "").strip()
        name = request.form.get("name", "").strip()

        if not username or not password or not role_type or not name:
            flash("എല്ലാ വിവരങ്ങളും നിർബന്ധമാണ്. (All fields are required.)", "error")
            return redirect(url_for("register"))

        data = load_data()
        
        if username in data["users"]:
            flash("ഈ യൂസർനെയിം നിലവിലുണ്ട്. ദയവായി മറ്റൊന്ന് തിരഞ്ഞെടുക്കുക. (Username already exists. Please choose a different one.)", "error")
            return redirect(url_for("register"))

        data["users"][username] = {
            "password": password,
            "role": role_type,
            "name": name
        }
        
        save_data(data)
        flash("രജിസ്ട്രേഷൻ വിജയിച്ചു! നിങ്ങൾക്ക് ഇപ്പോൾ ലോഗിൻ ചെയ്യാം. (Registration successful! You can now sign in.)", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/", methods=["GET", "POST"])
def login():
    if "user" in session:
        return redirect(url_for(f"{session['role']}_dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        login_type = request.form.get("login_type", "").strip()

        data = load_data()
        user = data["users"].get(username)

        if user and user["password"] == password:
            if user["role"] == login_type:
                session["user"] = username
                session["role"] = login_type
                session["name"] = user["name"]
                return redirect(url_for(f"{login_type}_dashboard"))
            else:
                flash(f"അക്കൗണ്ട് നിലവിലുണ്ട്, പക്ഷേ ഒരു {login_type.capitalize()} ആയിട്ടല്ല. (Account exists, but not as a {login_type.capitalize()}.)", "error")
        else:
            flash("തെറ്റായ യൂസർനെയിം അല്ലെങ്കിൽ പാസ്‌വേഡ്. (Invalid username or password.)", "error")

    return render_template("login.html")


@app.route("/user")
def user_dashboard():
    if "user" not in session or session.get("role") != "user":
        flash("ഈ പേജ് ആക്സസ് ചെയ്യാൻ ഒരു ഉപയോക്താവായി ലോഗിൻ ചെയ്യുക. (Please log in as a User to access this page.)", "error")
        return redirect(url_for("login"))
    
    data = load_data()
    return render_template("user_dashboard.html", name=session["name"], icons=data["icons"])


@app.route("/caregiver")
def caregiver_dashboard():
    if "user" not in session or session.get("role") != "caregiver":
        flash("ഈ പേജ് ആക്സസ് ചെയ്യാൻ ഒരു പരിചാരകനായി ലോഗിൻ ചെയ്യുക. (Please log in as a Caregiver to access this page.)", "error")
        return redirect(url_for("login"))
    
    data = load_data()
    return render_template("caregiver_dashboard.html", name=session["name"], icons=data["icons"])


@app.route("/caregiver/add", methods=["POST"])
def add_icon():
    if "user" not in session or session.get("role") != "caregiver":
        return redirect(url_for("login"))
        
    word = request.form.get("word", "").strip()
    category = request.form.get("category", "").strip()
    
    if not word or not category:
        flash("വാക്കും വിഭാഗവും നിർബന്ധമാണ്. (Word and category are required.)", "error")
        return redirect(url_for("caregiver_dashboard"))
        
    data = load_data()
    new_id = str(uuid.uuid4())
    
    # Check if a file was uploaded
    if 'image' in request.files and request.files['image'].filename != '':
        file = request.files['image']
        if file and allowed_file(file.filename):
            filename = secure_filename(f"{new_id}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            
            data["icons"].append({
                "id": new_id,
                "word": word,
                "type": category,
                "is_emoji": False,
                "content": filename
            })
            save_data(data)
            flash(f"'{word}' എന്നതിനായുള്ള ചിത്രം വിജയകരമായി ചേർത്തു. (Successfully added image for '{word}')", "success")
        else:
            flash("അസാധുവായ ഫയൽ തരം. അനുവദനീയമായവ: png, jpg, jpeg, gif. (Invalid file type. Allowed types are png, jpg, jpeg, gif.)", "error")
    else:
        # Fallback to emoji input if they didn't provide a file but provided an emoji string
        emoji_text = request.form.get("emoji_text", "").strip()
        if emoji_text:
            data["icons"].append({
                "id": new_id,
                "word": word,
                "type": category,
                "is_emoji": True,
                "content": emoji_text
            })
            save_data(data)
            flash(f"'{word}' എന്നതിനായുള്ള ഇമോജി വിജയകരമായി ചേർത്തു. (Successfully added emoji for '{word}')", "success")
        else:
            flash("നിങ്ങൾ ഒരു ചിത്രമോ ഇമോജി ചിഹ്നമോ നൽകണം. (You must provide either an image file or an emoji symbol.)", "error")
            
    return redirect(url_for("caregiver_dashboard"))

@app.route("/caregiver/delete/<item_id>", methods=["POST"])
def delete_icon(item_id):
    if "user" not in session or session.get("role") != "caregiver":
        return redirect(url_for("login"))
        
    data = load_data()
    
    # Find the item to potentially delete its image file
    item_to_delete = next((item for item in data["icons"] if str(item.get("id")) == str(item_id)), None)
    
    if item_to_delete:
        if not item_to_delete.get("is_emoji"):
            # Attempt to delete the physical image file
            try:
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item_to_delete["content"]))
            except OSError:
                pass # File might already be gone
                
        # Remove from array and save
        data["icons"] = [item for item in data["icons"] if str(item.get("id")) != str(item_id)]
        save_data(data)
        flash(f"'{item_to_delete['word']}' വിജയകരമായി ഇല്ലാതാക്കി. (Deleted '{item_to_delete['word']}' successfully.)", "success")
        
    return redirect(url_for("caregiver_dashboard"))


@app.route("/logout")
def logout():
    session.clear()
    flash("നിങ്ങൾ വിജയകരമായി ലോഗ് ഔട്ട് ചെയ്തു. (You have been successfully logged out.)", "success")
    return redirect(url_for("login"))


@app.route("/tts")
def tts():
    """Proxy route to fetch TTS audio securely from the backend to bypass browser restrictions."""
    text = request.args.get("text", "").strip()
    if not text:
        return "", 400
    
    # Use tw-ob client for stable audio retrieval
    url = f"https://translate.googleapis.com/translate_tts?ie=UTF-8&q={urllib.parse.quote(text)}&tl=ml&client=tw-ob"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
    
    try:
        with urllib.request.urlopen(req) as response:
            audio_data = response.read()
            return Response(audio_data, mimetype="audio/mpeg")
    except Exception as e:
        print("TTS Error:", e)
        return "Audio Generation Failed", 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)