# HyperAxes — Speed of Relevance Underwater

*NATO STO/CMRE DXWG — AI Workshop, REPMUS 2026 (Lisbon)*
*Target: ~12–14 min spoken. Three macro areas + intro & close.*

---

## Opening & intro · ~1.5 min

> Good morning. I'm Matías Salaris, [co-founder / role] at HyperAxes.
>
> My own background is in artificial intelligence — specifically large language and vision models — and what pulled me underwater, so to speak, is that the seabed is one of the last domains where that technology has barely arrived. Above the water, we have satellites, cameras, decades of labeled imagery. Below it, we have sparse, expensive, sensitive data, and a handful of experts who can read it.
>
> HyperAxes exists to close that gap. In one line: **we are business intelligence for under the water.** We take raw seabed survey data and turn it into a decision — and we do it for two very different customers at once, because we're **dual-use by design**: civilian infrastructure on one side, defense on the other.
>
> I'll cover three things: what we've already built and validated; the workflow we're building right now; and where we think this goes — which is where multimodal AI becomes the center of the story. And since we're guests of CMRE, and we're an Italian company a few hours down the coast, I'll say up front: I'm here to find collaboration as much as to present.

---

## Macro 1 — What we have built · ~4 min

> Let me start with why anyone needs this now, because the timing is the whole point.
>
> **On the civilian side**, European regulation is tightening fast. Asset owners — pipelines, cables, offshore wind, ports — are being pushed to monitor and manage their subsea infrastructure under far stricter constraints than five years ago. Inspection is moving from "occasional and optional" to "continuous and obligatory."
>
> **On the defense side**, the driver is different but the shape is the same. What matters is what we call **speed of relevance** — for an amphibious landing, for mine countermeasures — and concretely, *how fast information travels from the platform, to the analyst, to the commander.* A perfect analysis that arrives after the decision is worthless.
>
> [pause] Two customers, one underlying need: **understand the seabed, and act on it faster than you can today.** That's the company.

> So what have we actually built?
>
> First, **data** — which in our field is the hard part. We have **partnerships with survey companies**, and real datasets from the **Mediterranean and offshore**. I want to dwell on this for a second, because in AI everyone talks about models, but in this domain the scarce resource is *data you're allowed to use.* We've secured that access. That's a moat, not a footnote.
>
> Second, **validation**. This isn't a slideware demo. On real surveys we verify the **morphology of the seabed** and we accurately locate and present **existing infrastructure**. It works on real data, not benchmark data.
>
> Third — and this is the part I'd ask you to remember — we maintain a **digital record of the seabed over time.** We keep historical scans, so we can do **change detection**: compare today against last year. [pause] For a civilian operator that's integrity monitoring. But think about what a temporal baseline means for defense: once you know what *normal* looks like, the **anomaly** jumps out — a new object on the bottom, a cable that's been tampered with, something laid where nothing was before. A baseline of normal is the single most powerful tool for protecting critical undersea infrastructure. We're quietly building exactly that.

> And we deliver this through two products.
>
> **Flux** is our engine for underwater algorithms. It's deliberately **hybrid** — it combines classical **mathematical methods, machine learning, and large language and vision models.** I'll be honest as an engineer: for a lot of seabed geometry, a well-chosen mathematical model still beats a neural network, because it's deterministic, explainable, and needs no training data. So we use math where math wins — and we bring ML and multimodal models in where they extend our reach, particularly in *recognizing* and *describing* what we've found. Right tool, right job.
>
> **Lense** is the front door. It's a conversational interface — a GUI where you simply **talk to your data** and pull out what you need. And this is the first place multimodal AI earns its keep for us: most of the people who need this information — an inspector, an analyst, a commander — are not GIS technicians. They shouldn't have to read a residual heatmap. With Lense they ask a question in plain language and get an answer. The model is the translator between the data and the human.

---

## Macro 2 — What we are building now · ~3.5 min

> That's today. What we're building right now is the workflow that turns all of this into **speed of relevance for underwater recognition.**
>
> [stage note: say this next sentence slowly — it matters to this audience]
> One principle governs the whole design: we are here to **enhance and improve** the operator's existing workflow — **not to replace it, and not to create a new decision chain.** The human stays in command. The AI carries the load. That distinction is the difference between technology an operational community will actually adopt and technology it will quietly reject.

