git --versionimport os, secrets
from flask import Flask, render_template, request, session, redirect, url_for
import agent

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(16)


def profile():
    return session.get("profile")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/agent", methods=["GET", "POST"])
def agent_form():
    if request.method == "POST":
        session["profile"] = agent.profile_from_form(request.form)
        return redirect(url_for("jobs"))
    return render_template("agent.html", skills=agent.SKILLS, levels=agent.ENGLISH_OPTIONS, p=profile() or {})


@app.route("/jobs")
def jobs():
    p = profile()
    return render_template("jobs.html", p=p, r=agent.find_jobs(p)) if p else redirect(url_for("agent_form"))


@app.route("/cv", methods=["GET", "POST"])
def cv():
    p = profile()
    if not p:
        return redirect(url_for("agent_form"))
    job = request.values.get("job") or "Data Entry Clerk"
    issues = fix = None
    if request.method == "POST":
        text = request.form["cv_text"]
        issues = agent.check_cv(text, p)
        fix = agent.fix_prompt(issues, p)
    else:
        text = agent.build_cv(p, job)
    letter, by_ai = agent.cover_letter(p, job)
    return render_template("cv.html", p=p, job=job, text=text, issues=issues, fix=fix, letter=letter, by_ai=by_ai)


@app.route("/ad-check", methods=["GET", "POST"])
def ad_check():
    res = None
    text = request.form.get("ad", "")
    if request.method == "POST" and text.strip():
        res = agent.check_ad(text)
    return render_template("ad_check.html", res=res, text=text)


@app.route("/prompts", methods=["GET", "POST"])
def prompts():
    f = request.form
    out = None
    if request.method == "POST":
        out = agent.prompt_lab(f.get("role", ""), f.get("goal", ""), f.get("facts", ""),
                               f.get("fmt", ""), f.get("rules", ""))
    return render_template("prompts.html", out=out, f=f)


@app.route("/interview", methods=["GET", "POST"])
def interview():
    p = profile()
    if not p:
        return redirect(url_for("agent_form"))
    q = request.values.get("q", agent.QUESTIONS[0])
    answer, tips, ai = request.form.get("answer", ""), None, None
    if request.method == "POST" and answer.strip():
        tips, ai = agent.interview_feedback(answer, p)
    return render_template("interview.html", questions=agent.QUESTIONS, q=q, answer=answer, tips=tips, ai=ai)


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
