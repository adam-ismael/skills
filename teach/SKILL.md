---
name: teach
description: Teach the user the problem, solution, and reusable lessons behind a piece of work, with optional restatements, quizzes, and a running concept checklist. Use after substantial work that adds a feature, changes observable behavior, resolves tricky business logic or edge cases, introduces an important design decision, or uncovers a reusable insight, and whenever the user asks to learn, understand, be quizzed, or receive an ELI5, ELI14, or ELII explanation. Do not use for routine exploration, simple edits, or debugging handoffs.
---

# Teach

Teach the parts of the work that the user needs to understand, while keeping the work itself moving. Require demonstrated comprehension before continuing only when the user asks for an interactive teaching session or a comprehension gate.

## What to cover

- Cover the problem, why it existed, and its important branches.
- Cover the solution, why it fits, its design decisions, and its edge cases.
- Cover the broader context, impact, and reusable lessons.
- Use code examples or the debugger when they improve understanding.

## How to run it

- Teach incrementally during long work. Confirm understanding at natural milestones instead of after every step.
- For a long teaching session, keep a running Markdown checklist of the important concepts.
- Ask the user to restate their understanding when that helps reveal gaps. Skip restatements for routine tasks.
- Use an open-ended or multiple-choice quiz only when it adds real value, usually after the work.
- Keep quiz answers hidden until the user responds, and vary the position of the correct multiple-choice answer.
