# Writing guide

This file defines what each text field in `graph.json` must say. `graph-format.md` defines the fields and their limits.

## What the reader sees

Every reader sees the title, the graph summary, the chips, the view titles, the default view's labels and summary, and, after starting the walkthrough, each step's heading and body. Node, edge, and message summaries appear only when the reader selects the element. Put everything the reader must know into the visible text, and use element summaries for definitions, identifiers, and detail.

## Title and graph summary

Write the `title` as a short claim with a subject and a verb, such as "Welcome email leaves the request path", not a category such as "Email architecture".

Write the graph `summary` as two or three complete sentences in this order:

1. What the affected part of the system does, or did before the change, in terms the reader already knows.
2. What the change makes it do now, and which component does it.
3. Why the change matters: the problem it removes or the behaviour that a user or operator will notice.

Take the reason from evidence, such as a failing test, a base-version comment or instruction that worked around the problem, or the pull-request description. Saying that the change replaced the old behaviour is not a reason. Without evidence, leave out the third sentence and report the missing motive.

## Walkthrough order

Order the steps so that each depends only on the graph summary and the steps before it:

1. **Orientation.** Include it only when the headline change makes no sense without knowing the existing system. Show that system on the default view, state its current or previous behaviour in the heading, and cite base-revision or unchanged files.
2. **Headline change.** Show the one difference that the rest of the walkthrough explains, usually where the hero edge is.
3. **Mechanism.** Give each stage of the new or changed path one step, in execution order. In a two-level canvas, each focused view begins with a step that states which overview node or edge it expands.
4. **Conditions and failure paths.** When the code on the changed path has a guard, retry, or rejection, give it a step directly after the stage it qualifies, or directly after the headline when it runs before every stage. Say what the system does when the condition holds and why the condition exists.
5. **Consequences.** State what now behaves differently for users, operators, or other components, and what deliberately stays the same when the reader might expect otherwise.
6. **Supporting work.** Name the work that the diagram does not draw, cite its files, and say that it is not drawn.

Use 2 to 7 steps. Use 8 or 9 only when the change needs an orientation step and also has distinct conditions or consequences, and state that reason in your result. Keep consecutive steps on one view when the story allows it, because each view change makes the reader rebuild their picture.

## Walkthrough steps

The reader must understand each step from its heading, body, and the visible labels.

- Write the heading as one claim with a subject and a verb, naming the acting component by its node label.
- Write the body as one to three complete sentences that name the component that acts, the operation, and the object, and state the condition and consequence with words such as "when", "if", "because", and "so that". Put the most important sentence first.
- Introduce at most one new term in each step, including the orientation step, and define it there.
- Use "now" or "no longer" only when the base revision behaved differently, and say what it did.
- Focus only the elements that the heading and body mention.

## Actors and operations

Name the component, person, or service that performs each action. Data, files, documents, labels, and pull requests do not act. Write "The workflow stops when it finds an open pull request", not "An open pull request skips collection". When a person or agent follows a document or runs a tool, draw that person or agent as a node and make it the actor.

Use the verb for the operation that the code performs, such as "reads", "writes", "validates", "retries", or "publishes", instead of "handles", "manages", or "processes".

## One name for each concept

Choose one name for each component, run, result, and state, and use it in every field, referring to a component by its node label. If a label must abbreviate a word, abbreviate it everywhere or nowhere. When the reader needs an identifier, put the human name in the label and introduce the identifier once in the summary, for example "Implemented by `ResultVerifier`." Two names make the reader assume two components.

## Terms

Define each internal name, domain term, and abbreviation at the first place the reader meets it: the summary, the default view's labels, or a step. A label cannot hold a definition, so define a term that first appears in a label in the first step, and repeat the definition in the element's summary. Remove a term that the canvas never explains. State a design property such as "bounded", "trusted", or "idempotent" as the concrete rule, such as "reads at most 50 pull requests", and claim it only when the cited code establishes it.

## Labels

Labels are names, so fragments are correct in labels.

- A node label names the component in the reader's terms, and the subtitle adds the exact identifier or scope. Put a long class, hook, or route name in the subtitle when it fits, otherwise in the summary.
- Give every lane a subtitle that says what runs or lives there.
- In architecture views, draw edges without labels by default and state each relationship in the edge `summary` and in the step that focuses the edge. Give a short verb-phrase label, such as "writes labels", only to a hero edge. Delete any label that the audit reports.
- Start a message label with a verb for a call, such as "build update plan", and name the returned thing for a `return` message.
- Name what a view shows in its title, and state the question it answers in its summary.
- Choose node `kind` deliberately, because every node displays it. Avoid `other` when a listed kind fits.

## Summaries and chips

Write summaries as complete sentences with one purpose each. A node summary states what the component does in the changed path, then adds the identifier, a definition, or the detail that the diagram leaves out. An edge summary states what passes along the relationship, or which side acts and when. A message summary states what the message carries and why it is sent at that point. Give every changed node and every edge a summary, and give a changed message one when its label does not make the operation clear.

Use a statistic chip only for a verified number that describes the effect of the change, such as "Queries per page" with the value "12 to 1". Use the `hero` tone, which highlights the chip, only for that effect, never for a test or file count.

## Prose

Write summaries and step bodies as complete sentences. State behaviour directly, without slogans, rhetorical questions, importance markers such as "crucially", label-and-colon openers such as "The catch:", decorative "not X, but Y" contrasts, or em and en dashes.

## Pre-build check

Run these steps after you write `graph.json` and before the first build. Write the lists down, because they are the check's output.

1. List every term in the title, the graph summary, the default view's labels, and each step that is not a general engineering term. Next to each term, write the step or summary sentence that defines it before or where the reader first meets it. Rewrite until no term lacks a definition.
2. List every component, run, and result with each name that any field uses for it. Rewrite until each has one name.
3. For each summary and step body, write down the subject of each verb. Rewrite every sentence whose subject is data, a file, a document, or a result performing an action.
4. Answer each question with the sentence that answers it: what the system did before, what it does now and which component does it, why the change matters, in what order the path's components pass work, what happens when each guard or rejection on the path fires, and where the rest of the diff went. Rewrite when a question has no sentence. When the evidence cannot answer it, report the open question instead of inventing an answer.
