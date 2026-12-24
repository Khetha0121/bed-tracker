"""Ask two models the same questions without the data. Needs ANTHROPIC_API_KEY."""
import anthropic

MODELS = ["claude-sonnet-5-6", "claude-haiku-5-5"]
QUESTIONS = [
    "How many purpose-built student beds does Southampton have? Give a number, date and source.",
    "Which student accommodation in Southampton is under construction and not yet open?",
    "What is Southampton's shortfall of student beds, and how is it defined?",
]
client = anthropic.Anthropic()
with open("eval_answers.md", "w") as f:
    for q in QUESTIONS:
        f.write(f"## {q}\n\n")
        for m in MODELS:
            r = client.messages.create(model=m, max_tokens=2000, messages=[{"role": "user", "content": q}])
            text = "".join(b.text for b in r.content if b.type == "text")
            f.write(f"### {m}\n\n{text}\n\nMy marking: \n\n")
