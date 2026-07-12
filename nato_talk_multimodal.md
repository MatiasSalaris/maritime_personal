# Multimodal Models in the Maritime Sector — Talk Arc

*NATO maritime workshop — short talk (~8–9 min)*

## The spine (through-line)

**The binding constraint in this sector is labeled data, not algorithms.**
Every beat ladders back to this. Keep it invisible but always present.

---

## 1. Hook — the seabed is now contested ground

**Message:** Pipelines and cables are NATO's most exposed, least-watched infrastructure; surveying and understanding the seabed is now a security problem, not just an engineering one.

> *"The seabed used to be a survey problem. After the Baltic, it's a security one — and most of our critical infrastructure down there is watched by almost no one."*

## 2. The honest baseline — our best tools are starving

**Message:** Conventional methods are genuinely excellent — when we have labeled data. We usually don't, so we fall back to hand-crafted geometric models that need no data but are uneven.

> *"When we have good labeled data, classical ML and mathematical models win — they're our workhorse and they're hard to beat. The problem is that, in our world, we rarely start with that data. So we fall back to hand-crafted geometric models. Their one virtue is that they need no training data at all — and we pay for it. Ours is frankly weak at the feature that matters most: pipelines."*

*Keep clear that "weak at pipelines" is the no-data fallback — not the data-fed methods you just praised.*

## 3. The reframe — it was never the algorithm

**Message:** Name the real constraint out loud. Data in this sector is scarce, sensitive, often classified, and can't be pooled across companies or even allied navies. The method that would work best needs exactly the thing we're not allowed to assemble.

> *"The constraint here was never the algorithm. It's that the data we'd need to train the best methods is the one thing this sector can't, and won't, share."*

## 4. Multimodal models, role one — the human interface

**Message:** They turn dense, expert-only outputs into plain language for the people who actually decide, and they can reason about objects no one trained them on (the long tail).

> *"Most of the people who act on our data are officers and officials, not analysts. A six-panel point-cloud render and a table of residuals is meaningful to an engineer and noise to everyone else. These models collapse that into a sentence — 'a long, narrow feature standing slightly proud of the seabed, consistent with an exposed pipeline span' — and crucially, they can reason about the object they've never seen before, which is usually the one that matters."*

## 5. Multimodal models, role two — the data factory (centerpiece)

**Message:** The strategic use isn't at the surface — it's pointing the model at your backlog of *unlabeled* scans to manufacture the labeled dataset you never had, then distilling that into a small, sovereign, in-house specialist. The bridge that puts supervised ML back on the table.

> *"We don't actually lack data — raw scans pile up every survey. We lack labels, because annotation needs expert hours and the data can't leave the building. So point the model at the backlog: it proposes the labels, our experts correct them — editing is far cheaper than labeling from scratch — and we distill the result into a small model that runs in-house. The foundation model never touches the live decision. It's a one-time teacher whose homework we check."*

Supporting beats (say one or two):

- **The three-act resolution:** supervised ML was impossible (no labels) → we settled for weak heuristics → the model makes the labels, so we finally train the method we wanted all along.
- **Active learning is already in reach:** objects come back with a confidence and a one-line justification — auto-accept the confident ones, send the doubtful ones to a human.
- **The detector still does detection.** The geometry finds candidates; the model only has to name them.

## 6. Why this answers the obvious objections

**Message:** Using the model *offline, under human curation* sidesteps the big three: calibration, certification, sovereignty.

> *"Used this way, the usual objections soften. It's nowhere near a weapons call, so calibration matters less. The thing we ship is a small deterministic model we can certify. And nothing sensitive sits in a cloud at decision time — the generalist's knowledge is baked in, the generalist is gone."*

## 7. The honest limits — why the human stays in the loop

**Message:** Earn the optimism by being straight about the failure modes.

> *"These models are trained on internet images, not sonar — speckle, shadows and artifacts that look like objects are a real domain gap. They're often confidently wrong. And even for offline labeling, classified scans shouldn't touch a commercial cloud. So the human curation step isn't a nicety — it's the whole design."*

## 8. Looking ahead — foundation models in our *own* modality

**Message:** Today we borrow vision models and feed them lossy renders of our data. The real frontier is foundation models pre-trained *natively* on signal data — sonar, acoustic, bathymetry, magnetometer, sub-bottom — that carry the same world-knowledge advantage directly in our modality, and can fuse sensors the way an analyst does. The catch is the punchline of the whole talk: building them needs exactly the pooled data this sector hoards — which is something a NATO-scale, allied community is uniquely placed to enable.

> *"Right now we borrow models trained on the world's photographs and hand them a flattened picture of our data. The next step is foundation models trained natively on our signals — sonar, magnetometry, sub-bottom — that bring that same prior knowledge in our own modality, and fuse sensors the way a human analyst does. There's a catch, and it's the theme of this whole talk: building those models needs precisely the pooled data none of us will share alone. That's not a technical problem. It's one this room — an allied one — is uniquely placed to solve."*

## 9. Close — the thesis

> *"The constraint in this sector was never the algorithm — it was the data we're not allowed to share. Our mathematics is great; it's just starving. Multimodal models don't beat it — they feed it: they manufacture the labels we never had and hand them back to the rigorous, sovereign methods we trust. They're not here to replace our mathematics. They're here to unblock it — and one day, to speak our own signals natively."*
