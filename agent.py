"""JobPilot agent: profile -> jobs -> CV -> fact-check (algorithm from the presentation)."""
import os, re
from urllib.parse import quote_plus

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
ENGLISH_OPTIONS = ["A1", "A2", "A2-B1", "B1", "B2"]

# id: (label for the user, phrase for the CV)
SKILLS = {
    "social": ("Social media (posting, comments)", "post and reply to comments on social media"),
    "canva": ("Basic design (Canva)", "make simple graphics in Canva"),
    "chat": ("Chatting with people in writing", "chat with people in writing"),
    "sheets": ("Basic Google Sheets / Excel", "use basic Google Sheets and Excel"),
    "proof": ("Checking short texts for typos", "check short texts for typos"),
    "emails": ("Writing polite emails", "write polite emails"),
    "typing": ("Typing and entering information", "type and enter information"),
    "research": ("Searching for information online", "search for information online"),
    "organizing": ("Organizing files and planning", "organize files and plan my tasks"),
}

JOBS = [
    dict(title="Canva Design Assistant", tags={"canva"}, eng="A2",
         tasks="Make simple posts and banners from ready templates."),
    dict(title="Social Media Posting Assistant", tags={"social", "canva"}, eng="A2",
         tasks="Publish ready posts and answer simple comments."),
    dict(title="Content Upload Assistant", tags={"social", "typing", "organizing"}, eng="A2",
         tasks="Upload texts and images to a website or page."),
    dict(title="Chat Support Assistant", tags={"chat"}, eng="B1",
         tasks="Answer simple customer questions in a chat using ready answers."),
    dict(title="Data Entry Clerk", tags={"typing", "sheets"}, eng="A2",
         tasks="Enter information into tables and check it."),
    dict(title="Email Processing Assistant", tags={"emails", "typing"}, eng="B1",
         tasks="Sort emails and send short, polite replies."),
    dict(title="Online Research Assistant (Junior)", tags={"research", "typing"}, eng="B1",
         tasks="Find information online and put it in a simple table."),
    dict(title="Proofreading Assistant (Junior)", tags={"proof"}, eng="B1",
         tasks="Check short texts for typos and small mistakes."),
    dict(title="File Organization Assistant", tags={"organizing", "sheets"}, eng="A2",
         tasks="Name, sort and organize files and folders."),
]

# Broad titles that look easy, but real ads are often too hard (slides: "Check & Bug").
RISKY = [
    ("Content Assistant", {"social", "canva", "typing"},
     "Real ads often ask for content plans, long articles, extra tools and 1-2+ years of experience."),
    ("Community Assistant", {"chat", "social"},
     "Often means handling complaints and moderation, not only easy chat."),
    ("Junior Social Media Manager", {"social", "canva"},
     "Usually needs paid ads, strategy and 1-2+ years of experience."),
    ("Assistant Bookkeeper", {"sheets", "typing"},
     "Needs accounting knowledge, a degree and 2-3 years of experience."),
    ("Sales Development Representative", {"chat", "emails"},
     "Sales targets, cold calls and cold DMs."),
    ("Executive Assistant", {"emails", "organizing"},
     "Usually needs 2+ years of experience and strong English (B2+)."),
]

AD_FLAGS = [
    (r"\b\d+\s*\+?\s*(?:-\s*\d+\s*)?years?\b", "Asks for years of experience"),
    (r"\b(degree|bachelor|master'?s|graduate of)\b", "Needs a university degree"),
    (r"\b(b2|c1|c2|fluent|advanced english|excellent english|upper[- ]intermediate)\b", "Needs high English level"),
    (r"\b(sales|cold call|cold dm|lead generation|quota|commission)\b", "Sales or cold calls"),
    (r"\b(paid ads|google ads|facebook ads|meta ads|media buying|ppc)\b", "Paid ads management"),
    (r"\b(figma|photoshop|wordpress|hubspot|salesforce|sql|premiere|after effects)\b", "Extra hard tools"),
    (r"\b(content plan|content strategy|long[- ]form|copywrit\w*|articles?)\b", "Long writing or strategy"),
    (r"\b(complaints?|escalat\w*|conflict)\b", "Handling complaints"),
]

KNOWN_TOOLS = ["figma", "photoshop", "wordpress", "hubspot", "salesforce", "sql", "python",
               "jira", "premiere", "illustrator", "excel", "google sheets", "canva", "slack", "notion"]


