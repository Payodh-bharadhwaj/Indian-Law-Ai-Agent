from flask import Flask, request, jsonify, render_template, redirect, url_for, flash
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user,
)
import json
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss
import traceback
import re

app = Flask(__name__)
app.config["SECRET_KEY"] = "Payodh_Even_More_Secure_Key_v5"

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

users = {
    "Payodh": {"password": "Payodh123", "name": "Payodh"},
    "admin": {"password": "Admin", "name": "Admin"},
}

user_search_history = {}
lawyers_data = []


class User(UserMixin):
    def __init__(self, id, name):
        self.id = id
        self.name = name


@login_manager.user_loader
def load_user(user_id):
    if user_id in users:
        return User(user_id, users[user_id]["name"])
    return None


MODEL_NAME = "all-MiniLM-L6-v2"
sections_data = []
section_embeddings = None
faiss_index = None
embedding_model = None


def load_lawyer_data():
    global lawyers_data
    try:
        with open("lawyers_data.json", "r", encoding="utf-8") as f:
            lawyers_data = json.load(f)
        print(f"Successfully loaded {len(lawyers_data)} lawyer profiles.")
    except FileNotFoundError:
        print("WARNING: lawyers_data.json not found.")
        lawyers_data = []
    except json.JSONDecodeError as e:
        print(f"ERROR: Could not decode lawyers_data.json. Error: {e}")
        lawyers_data = []


def load_data_and_build_index():
    global sections_data, section_embeddings, faiss_index, embedding_model
    print("Loading legal sections data...")
    try:
        with open("sample_ipc_sections.json", "r", encoding="utf-8") as f:
            sections_data = json.load(f)
    except FileNotFoundError:
        print("CRITICAL ERROR: sample_ipc_sections.json not found.")
        sections_data = []
        return
    except json.JSONDecodeError as e:
        print(f"CRITICAL ERROR: Could not decode sample_ipc_sections.json. Error: {e}")
        sections_data = []
        return

    if not sections_data:
        print("No sections loaded. Search will be impacted.")
        return

    section_texts_for_embedding = []
    for section in sections_data:
        title = section.get("section_title", "")
        text = section.get("section_text", "")
        act = section.get("act_name", "")
        num = section.get("section_number", "")

        combined_text_parts = []
        if title:
            combined_text_parts.append(title)
        if act:
            combined_text_parts.append(act)
        if num:
            combined_text_parts.append(f"Section {num}")
        if text:
            combined_text_parts.append(text)

        combined_text = ". ".join(
            filter(None, combined_text_parts)
        )  # Join non-empty parts with ". "
        combined_text = re.sub(r"\s{2,}", " ", combined_text).strip()  # Clean spaces

        if combined_text:
            section_texts_for_embedding.append(combined_text)
        else:
            # Fallback for completely empty sections to avoid error, though unlikely with good data
            section_texts_for_embedding.append("empty legal section data")
            print(f"Warning: Section resulted in empty combined_text: {section}")

    if not section_texts_for_embedding:
        print("No valid text data extracted from sections for embedding.")
        return

    print(f"Loading sentence transformer model: {MODEL_NAME}...")
    try:
        embedding_model = SentenceTransformer(MODEL_NAME)
    except Exception as e:
        print(f"CRITICAL ERROR: Could not load SentenceTransformer model. Error: {e}")
        return

    print("Generating embeddings for sections...")
    try:
        section_embeddings = embedding_model.encode(
            section_texts_for_embedding, convert_to_numpy=True, show_progress_bar=True
        )
        if (
            section_embeddings.ndim == 1
        ):  # Handle case of single section resulting in 1D array
            section_embeddings = np.atleast_2d(section_embeddings)

        if section_embeddings.size == 0:
            print("CRITICAL ERROR: Generated embeddings are empty.")
            return
        faiss.normalize_L2(section_embeddings)
    except Exception as e:
        print(f"CRITICAL ERROR: Could not generate embeddings. Error: {e}")
        return

    print("Building FAISS index...")
    try:
        embedding_dimension = section_embeddings.shape[1]
        faiss_index = faiss.IndexFlatIP(embedding_dimension)
        faiss_index.add(section_embeddings)
    except Exception as e:
        print(f"CRITICAL ERROR: Could not build FAISS index. Error: {e}")
        return
    print(
        f"Successfully loaded {len(sections_data)} sections. FAISS index built with {faiss_index.ntotal} vectors."
    )
    print("Initialization complete.")


