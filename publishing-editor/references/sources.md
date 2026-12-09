# Sources and adaptation decisions

Stop Slop by Hardik Pandya: https://github.com/hardikpandya/stop-slop
Pinned commit: 8da1f030185bdfe8471220585162991eaeb970e9
Consulted SKILL.md and references/phrases.md, structures.md, examples.md. MIT notice: [../licenses/stop-slop-MIT.txt](../licenses/stop-slop-MIT.txt).

Humanizer by Siqi Chen: https://github.com/blader/humanizer
Pinned commit: 0ef9fe5bc3572734fd3ae6c448fe00a30cd5dcf0
Consulted SKILL.md (version 3.1.0). MIT notice: [../licenses/humanizer-MIT.txt](../licenses/humanizer-MIT.txt).

A second adaptation pass compared the locally installed copies (Humanizer 2.9.1 and the Stop Slop reference files) with surface-checks.md and added the patterns that the first pass had left out: the weighting of clusters over isolated patterns, secondhand text, signposting, false ranges, synonym cycling, filler phrases, false agency, telegraphic fragments, vague declaratives, sweeping words, and diff-anchored documentation. Stop Slop's blanket bans on passive voice, adverbs, and triads remain excluded, so false agency and sweeping words are inspection prompts or author queries rather than automatic rewrites.

The writing-style section of the user's global instructions (`global/AGENTS.md`, linked as `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md`) acts as the author's default house style. The telegraphic-fragment, noun-stack, and synonym-cycling checks restate the points where that style and the upstream skills agree.

Structural standard: Adam's publishing-editor supplied in the creation request. Its structural criteria are retained in structural-standard.md, with its preservation, mode selection, verification, and output rules integrated into SKILL.md.

The combined default adds the surface pass that the original structural-only editor delegated. An explicit structural-only request preserves that original boundary. The unified workflow returns one final draft followed by material editorial notes instead of Humanizer's intermediate draft, critique, and second draft.

Stop Slop's categorical prohibitions, score threshold, and examples that lose qualifiers are not adopted. Humanizer's permission to add reactions and its examples that add or lose details are not adopted. Pattern recognition never licenses invention, a change of scope, deletion of substantive evidence, mechanical cadence changes, or claims about AI authorship. The structural fidelity standard governs conflicts. The upstream material is adapted, not installed as separately competing skills.

George Orwell's *Politics and the English Language* and William Strunk Jr. and E. B. White's *The Elements of Style* inform the plain-language guidance in surface-checks.md. Their advice is applied selectively, with the existing preservation and pass boundaries governing each edit.