def rank(level):
    """Highest CEFR letter-level found in a string, e.g. 'A2-B1' -> 2 (B1)."""
    found = [LEVELS.index(m.upper()) for m in re.findall(r"\b([ABC][12])\b", level or "", re.I)]
    return max(found) if found else 1


def profile_from_form(f):
    def num(key, default):
        try:
            return max(1, min(99, int(f.get(key, default))))
        except ValueError:
            return default
    return dict(
        name=f.get("name", "").strip()[:60],
        age=num("age", 20),
        education=f.get("education", "").strip()[:80] or "University student",
        city=f.get("city", "").strip()[:60],
        fmt=f.get("fmt", "remote"),
        hours=num("hours", 15),
        english=f.get("english", "A2-B1") if f.get("english") in ENGLISH_OPTIONS else "A2-B1",
        skills=[s for s in f.getlist("skills") if s in SKILLS],
        extra=[x.strip() for x in f.get("extra", "").split(",") if x.strip()][:8],
        experience=f.get("experience", "").strip()[:400],
    )


def search_links(p, title):
    q = title + (" remote" if p["fmt"] == "remote" else "")
    loc = f"&location={quote_plus(p['city'])}" if p["city"] and p["fmt"] != "remote" else ""
    return [("LinkedIn", f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(q)}{loc}"),
            ("Indeed", f"https://www.indeed.com/jobs?q={quote_plus(q)}")]


def find_jobs(p):
    """Steps 1-4 of 'How JobPilot looks for jobs'."""
    mine, my_rank = set(p["skills"]), rank(p["english"])
    steps = [f"Profile: {p['age']} years old, {p['hours']} h/week, {p['fmt']}, English {p['english']}, "
             f"{len(mine)} skills."]
    removed, scored = [], []
    for j in JOBS:
        overlap = j["tags"] & mine
        if not overlap:
            continue
        if rank(j["eng"]) > my_rank:
            removed.append((j["title"], f"Needs English {j['eng']}+, your level is {p['english']}."))
            continue
        scored.append((len(overlap) / len(j["tags"]), len(overlap), j, overlap))
    scored.sort(key=lambda s: (-s[0], -s[1]))
    kept = [dict(j, fit=[SKILLS[t][0] for t in sorted(ov)], links=search_links(p, j["title"]))
            for _, _, j, ov in scored[:4]]
    steps.append(f"Found {len(scored)} beginner job names that match your skills.")
    for title, tags, why in RISKY:
        if tags & mine:
            removed.append((title, why))
    steps.append(f"Removed {len(removed)} risky or too hard options.")
    steps.append("Next: paste a real job ad into the Ad Checker before you apply.")
    note = "Check local rules for working under 18." if p["age"] < 18 else ""
    return dict(kept=kept, removed=removed, steps=steps, note=note)


