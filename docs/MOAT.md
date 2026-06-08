# The moat: a confidence-tiered estimate that explains itself

## The problem

Placing things into bands from imperfect data is everywhere — sizing, tiering, scoring, classification. The naive version does two damaging things at once. First, it **collapses measurement and inference**: a value you actually observed and a value you guessed from a proxy come out as the same opaque number, so nothing downstream can tell them apart or weight them differently. Second, it **hides the reasoning**: the brackets are magic constants in code, the proxy scaling is undocumented, and when someone later asks "why is this entity in Tier B?", the honest answer is "a function said so." Both problems surface at exactly the wrong moment — during a review, an audit, or a debugging session after a bad decision.

## The structural advantage

`band-proxy-inference` makes the estimate a **confidence-tiered, self-explaining decision**:

- **Direct beats proxy, explicitly.** A direct metric always wins; the proxy gate fires only when no direct value exists. The firing gate (`G_Direct` vs `G_Proxy`) is part of the output, so a measured tier is never silently confused with an inferred one.
- **Confidence travels with the answer.** Every result carries a qualifier — `probable` (direct), `plausible` (proxy), or `tentative` (neither) — so consumers can threshold on it instead of treating all bands as equally trustworthy.
- **Bands are data, not code.** The band boundaries and the proxy scaling factors are caller-supplied parameters, so "what the tiers are" and "how a proxy maps to the metric" are explicit, reviewable, and versionable.
- **Every inference ships a rationale.** `infer_band` always returns a reasoning chain — a claim, the grounds it rests on, the warrant linking them, and the rebuttal that could undo it — even for the empty case. The "why" is generated at the point of decision, not reconstructed later.

## Why it is hard to retrofit

A confidence tier that wasn't recorded can't be recovered, and a rationale reconstructed after a bad call is worth little. Teams that bolt this on late end up re-deriving how historical bands were assigned — usually impossible — and discover their brackets were never reviewable in the first place. Adopting it as a primitive means every band assignment is born with its gate, its qualifier, and its rationale attached, and the cost is a small, zero-dependency library.

## Where it pays off most

Anywhere a number drives a tiered decision and the number is sometimes missing: sizing entities for routing or prioritization, scoring with graceful degradation when a feature is absent, classifying a population where some records are richer than others. It pairs naturally with a sign-off or audit layer — this library produces the *reasoned, confidence-tagged estimate* that such a layer records.