> The workflow has **four phases.**
>
> **One — Ingestion.** We bring in data from the platforms and sensors, whatever the format, and normalize it into something we can reason over.
>
> **Two — Autonomous detection and processing.** This is where the machine does the heavy lifting: it scans the seabed and finds the things worth a human's attention. The mathematical models detect anomalies — depressions, linear features, rough patches. And then the multimodal models do something the math can't: they *recognize* and *name* — "this is consistent with a trench," "this looks like an exposed pipeline span" — and they do it **zero-shot**, without us having to train a classifier for every possible object. In a domain where labeled data is scarce, that open-world recognition is not a convenience, it's the only thing that works.
>
> **Three — Human-in-the-loop.** Every machine suggestion is presented to an operator to confirm, correct, or dismiss. We do this deliberately to **reduce cognitive bias for the decision-maker** — the system surfaces evidence and its own reasoning, the human adjudicates. And because our models can *explain* why they flagged something, the human isn't trusting a black box; they're reviewing an argument.
>
> **Four — Decision-making.** The verified picture reaches the commander, fast.
>
> [pause] Ingest, detect autonomously, verify with a human, decide. The machine compresses the work; the human keeps the judgment. **That is speed of relevance** — and notice it's not one clever algorithm, it's the whole loop running faster.

---

## Macro 3 — Where this goes: multimodal AI underwater · ~3.5 min

> Now the part I'm most excited about as an AI engineer — because I think the underwater domain is about to go through the same shift that language and vision went through in the last few years.
>
> We have **three future steps, and they're not three wishes — they're one path**, each enabling the next.

> **First: large language and multimodal models for labeling data.**
> Remember the bottleneck I mentioned — there's almost no labeled seabed data, and what exists can't be shared. So we turn the problem around. We use large multimodal models to **label our own growing archive** — proposing classifications that our experts then curate. Editing a label is far cheaper than creating one from scratch. In effect, we're using today's general-purpose models to **manufacture the training dataset our sector never had.** The model is a data factory, working offline, under human supervision.

> **Second: a foundation model for this specific sector.**
> Here's the limitation we live with today. The vision models we use are trained on the world's *photographs* — they've never seen a sonar image in their lives. They reason about our data through a lossy translation. The real frontier is a **multimodal foundation model trained natively on our modalities** — sidescan and synthetic-aperture sonar, multibeam bathymetry, sub-bottom profiles, magnetometry — a model that understands the seabed in its own language, and can reason across those sensors the way a human analyst does. The labeled data from step one is exactly what makes step two possible. [pause] And building a model like that needs pooled, representative, allied data — which is precisely something a NATO community is positioned to enable, and which no single company can assemble alone.

> **Third: AI on the edge.**
> A foundation model is powerful but heavy. The endpoint is to **distill it into small, fast models that run on-board** — on the unmanned vehicle itself, where there's limited power and, very often, no connectivity. That's directly relevant to REPMUS: a vehicle that can recognize and triage *on the bottom*, and surface only what matters, instead of dumping terabytes for someone to analyze next week. That, again, is speed of relevance — pushed all the way to the edge of the platform.

> [stage note: optional, if technical questions come up — you can speak to this live]
> The through-line across all three is the same architecture we already believe in: **math for measurement, multimodal models for recognition and for the human interface.** We're not betting on AI replacing rigorous methods. We're using AI to *unblock* them — to generate the data they were starved of, and to put their output into plain language for the person who has to decide.

---

## Close · ~1 min

> So, to bring it together.
>
> HyperAxes turns the seabed from a wall of raw data into a decision — for the inspector meeting a new regulation, and for the commander who needs the picture *now*. We've validated it on real Mediterranean and offshore data. We've built two products — Flux, the hybrid engine, and Lense, the conversational front door. We're building the four-phase workflow that makes the whole loop fast without taking the human out of command. And we're heading toward a sector-native multimodal foundation model that runs all the way out to the edge.
>
> The one ingredient that accelerates all of it is access to representative, shared data — and that's exactly where this room, and CMRE down the coast from us, can help. We'd like to build the next part with you.
>
> Thank you.

---

## Delivery notes

- **Timing knobs:** if short, cut the optional technical aside in Macro 3 and trim the civilian/defense detail in Macro 1 → ~10 min. Leave them in → ~14 min.
- **Use your LMM background twice:** once in Lense (Macro 1) to establish credibility, once in Macro 3 where you go deepest. Don't spread it thin in between.
- **Refrain:** "speed of relevance" recurs in intro, Macro 2, Macro 3, and close — deliberate; it's doctrine language and it sticks.
- **Honest-limits beat (optional, live):** borrowed vision models have a sonar domain gap — that's *why* the sector foundation model matters. Saying it unprompted builds credibility with a scientific audience.
- **Terminology to keep verbatim:** Flux, Lense, "speed of relevance," "enhance / improve" (not "create"), the four phases (Ingestion → Autonomous detection/processing → Human-in-the-loop → Decision-making), dual-use.
