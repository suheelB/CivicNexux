# Vision model: data, labelling, evaluation and retraining

Owner: AI lead, Civic Nexus, with the Davanagere City Corporation (DCC) engineering
cell. This plan covers the one model the platform needs: a photo classifier that
says **what the problem is** and **how bad it looks**, so the complaint can be
routed and scored. Everything else in the AI service is deterministic.

> **Current state, stated plainly.** The service ships with `heuristic-1`, a
> feature-counting stand-in (dark coverage, bright clutter, vegetation, water
> colour). It exists so the pipeline can be built and tested end to end. It is not
> accurate on real photos and must not be used to triage citizens' reports. Until a
> trained file passes the gates in [§7](#7-acceptance-gates), every verdict it
> produces is stored with a low confidence and flagged for manual review.

## 1. What the model must produce

`services/ai` calls one method per photo and turns the result into the API's
contract:

| Output | Meaning | Range |
| --- | --- | --- |
| category scores | one per category: pothole, road_damage, garbage, drainage, water_logging, other | 0-1 each |
| `size` | how much of the frame the problem covers | 0-1 |
| `depth` | how deep the damage looks (shadow, edge, cavity) | 0-1 |
| `pile_volume` | how much material has collected | 0-1 |
| `overflow` | how far a drain has spilled onto the road | 0-1 |
| `standing_water` | how much water is sitting on the surface | 0-1 |
| confidence | certainty in the winning category | 0-1 |

Severity is **not** a model output. `app/severity` combines the cues with city
context (proximity to a school/hospital/market, road class, duplicate count, age).
That separation is deliberate: policy weights change without a retrain, and a
retrain cannot silently change what "critical" means.

Two export shapes work out of the box (`app/vision/onnx_model.py`):

- **YOLOv8 detection** - `[1, 4 + n_classes, n_boxes]`. The best box per class
  gives both the category and the `size` cue (box area), which is what makes
  severity meaningful.
- **Classification** (EfficientNet/MobileNet fine-tune) - `[1, n_classes]`. It has
  no box, so `size` falls back to a mid-scale prior and severity leans on the
  category. Prefer detection once the labelling round allows it.

## 2. What to photograph

Photograph the same way citizens do, because that is the input at inference time:

- phone held at chest height or lower, one to three metres from the problem;
- one wide shot showing context (road, footpath, drain) and one close-up;
- daylight, no flash, no zoom, no filters, no screenshots;
- **no faces, no number plates, no house numbers, no shop signboards** in frame.
  If a person is in the shot, the photo is not used for training.

Sources, in order of preference:

1. complaints already filed in the app (the API stores them with consent);
2. field walks by ward engineers, one ward at a time, following the complaint
   backlog;
3. DCC's own engineering photographs.

**Privacy:** training data is derived from complaints only while the citizen's
consent is current. `DELETE /me` erases the account; its complaints must then be
excluded from every future training export (see [§9](#9-governance)). No phone
number, name or exact address ever enters the training set - images are named by
an opaque id, and coordinates are rounded to 100 m if a model needs them at all
(this one does not).

## 3. Target volume and class balance

**500-1000 labelled images** for the first model. Below 500 the per-class F1 is too
noisy to trust; above 1000 the labelling cost delays the pilot for little gain.

Suggested distribution for 1000 images:

| Class | Images | Why |
| --- | --- | --- |
| pothole | 250 | most reported, most confused with road_damage |
| garbage | 250 | most confused with "other" (a pile in shade) |
| drainage | 150 | overflowing manholes and open drains |
| water_logging | 150 | standing water, monsoon-specific |
| road_damage | 100 | cracks, broken kerbs, sunken patches |
| other | 100 | real complaints that fit no class (dead animal, broken street light) |

Plus **100 negatives** that are not complaints at all: plain walls, interiors,
selfies, documents, screenshots, sky, vehicles in motion. Negatives are how the
model learns to answer `other` with low confidence, which is what triggers manual
review instead of a wrong auto-verification.

Rules that matter more than the exact numbers:

- every class has at least 80 images and appears in every split;
- at least 20 % of each class comes from a different ward than the rest, so the
  model cannot memorise one street's asphalt;
- keep the negatives at 10 % of the set - enough to reject, not enough to bias.

## 4. Labelling guide (for Davanagere engineers)

One image, one primary class, five ordinal cues. Two annotators per image for the
first 200; after that, 10 % random double-checking.

### 4.1 Primary class

| Class | Include | Exclude |
| --- | --- | --- |
| `pothole` | a hole in the carriageway with visible depth or a broken edge, water-filled or dry | shallow surface wear, patches that are flush |
| `road_damage` | cracked, sunken, rutted or broken road surface, broken kerb, missing median | potholes (use `pothole`), damage on private property |
| `garbage` | household/commercial waste, construction debris, a bin overflowing onto the ground | leaves and branches alone, a clean empty bin |
| `drainage` | open drain, manhole or storm-water inlet that is blocked, broken or overflowing | a clean, flowing drain |
| `water_logging` | standing water on a road, footpath or underpass with no visible drain defect | wet road after rain with no standing water |
| `other` | a genuine civic problem that fits none of the above (dead animal, street light, stray cattle) | anything not a civic problem |

Ambiguity rules:

- hole **and** water: label `pothole` if the hole is the cause, `water_logging` if
  the water covers the surface beyond the hole;
- garbage **inside** a drain: label `drainage` when the drain is blocked and the
  risk is flooding, `garbage` when the pile is the problem;
- a photo where the annotator cannot tell after 10 seconds: `other`, and write the
  reason in the notes column.

### 4.2 Cues (ordinal 0-3, stored as 0.0, 0.33, 0.67, 1.0)

| Cue | 0 | 1 | 2 | 3 |
| --- | --- | --- | --- | --- |
| `size` | not visible | under a quarter of the frame | about half | most of the frame |
| `depth` | flush / surface only | slight depression | clear cavity, edge shadow | deep, you could not step over it |
| `pile_volume` | none | a bag's worth, spread out | a cart's worth, knee height | a lorry's worth, waist height or more |
| `overflow` | dry | damp around the inlet | water escaping the drain | flowing across the road |
| `standing_water` | dry | puddle under a metre | puddle covering a lane | covering the road width |

If a cue is not applicable (depth of a garbage pile), leave it at 0.

### 4.3 Label quality

- **Dual annotation** for the first 200 images; disagreements go to a third
  annotator (the ward engineer for that ward).
- Target inter-annotator agreement: **Cohen's kappa ≥ 0.70** on the primary class.
  Below that, the definitions in §4.1 are wrong - fix the guide, then relabel.
- Every label file carries `annotator_id`, `annotated_at` and `image_id`; no
  citizen identifiers.
- A label change after review is appended, never overwritten, so a disputed image
  can be traced.

## 5. Splits

Split **by place and time**, not randomly:

- 70 % train / 15 % validation / 15 % test;
- no ward appears in more than one split (this is the leakage that makes a demo
  look excellent and a pilot look broken);
- the test set holds images from a later month than training when available.

## 6. Evaluation

Run on the held-out test set, every time, and record the numbers in the model
card:

| Metric | What it catches | Target |
| --- | --- | --- |
| per-class precision / recall / F1 | one weak class hiding behind a good average | F1 ≥ 0.70 per class |
| macro F1 | the average across classes, unweighted | ≥ 0.75 |
| confusion matrix | pothole vs road_damage, garbage vs other | no pair above 25 % confusion |
| severity MAE | how far the 0-100 score is from the officer's own score on 100 audited complaints | ≤ 12 points |
| band accuracy (±1 band) | whether triage order is usable | ≥ 90 % |
| mismatch precision/recall | flagging a photo that is not the claimed problem | recall ≥ 0.80 |
| latency p95 (CPU, 640 px) | whether the worker keeps up | ≤ 1.5 s per photo |

Severity is evaluated **after** `app/severity` has run, because that is what the
corporation sees. Officer overrides (`severity_overrides` plus the stored
`ai_analysis`) are the ground truth for those audits.

## 7. Acceptance gates

`VISION_MODEL=onnx` is only enabled for real traffic when all of these hold:

1. macro F1 ≥ 0.75 and no class below 0.70;
2. severity MAE ≤ 12 on 100 audited complaints;
3. mismatch recall ≥ 0.80 on the negatives;
4. p95 latency under 1.5 s on the API worker's CPU class;
5. the model card is written and the label file is committed next to the export;
6. a shadow run of one week where officers compare AI bands with their own and
   disagree on fewer than 20 %.

Until then, the deployment keeps `VISION_FALLBACK_TO_HEURISTIC=true` and officers
treat every AI verdict as a suggestion - which the schema already enforces, since
`severity` is a separate column and every override is stored.

## 8. Export and wiring

```bash
# train (outside this repository), then export
yolo export model=runs/detect/train/weights/best.pt format=onnx imgsz=640 opset=17
# -> best.onnx
```

1. Put the artefact where the container can read it, never in git
   (`/models/vision.onnx`, mounted read-only).
2. Write the class order next to it, for example `vision-labels.json`:
   `["pothole", "road_damage", "garbage", "drainage", "water_logging", "other"]`.
   A model trained with a different order **must** ship its own file; guessing
   relabels every verdict.
3. Set on the AI service: `VISION_MODEL=onnx`, `VISION_MODEL_PATH`,
   `AI_MODEL_VERSION` (date plus commit, for example `2027-03-14-abc1234`),
   `VISION_LABELS_PATH`, and `VISION_FALLBACK_TO_HEURISTIC=false` in a deployment
   that ships a real model.
4. `GET /health` reports `model_available: true` and the version; check it before
   switching traffic.
5. Run the audit: 100 recent complaints through the new model, compare with the
   officers' decisions, record the numbers in the model card.

## 9. Quarterly retrain loop

Every quarter, in this order:

1. **Export the disagreements.** Every officer override is kept with the AI score
   at the time:

   ```sql
   SELECT c.id,
          c.category,
          c.ai_score,
          c.ai_severity,
          o.from_severity,
          o.to_severity,
          o.reason,
          c.ai_analysis
   FROM severity_overrides o
   JOIN complaints c ON c.id = o.complaint_id
   WHERE o.created_at >= now() - interval '3 months'
   ORDER BY o.created_at;
   ```

   The same query without the override gives the agreement set, which is what a
   model card quotes.
2. **Stratify** the disagreements by category, ward and band. A cluster in one
   ward usually means a labelling problem, not a model problem.
3. **Relabel** the disputed photos (the officer's reason is the label note), and
   add the quarter's new complaints, keeping the class balance of §3.
4. **Retrain** with the same split rule (new wards and months stay out of train).
5. **Evaluate** against the previous model on the *same* test set; a candidate
   ships only if macro F1 improves and no class regresses by more than 3 points.
6. **Shadow** the new model for one week: `AI_MODEL_VERSION` makes both versions
   distinguishable in `ai_analysis`, so the comparison is a query, not a memory.
7. **Record** the model card: version, data window, image count per class, all
   metrics, known failure cases, who approved it.

Model versions are frozen artefacts: no fine-tuning in place, no "just this one
fix". A version is an ONNX file plus a label file plus a card.

## 10. Governance and privacy

- A citizen's erasure request removes their complaints from future exports. The
  export query joins `users` and excludes deleted accounts; the training set is
  rebuilt for the next quarter rather than patched.
- Training data is stored on corporation-controlled storage, not in the
  repository, not in the object store used for live complaints.
- Every training run records the exact image ids it used, so "was this photo used
  to train?" is answerable.
- The model is decision support. No citizen report is auto-rejected by the model;
  a mismatch only keeps the complaint in manual review, which is a human queue.

## 11. What this plan does not cover

- Object detection of multiple distinct problems in one frame (one photo, one
  finding today).
- Severity from video or voice notes.
- Kannada text understanding of `text_note` (the letter templates are
  deterministic; an LLM may only rephrase them, see chunk 4).
- Road-class and POI data quality - proximity scoring is only as good as
  `infra/data/davanagere_pois.geojson`, which is still a sample file.