@app.route("/login", methods=["GET", "POST"])
def login_route():  # Renamed to avoid conflict with login_user
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        if username in users and users[username]["password"] == password:
            user_obj = User(username, users[username]["name"])
            login_user(user_obj)  # Flask-Login's login_user
            flash("Logged in successfully!", "success")
            next_page = request.args.get("next")
            return redirect(next_page or url_for("home"))
        else:
            flash("Invalid username or password.", "danger")
    return render_template("login.html")


# Update login_manager.login_view if you renamed the route function
login_manager.login_view = "login_route"


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]

        if not username or not password or not confirm_password:
            flash("All fields are required.", "danger")
        elif not re.match("^[A-Za-z0-9_]{3,20}$", username):
            flash(
                "Username must be 3-20 characters: letters, numbers, underscores.",
                "danger",
            )
        elif password != confirm_password:
            flash("Passwords do not match.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
        elif username in users:
            flash("Username already exists. Please choose a different one.", "danger")
        else:
            users[username] = {"password": password, "name": username}
            flash("Account created successfully! Please login.", "success")
            return redirect(url_for("login_route"))  # Use the new route name

    return render_template("signup.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login_route"))  # Use the new route name


@app.route("/")
@login_required
def home():
    history = []
    user_id_str = str(current_user.id)
    if (
        user_id_str in user_search_history
    ):  # No need to check is_authenticated again here due to @login_required
        history = user_search_history[user_id_str]
    return render_template("index.html", lawyers=lawyers_data, search_history=history)


@app.route("/api/find-sections", methods=["POST"])
@login_required
def api_find_sections():
    if not faiss_index or embedding_model is None or not sections_data:
        return (
            jsonify(
                {"error": "Server not ready: Search components missing.", "results": []}
            ),
            503,
        )

    data = request.get_json()
    if not data or "prompt" not in data or not data["prompt"].strip():
        return (
            jsonify({"error": "Prompt not provided or is empty.", "results": []}),
            400,
        )

    prompt = data["prompt"].strip()
    top_k = data.get("top_k", 5)

    user_id_str = str(current_user.id)
    if user_id_str not in user_search_history:
        user_search_history[user_id_str] = []
    if prompt not in user_search_history[user_id_str]:
        user_search_history[user_id_str].insert(0, prompt)
    elif user_search_history[user_id_str][0] != prompt:
        try:
            user_search_history[user_id_str].remove(prompt)
        except ValueError:
            pass
        user_search_history[user_id_str].insert(0, prompt)
    user_search_history[user_id_str] = user_search_history[user_id_str][:10]

    try:
        query_embedding = embedding_model.encode([prompt], convert_to_numpy=True)
        if query_embedding.size == 0:
            return (
                jsonify(
                    {
                        "error": "Could not generate embedding for the prompt.",
                        "results": [],
                    }
                ),
                500,
            )

        faiss.normalize_L2(query_embedding)
        distances, indices = faiss_index.search(query_embedding, top_k)

        results = []
        if indices.size > 0 and len(indices[0]) > 0:  # Ensure indices[0] is not empty
            for i in range(len(indices[0])):
                idx = indices[0][i]
                if idx != -1 and idx < len(sections_data):
                    original_section = sections_data[idx]
                    results.append(
                        {
                            "act": original_section.get("act_name"),
                            "section_number": original_section.get("section_number"),
                            "section_title": original_section.get("section_title"),
                            "section_text_preview": (
                                original_section.get("section_text", "")[:300] + "..."
                                if original_section.get("section_text")
                                else None
                            ),
                            "similarity_score": (
                                float(distances[0][i])
                                if distances.ndim > 1 and distances[0][i] is not None
                                else (
                                    float(distances[i])
                                    if distances.ndim == 1 and distances[i] is not None
                                    else None
                                )
                            ),  # Handle 1D/2D distances
                        }
                    )
        results.sort(
            key=lambda x: (x["similarity_score"] is not None, x["similarity_score"]),
            reverse=True,
        )
        return jsonify({"results": results, "error": None})
    except Exception as e:
        tb_str = traceback.format_exc()
        print(f"API CRITICAL ERROR: {str(e)}\nTRACEBACK:\n{tb_str}")
        return (
            jsonify(
                {
                    "error": "An unexpected error occurred on the server during search.",
                    "results": [],
                }
            ),
            500,
        )


if __name__ == "__main__":
    load_lawyer_data()
    load_data_and_build_index()

    print("Starting Flask application...")
    if not sections_data or not faiss_index or not embedding_model:
        print(
            "WARNING: Core search components (sections, index, or model) might be missing or empty. Search functionality will be affected."
        )
    if not lawyers_data:
        print("WARNING: No lawyer profiles were loaded.")
    app.run(debug=True, host="0.0.0.0", port=5000)
