# Technical writing and comprehension

Write so the intended reader can understand how the system behaves on a first reading. Identify what the reader already knows and what they need to understand, do, or decide. Add words when they make a relationship explicit and save the reader from reconstructing it. Read the entire section from that reader's perspective before editing and again after revising it.

## Grammar and sentence structure

- Write complete sentences in explanatory prose. Replace note-taking shorthand, standalone fragments, and trailing qualifiers with full clauses. Keep conventional fragments in headings, labels, and lists whose lead-in supplies the grammatical context.
- Name the person, tool, or system that acts, then state what it does and what it acts on. Replace vague verbs and objects with the operation the source supports. For example, “The table shows who assigns each status” makes sense if the workflow actually assigns a status.
- Express conditions, causes, consequences, purposes, and timing through grammar. Use words such as “if,” “because,” “so that,” and “until” where they describe the relationship. Use punctuation to support the sentence. Split independent rules, actions, or guarantees into separate sentences or list items when a colon, semicolon, or comma leaves their relationship implicit.
- Define unfamiliar IDs, codes, acronyms, and product names at first use, or remove them if the reader has no use for them. Repeat the noun when a pronoun could refer to more than one component, person, or artifact.
- Spell out relationships that a list of nouns can hide. For example, “The report has one row for each combination of day, step, set of requirements, and model” makes the grouping explicit. Describe the event that changes the result when the reader needs to understand when it happens.

## Tone

Describe system behavior and properties directly. Replace slogans, aphorisms, rhetorical questions, artificial contrasts, and unnecessary metaphors with the rule or observation they express. For example, “No reproduction, no triage” can become “The skill requires a reproduction before it triages a bug.” Use emphasis to help readers locate a requirement, decision, or consequence. Let the logic of the statement determine its length.

## Information architecture

- Organize each section around what the reader is trying to accomplish. Give each paragraph one purpose, such as explaining when a rule applies or what a command produces.
- Separate prerequisites, procedures, optional configuration, and implementation details. Introduce prerequisites before the actions that depend on them. Present actions in execution order and put a condition before the instructions it governs when the reader must choose a branch.
- Match the level of detail to the section. Explain the outcome a command produces in a setup guide. Put integration setup and layout requirements in the section for that integration. Keep implementation details when readers need them to maintain the system or interpret its results.
- Use a directory tree to show file layout, a state diagram to show lifecycle transitions, nested lists or a flowchart to show branches, and a table to compare cases across the same attributes. Use numbered steps when order matters. Introduce each representation with the context readers need to use it. Use the `show-me` skill when available if a focused visual would improve comprehension.

## Editorial review

Identify passages that make readers infer an actor, referent, condition, cause, consequence, purpose, or sequence. For each reported issue, quote the relevant passage, classify the problem, explain what the reader must infer, and give the smallest repair the source supports. Flag any missing information needed for that repair.

Check each revision against the source for technical meaning, guarantees, permission boundaries, and exceptions. Keep constraints beside the actions they qualify, including who must approve an operation and when. If readers need to know what happens on a rerun, state the conditions and effects. For example, “behavior the product already promised” includes behavior defined in a contract, even if it never worked. Changing it to “behavior the product already had” can narrow which bugs qualify for restoration.