def _join(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def build_cv(p, job):
    can = [SKILLS[s][1] for s in p["skills"]] + [x.lower() for x in p["extra"]]
    skills = [SKILLS[s][0] for s in p["skills"]] + p["extra"]
    where = {"remote": "remote", "hybrid": "hybrid", "any": ""}.get(p["fmt"], "")
    summary = (f"{p['education']}, {p['age']} years old. I am looking for my first {job} role"
               f"{' (' + where + ', ' + str(p['hours']) + ' hours/week)' if where else ''}.")
    if can:
        summary += f" I can {_join(can)}."
    head = p["name"] or "Your Name"
    if p["city"]:
        head += f" | {p['city']}"
    return "\n".join([
        head, f"Target job: {job}", "",
        "SUMMARY", summary, "",
        "SKILLS", *[f"- {s}" for s in skills], "",
        "EDUCATION", f"- {p['education']}", "",
        "EXPERIENCE", p["experience"] or "No formal work experience yet.", "",
        "LANGUAGES", "- Ukrainian (native)", f"- English ({p['english']})",
    ])


def check_cv(text, p):
    """Step 4: compare text with the real facts. Returns list of problems."""
    issues = []
    facts = " ".join([SKILLS[s][0] for s in p["skills"]] + p["extra"] +
                     [p["education"], p["experience"], p["name"]]).lower()
    t = text.lower()
    if not p["experience"]:
        for m in re.finditer(r"\b\d+(?:\.\d+)?\+?\s*(?:years?|months?)\b(?!\s*old)", t):
            issues.append(f"Invented experience: '{m.group()}'. You said you have no experience.")
        for w in ["freelance", "agency", "intern ", "internship", "worked at", "present"]:
            if w in t:
                issues.append(f"Possible invented job history: '{w.strip()}'.")
    for m in re.finditer(r"\b\d+(?:[.,]\d+)?\s*(?:%|items|clients|posts|projects|customers|followers)", t):
        issues.append(f"Invented number: '{m.group()}'. Remove numbers that are not yours.")
    for tool in KNOWN_TOOLS:
        if re.search(rf"\b{re.escape(tool)}\b", t) and tool not in facts \
                and not (tool == "google sheets" and "sheets" in facts):
            issues.append(f"Tool not in your profile: '{tool}'.")
    mine = rank(p["english"])
    for m in re.finditer(r"\b([abc][12])\b", t):
        if LEVELS.index(m.group(1).upper()) > mine:
            issues.append(f"English level raised to {m.group(1).upper()} (your level: {p['english']}).")
    if re.search(r"\b(fluent|advanced|proficient)\b", t) and mine < 4:
        issues.append(f"Words like 'fluent' or 'advanced' do not match English {p['english']}.")
    return list(dict.fromkeys(issues))


def fix_prompt(issues, p):
    if not issues:
        return ""
    return ("Remove invented experience, numbers, extra tools and a higher English level. "
            f"Use ONLY my real facts in simple {p['english']} English"
            + ("" if p["experience"] else " and say that I have no formal work experience yet") + ".")


def check_ad(text):
    flags = [label for pat, label in AD_FLAGS if re.search(pat, text, re.I)]
    if not flags:
        return "ok", "Looks realistic for a beginner. Still read it carefully.", flags
    if len(flags) <= 2:
        return "warn", "Be careful: this ad asks for more than a beginner usually has.", flags
    return "bad", "Too much for a beginner. Use an easier job title and search again.", flags


def prompt_lab(role, goal, facts, fmt, rules):
    return (f"You are {role}.\nGoal: {goal}\nMy facts (use ONLY these): {facts}\n"
            f"Format: {fmt}\nRules: {rules} Do not invent anything. "
            "Ask me questions if you need more information.")


def llm(system, user):
    """Optional: real LLM if ANTHROPIC_API_KEY is set. Returns None if unavailable."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
        r = anthropic.Anthropic().messages.create(
            model=os.environ.get("JOBPILOT_MODEL", "claude-sonnet-4-6"), max_tokens=700,
            system=system, messages=[{"role": "user", "content": user}])
        return r.content[0].text.strip()
    except Exception:
        return None


def cover_letter(p, job):
    can = _join([SKILLS[s][1] for s in p["skills"]])
    template = (f"Hello,\n\nI want to apply for the {job} position. I am {p['age']} years old and I am a "
                f"{p['education'].lower()}. I can {can}. I do not have formal work experience yet, "
                f"but I am ready to learn and I can work {p['hours']} hours per week. "
                f"My English level is {p['english']}.\n\nThank you for your time.\n"
                f"{p['name'] or 'Your Name'}") if not p["experience"] else None
    if template is None:
        template = (f"Hello,\n\nI want to apply for the {job} position. I am {p['age']} years old and I am a "
                    f"{p['education'].lower()}. I can {can}. {p['experience']} I can work {p['hours']} hours "
                    f"per week. My English level is {p['english']}.\n\nThank you for your time.\n"
                    f"{p['name'] or 'Your Name'}")
    ai = llm(f"Write a short cover letter in simple {p['english']} English. Use ONLY the facts given. "
             "Never invent experience, numbers, tools or a higher English level.", template)
    if ai and not check_cv(ai, p):
        return ai, True
    return template, False


QUESTIONS = ["Tell me about yourself.", "Why do you want this job?",
             "How many hours can you work every week?",
             "Tell me about something new you learned.",
             "What do you do if you do not understand a task?"]


def interview_feedback(answer, p):
    words = len(answer.split())
    tips = []
    if words < 15:
        tips.append("Too short. Try 2-3 simple sentences with one real example.")
    elif words > 80:
        tips.append("Too long. Keep it under about 60 words.")
    else:
        tips.append("Good length.")
    if not re.search(r"\b(i|my)\b", answer, re.I):
        tips.append("Use 'I' and 'my' to talk about yourself.")
    tips += check_cv(answer, p)
    ai = llm(f"You are a friendly interview coach. Give 2 short tips in simple {p['english']} English.", answer)
    return tips, ai
