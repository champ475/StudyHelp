# -*- coding: utf-8 -*-
import copy
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

SRC = "StudyHelp_Review1.pptx"
OUT = "StudyHelp_Final_Review.pptx"

DARK = RGBColor(0x03, 0x03, 0x03)
GRAY = RGBColor(0x46, 0x46, 0x46)
TEAL = RGBColor(0x1C, 0x97, 0x70)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
HDRBG = RGBColor(0xEE, 0xF6, 0xF3)
TITLE_FONT = "DM Sans SemiBold"
BODY_FONT = "Inter Medium"
BODY_BOLD_FONT = "Inter Bold"

prs = Presentation(SRC)

# ---------------------------------------------------------------- helpers --

def duplicate_slide(prs, index):
    """Deep-copy a slide (shapes + images) and append it at the end."""
    source = prs.slides[index]
    dest = prs.slides.add_slide(source.slide_layout)
    for shp in list(dest.shapes):
        shp._element.getparent().remove(shp._element)
    rid_map = {}
    for shp in source.shapes:
        new_el = copy.deepcopy(shp._element)
        for blip in new_el.iter(qn('a:blip')):
            old_rid = blip.get(qn('r:embed'))
            if old_rid:
                if old_rid not in rid_map:
                    rel = source.part.rels[old_rid]
                    new_rid = dest.part.relate_to(rel.target_part, rel.reltype)
                    rid_map[old_rid] = new_rid
                blip.set(qn('r:embed'), rid_map[old_rid])
        dest.shapes._spTree.append(new_el)
    return dest


def reorder_slides(prs, order):
    sldIdLst = prs.slides._sldIdLst
    ids = list(sldIdLst)
    sldIdLst.clear()
    for i in order:
        sldIdLst.append(ids[i])


def delete_slide(prs, index):
    xml_slides = prs.slides._sldIdLst
    slides = list(xml_slides)
    rId = slides[index].get(qn('r:id'))
    prs.part.drop_rel(rId)
    xml_slides.remove(slides[index])


def shape_by_name(slide, name):
    for shp in slide.shapes:
        if shp.name == name:
            return shp
    return None


def set_run_style(run, font=BODY_FONT, size=9.5, bold=None, color=GRAY):
    run.font.name = font
    run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    run.font.color.rgb = color


def set_text(shape, text, font=BODY_FONT, size=9.5, bold=None, color=GRAY, align=None):
    """Replace all text in a shape with a single run, keep shape geometry."""
    tf = shape.text_frame
    for p in list(tf.paragraphs[1:]):
        p._p.getparent().remove(p._p)
    p0 = tf.paragraphs[0]
    for r in list(p0.runs):
        r._r.getparent().remove(r._r)
    if align is not None:
        p0.alignment = align
    run = p0.add_run()
    run.text = text
    set_run_style(run, font, size, bold, color)
    return shape


def set_multi(shape, lines, font=BODY_FONT, size=9.5, color=GRAY, bold_first=False):
    """lines: list of strings -> one per paragraph, sharing base style."""
    tf = shape.text_frame
    for p in list(tf.paragraphs[1:]):
        p._p.getparent().remove(p._p)
    p0 = tf.paragraphs[0]
    for r in list(p0.runs):
        r._r.getparent().remove(r._r)
    for i, line in enumerate(lines):
        p = p0 if i == 0 else tf.add_paragraph()
        run = p.add_run()
        run.text = line
        b = bold_first and i == 0
        set_run_style(run, font, size, b, color)
    return shape


def add_title(slide, text, size=20, top=0.42, left=0.543, width=8.915, height=0.55):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    set_run_style(run, TITLE_FONT, size, None, DARK)
    return box


def add_subtitle(slide, text, top=1.0, left=0.543, width=8.915, height=0.4, size=10.5):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    set_run_style(run, BODY_FONT, size, None, GRAY)
    return box


def add_corner_mask(slide):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(8.789), Inches(5.27), Inches(1.125), Inches(0.269))
    shp.fill.solid()
    shp.fill.fore_color.rgb = WHITE
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def style_table_cell(cell, text, font=BODY_FONT, size=8.5, bold=False, color=GRAY, fill=None, valign=MSO_ANCHOR.MIDDLE):
    cell.margin_left = Inches(0.08)
    cell.margin_right = Inches(0.08)
    cell.margin_top = Inches(0.04)
    cell.margin_bottom = Inches(0.04)
    cell.vertical_anchor = valign
    if fill is not None:
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
    else:
        cell.fill.solid()
        cell.fill.fore_color.rgb = WHITE
    tf = cell.text_frame
    tf.word_wrap = True
    lines = text.split('\n')
    p = tf.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    for i, line in enumerate(lines):
        para = p if i == 0 else tf.add_paragraph()
        run = para.add_run()
        run.text = line
        set_run_style(run, font, size, bold if i == 0 else False, color)


def add_table(slide, left, top, width, height, headers, rows, col_widths, body_size=8.5, header_size=9.0):
    n_rows = len(rows) + 1
    n_cols = len(headers)
    gframe = slide.shapes.add_table(n_rows, n_cols, Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = gframe.table
    tbl.first_row = False
    tbl.horz_banding = False
    for c, cw in enumerate(col_widths):
        tbl.columns[c].width = Inches(cw)
    for c, h in enumerate(headers):
        style_table_cell(tbl.cell(0, c), h, TITLE_FONT, header_size, True, GRAY, fill=HDRBG)
    for r, row in enumerate(rows, start=1):
        for c, val in enumerate(row):
            style_table_cell(tbl.cell(r, c), val, BODY_FONT, body_size, False, GRAY, fill=WHITE)
    return gframe


NEW_LAYOUT = prs.slide_layouts[1]


def new_slide():
    return prs.slides.add_slide(NEW_LAYOUT)


# =====================================================================
# SLIDE 1 -- COVER  (clone of template slide 0)
# =====================================================================
s = duplicate_slide(prs, 0)
set_text(shape_by_name(s, 'Text 0'), 'StudyHelp', TITLE_FONT, 27.5, None, DARK)
set_multi(
    shape_by_name(s, 'Text 1'),
    [
        'A personal tutor for every learner — not another answer machine',
        'Catching mistakes at the exact moment they happen, diagnosing the misconception behind them, and teaching through guided questions instead of giving the answer away.',
    ],
    BODY_FONT, 11, GRAY,
)
set_text(shape_by_name(s, 'Text 3'), 'BUILT ON DETERMINISTIC VERIFICATION + SOCRATIC DIALOGUE', BODY_FONT, 8.5, None, TEAL)

# =====================================================================
# SLIDE 2 -- PROBLEM STATEMENT  (clone of template slide 1)
# =====================================================================
s = duplicate_slide(prs, 1)
set_text(shape_by_name(s, 'Text 0'), 'The Problem: Right Answers Without Real Understanding', TITLE_FONT, 20.5, None, DARK)
set_text(shape_by_name(s, 'Text 1'), 'Why this is bigger than one classroom', TITLE_FONT, 11, None, DARK)

set_text(shape_by_name(s, 'Text 4'), 'Feedback arrives too late', TITLE_FONT, 11)
set_text(shape_by_name(s, 'Text 5'),
         'Most digital tools and classroom grading mark a final answer right or wrong after the fact — well past the exact step where the reasoning went wrong.',
         BODY_FONT, 9)

set_text(shape_by_name(s, 'Text 8'), '“Wrong” isn’t a reason', TITLE_FONT, 11)
set_text(shape_by_name(s, 'Text 9'),
         'A right/wrong verdict can’t tell a careless slip from a systematic, deeply held misconception — so it can’t fix either one.',
         BODY_FONT, 9)

set_text(shape_by_name(s, 'Text 12'), 'AI that just answers doesn’t teach', TITLE_FONT, 11)
set_text(shape_by_name(s, 'Text 13'),
         'General-purpose chatbots hand over solutions on request. That solves the problem in front of a student and does nothing for the next one.',
         BODY_FONT, 9)

set_text(shape_by_name(s, 'Text 15'),
         'Students as young as 10 over-trust AI responses, even when wrong (Jiao et al., 2025). A tutor that hands over answers — or grades itself unchecked — teaches dependence, not understanding.',
         BODY_FONT, 9, None, RGBColor(0, 0, 0))

set_text(shape_by_name(s, 'Text 16'), 'The real problem', TITLE_FONT, 11, None, DARK)
set_text(shape_by_name(s, 'Text 17'),
         'This is not a math problem, or a Class 5 problem — it is an education problem. Every student deserves a patient tutor who catches a mistake the moment it happens, explains why, and helps them reason their own way back — not a system that judges silently or gives the answer away. StudyHelp starts with primary-school math because its errors are precisely checkable; the goal is a personal tutor for any subject, any age, any learner.',
         BODY_FONT, 9)

# =====================================================================
# SLIDE 3 -- LITERATURE REVIEW OVERVIEW  (new)
# =====================================================================
s = new_slide()
add_title(s, 'Literature Review — Five Threads, ~45 Papers Surveyed', 18.5)
add_subtitle(s, 'Intelligent tutoring & knowledge tracing · misconception diagnosis · LLM Socratic dialogue · feedback-timing psychology · LLM reliability & child safety.', 0.95, size=10)
add_corner_mask(s)
add_table(
    s, 0.4, 1.55, 9.15, 3.7,
    ['Thread', 'What the evidence shows', 'Key papers'],
    [
        ['A — Intelligent Tutoring & Knowledge Tracing', 'Strong at predicting whether a student will get the next question right, but feedback is typically hint-on-demand or after the fact — not a proactive interruption mid-step.', 'Corbett & Anderson 1994 · Piech et al. 2015 · Létourneau et al. 2025'],
        ['B — Automated Misconception Diagnosis', 'A large share of primary arithmetic errors are enumerable, named, systematic bugs — not noise. Modern LLMs are measurably unreliable at this same diagnosis task when unconstrained.', 'Brown & Burton 1978 (DEBUGGY) · VanLehn 1990 · Jin et al. 2024'],
        ['C — LLM-Based Socratic Dialogue Tutoring', 'Rapidly improving at generating guiding dialogue once an error is known. Responses conditioned on an explicit decide-then-generate framework were preferred 76% more often.', 'Macina et al. 2023 (MathDial) · Wang et al. 2024 (Bridge)'],
        ['D — Feedback-Timing Psychology', 'Genuinely unsettled: a 2026 meta-analysis found no significant average timing effect once heterogeneity is accounted for. Immediate feedback is not a safe default to hardcode.', 'Kandemir et al. 2026 · Metcalfe, Kornell & Finn 2009'],
        ['E — LLM Reliability & Child Safety', 'Pedagogical-harm rate (mostly premature answer disclosure) rose from 17.7% at turn 1 to 77.8% by later turns, across every model tested. Prompting alone is not sufficient.', 'Hazra et al. 2026 (SafeTutors) · Davis & Aaronson 2023'],
    ],
    [2.0, 4.55, 2.6], body_size=8.2, header_size=9,
)

# =====================================================================
# SLIDE 4 -- LIT DETAIL A: Foundational tutoring & diagnosis (part 1)
# =====================================================================
s = new_slide()
add_title(s, 'Literature Review — Foundational Tutoring & Diagnosis Systems (1/2)', 16.5)
add_corner_mask(s)
add_table(
    s, 0.4, 1.15, 9.15, 4.1,
    ['Study', 'Contribution', 'Limitation'],
    [
        ['Koedinger & Corbett (2006)\nCognitive Tutors', 'An ACT-R model-tracing system matching student actions in real time against production rules; deployed to ~500,000 students with 50–100% problem-solving score gains.', 'Feedback is templated hints, not open Socratic dialogue; buggy-rule libraries are hand-authored and labor-intensive to extend to a new topic.'],
        ['Létourneau et al. (2025)\nnpj Science of Learning', 'Systematic review of 28 quasi-experimental K-12 ITS studies (n=4,597); finds ITS effects generally positive but modest, shrinking further against non-intelligent digital alternatives.', 'Only 14% of studies involved elementary-age students, none preschool; no reviewed study addressed real-time misconception diagnosis or AI ethics.'],
        ['Shih, Chang, Kuo & Huang (2023)\nEducation & Info. Technologies', 'A dialogue-based ITS for 6th graders using a misconception library built from 290 real students’ errors; significant gains concentrated among lower-performing students.', 'Keyboard/mouse input reported as inconvenient for young learners; rigid pattern matching couldn’t capture all valid calculation orders.'],
    ],
    [1.85, 3.7, 3.6], body_size=8.3, header_size=9.5,
)

# =====================================================================
# SLIDE 5 -- LIT DETAIL A: Foundational tutoring & diagnosis (part 2)
# =====================================================================
s = new_slide()
add_title(s, 'Literature Review — Foundational Tutoring & Diagnosis Systems (2/2)', 16.5)
add_corner_mask(s)
add_table(
    s, 0.4, 1.15, 9.15, 4.1,
    ['Study', 'Contribution', 'Limitation'],
    [
        ['Brown & Burton (1978)\nCognitive Science — DEBUGGY', 'Foundational demonstration that children’s subtraction errors are systematic, reproducible “bugs” (e.g. smaller-from-larger regardless of position), diagnosable from a hand-coded catalogue of ~100 bugs.', 'Offline/batch only; requires many problems from one student to diagnose a bug; doesn’t generalize past subtraction.'],
        ['Feldman et al. (2018)\nCHI 2018', 'Reconstructs a student’s likely buggy “thought process” as executable pseudocode from multiple solved problems, using program synthesis; replicated 70% of expert-curated subtraction misconceptions.', 'Not real-time (1–130 seconds, needs several problems, not a single in-progress step); assumes consistent bug application across problems.'],
    ],
    [1.85, 3.7, 3.6], body_size=8.6, header_size=9.5,
)

# =====================================================================
# SLIDE 6 -- LIT DETAIL B: LLM-based diagnosis & tutoring (part 1)
# =====================================================================
s = new_slide()
add_title(s, 'Literature Review — LLM-Based Diagnosis & Tutoring Evidence (1/2)', 16.5)
add_corner_mask(s)
add_table(
    s, 0.4, 1.15, 9.15, 4.1,
    ['Study', 'Contribution', 'Limitation'],
    [
        ['Otero, Druga & Lan (2025)\nDiscover Education', 'A 55-misconception, teacher-validated benchmark; GPT-4-turbo accuracy rises from 52.96% (unconstrained) to 73.82–83.91% once the topic is constrained to a known candidate set.', 'Quantifies that open-ended LLM diagnosis is close to a coin flip — motivates closed-set retrieval, but constraining the set is left to the system designer.'],
        ['Jin et al. (2024)\nCOLM 2024', '639 real student responses, 16 LLMs (GPT/Claude/Gemini/Llama/DeepSeek families) tested on diagnosing the cognitive cause of a math error.', 'All 16 models scored F1<0.5, with strong overconfidence specifically on incorrect diagnoses; tested on grades 7–9, not primary-age learners.'],
        ['Macina et al. (2023)\nEMNLP 2023 Findings — MathDial', 'The field’s standard benchmark: 3,000 human-teacher + simulated-student tutoring dialogues, annotated with a “teacher moves” taxonomy; shows off-the-shelf GPT-3 fails as a tutor.', 'Dialogues are simulated, not real classroom deployment; skews middle/upper-elementary word problems, not confirmed Class-5 content.'],
    ],
    [1.85, 3.7, 3.6], body_size=8.3, header_size=9.5,
)

# =====================================================================
# SLIDE 7 -- LIT DETAIL B: LLM-based diagnosis & tutoring (part 2)
# =====================================================================
s = new_slide()
add_title(s, 'Literature Review — LLM-Based Diagnosis & Tutoring Evidence (2/2)', 16.5)
add_corner_mask(s)
add_table(
    s, 0.4, 1.15, 9.15, 4.1,
    ['Study', 'Contribution', 'Limitation'],
    [
        ['Wang, Zhang, Robinson, Loeb & Demszky (2024)\nNAACL 2024 — Bridge', 'Encodes expert-tutor cognition as a 3-step decision framework (identify error → select strategy → form intent). GPT-4 conditioned on expert decisions was preferred 76% more; random decisions cut quality by 97%.', 'Evaluated via preference ratings on generated text, not a live deployment with real students correcting real mistakes.'],
        ['Wang, Ribeiro, Robinson, Loeb & Demszky (2024)\nStanford — Tutor CoPilot', 'Preregistered RCT: 900 tutors, 1,800 K-12 students (grades 3–8); real-time AI suggestions surfaced to human tutors raised exit-ticket pass rate by 4pp overall (+9pp for novice tutors).', 'Human-tutor-augmenting, not direct student-facing AI; no significant effect detected on end-of-year standardized tests.'],
    ],
    [1.85, 3.7, 3.6], body_size=8.6, header_size=9.5,
)

# =====================================================================
# SLIDE 8 -- LIT DETAIL C: Reliability, timing & child safety (part 1)
# =====================================================================
s = new_slide()
add_title(s, 'Literature Review — Reliability, Feedback Timing & Child Safety (1/2)', 16.5)
add_corner_mask(s)
add_table(
    s, 0.4, 1.15, 9.15, 4.1,
    ['Study', 'Contribution', 'Limitation'],
    [
        ['Srivatsa, Maurya & Kochmar (2025)\nEMNLP 2025 (Main)', 'Tests first-error localization in stepwise student solutions across 1,002 + 80,000 incorrect solutions; SOTA LLMs (Llama-3.1-405B, GPT-4o) perform poorly even when given the correct fix.', 'Frames error-detection as an open, unsolved LLM capability, not a proposed fix — problem-solving ability does not predict error-detection ability.'],
        ['Kandemir, Esposito, Gurgand & Ramus (2026)\nEducational Psychology Review', 'First direct update to Kulik & Kulik (1988) for computer-assisted learning specifically: 51 studies, 160 effect sizes, meta-regression 1988–2024.', 'No significant average effect of feedback timing (g=0.03) once heterogeneity by level, domain, and response-time constraints is accounted for.'],
        ['VanLehn (2011)\nEducational Psychologist', 'Meta-review categorizing tutoring systems by feedback granularity — answer-based, step-based, substep-based; step-/substep-based systems approach human-tutor effectiveness.', 'Pre-LLM synthesis; addresses granularity of correctness feedback only, not misconception-specific diagnosis or dialogue quality.'],
    ],
    [1.85, 3.7, 3.6], body_size=8.3, header_size=9.5,
)

# =====================================================================
# SLIDE 9 -- LIT DETAIL C: Reliability, timing & child safety (part 2)
# =====================================================================
s = new_slide()
add_title(s, 'Literature Review — Reliability, Feedback Timing & Child Safety (2/2)', 16.5)
add_corner_mask(s)
add_table(
    s, 0.4, 1.15, 9.15, 4.1,
    ['Study', 'Contribution', 'Limitation'],
    [
        ['Davis & Aaronson (2023)\narXiv preprint', 'Stress-tests GPT-4 with WolframAlpha and Code Interpreter plug-ins on math/science problems; even tool-augmented GPT-4 performs like “a middling undergraduate.”', 'Root cause is “interface failures” — the LLM mis-formulates the query sent to the tool — showing tool access alone doesn’t guarantee reliability.'],
        ['Hazra et al. (2026)\narXiv preprint — SafeTutors', 'An 11-dimension, 48-subrisk pedagogical-safety taxonomy and benchmark across math, physics, and chemistry tutoring.', 'Every tested model exceeded 60% harm rate on multiple dimensions; answer-leakage rate rose from 17.7% to 77.8% across dialogue turns.'],
    ],
    [1.85, 3.7, 3.6], body_size=8.6, header_size=9.5,
)

# =====================================================================
# SLIDE 10 -- THE GAP  (new, simple statement slide)
# =====================================================================
s = new_slide()
add_title(s, 'The Gap This Project Fills', 22)
add_corner_mask(s)
box = s.shapes.add_textbox(Inches(0.7), Inches(1.7), Inches(8.5), Inches(3.2))
tf = box.text_frame
tf.word_wrap = True
p = tf.paragraphs[0]
run = p.add_run()
run.text = ('No surveyed system combines: real-time step-level detection, deterministic — not '
            'LLM-judged — grounding, specific misconception diagnosis, multi-turn guidance with '
            'explicit leakage safeguards, and validation with real primary-age children.')
set_run_style(run, TITLE_FONT, 16, None, DARK)
p2 = tf.add_paragraph()
p2.space_before = Pt(18)
run2 = p2.add_run()
run2.text = ('That combination is StudyHelp’s claim — and the reason this project treats a math tutor '
             'as the proof point for a larger idea: that a system can teach a child to think, not just '
             'tell them the answer.')
set_run_style(run2, BODY_FONT, 13, None, GRAY)

# =====================================================================
# SLIDE 11 -- METHODOLOGY: the six-stage pipeline  (new)
# =====================================================================
s = new_slide()
add_title(s, 'Design of Proposed Methodology — The Six-Stage Pipeline', 18)
add_subtitle(s, 'Every step submission passes through a fixed pipeline. The LLM is never the sole judge of correctness — a deterministic verifier checks every step before any LLM is involved, called directly by application code, never a tool the LLM decides whether to invoke.', 0.9, size=9.5, height=0.55)
add_corner_mask(s)
add_table(
    s, 0.4, 1.6, 9.15, 3.65,
    ['Stage', 'Type', 'What happens'],
    [
        ['Verify', 'Gate 1 — deterministic', 'Sympy + a per-topic rule engine checks the step. Biased toward false negatives over false positives — when unsure, it does not interrupt.'],
        ['Classify', 'Step 2', 'A buggy-rule signature match runs first; a closed-set LLM fallback only picks among retrieved candidates, or says “none of these.”'],
        ['Retrieve', 'Step 3', 'Misconception-bank lookup narrowed to (topic, step_type, error_signature) — never the whole bank.'],
        ['Decide', 'Step 4', 'A structured {error_type, remediation_strategy, instructional_intent} object is produced before any child-facing text is generated.'],
        ['Generate → Filter & Gate', 'Step 5 + Gate 2', 'A Socratic message is generated, conditioned on the decision — then checked by a deterministic answer-leakage filter and a readability gate. Reject-and-regenerate on failure.'],
        ['Log', 'Step 6', 'Every step, verdict, error type, turn, and outcome is recorded, append-only — this is the research dataset.'],
    ],
    [1.85, 1.7, 5.6], body_size=8.3, header_size=9.5,
)

# =====================================================================
# SLIDE 12 -- METHODOLOGY: guardrails  (clone of template slide 3)
# =====================================================================
s = duplicate_slide(prs, 3)
set_text(shape_by_name(s, 'Text 0'), 'Design of Proposed Methodology — Guardrails Around the Dialogue', TITLE_FONT, 21)
set_text(shape_by_name(s, 'Text 1'), 'Three principles keep the pipeline safe and honest even when a student keeps struggling.', BODY_FONT, 10.5)

set_text(shape_by_name(s, 'Text 4'), '🔁 Re-verification', TITLE_FONT, 13.5)
set_multi(shape_by_name(s, 'Text 5'), [
    '“Never taken on trust”',
    'A resubmission always goes back through Gate 1.',
    '→ The LLM’s sense that “the student seems to get it now” is never enough on its own.',
], BODY_FONT, 11, bold_first=True)

set_text(shape_by_name(s, 'Text 8'), '🛑 Turn budget', TITLE_FONT, 13.5)
set_multi(shape_by_name(s, 'Text 9'), [
    '“No child left stuck”',
    'Dialogue is capped at 3–4 turns.',
    '→ Past the cap, a fully worked example is shown and the step is logged as escalated.',
], BODY_FONT, 11, bold_first=True)

set_text(shape_by_name(s, 'Text 12'), '🧩 Step-graph, not step-list', TITLE_FONT, 13.5)
set_multi(shape_by_name(s, 'Text 13'), [
    '“Different paths, same credit”',
    'Problems are authored as a DAG of acceptable states.',
    '→ A correct-but-different valid method is never marked wrong.',
], BODY_FONT, 11, bold_first=True)

set_text(shape_by_name(s, 'Text 14'),
         'Intervention timing itself — interrupt on first error, interrupt after the Nth repeat, or wait for completion — is a configurable orchestrator policy, not a hardcoded behavior, because the evidence on feedback timing is genuinely unsettled (Kandemir et al., 2026).',
         BODY_FONT, 10.5)

# =====================================================================
# SLIDE 13 -- METHODOLOGY: worked example  (new)
# =====================================================================
s = new_slide()
add_title(s, 'Design of Proposed Methodology — A Worked Example', 18)
add_subtitle(s, 'Solving 3/12 + 2/12 — a student sums the denominators instead of keeping them common (the “freshman’s dream” bug, F2 in the buggy-rule library).', 0.9, size=10)
add_corner_mask(s)
add_table(
    s, 0.4, 1.6, 9.15, 3.65,
    ['Stage', 'System output'],
    [
        ['Verify — Gate 1', 'is_valid: false · confidence: 0.97 · error_signal: value_mismatch (student submitted 5/24)'],
        ['Classify — Step 2', 'Buggy-rule match F2 — denominators summed instead of kept common'],
        ['Retrieve — Step 3', 'Misconception-bank entry for (fractions_addition, add_numerators, F2)'],
        ['Decide — Step 4', '{error_type: procedural, strategy: re-anchor on shared units, intent: prompt re-examination of the denominator}'],
        ['Generate — Step 5', '“You added the bottom numbers too — but the pieces need to stay the same size to add them. What are the two denominators here, and are they already the same?”'],
        ['Filter & Gate — Gate 2', 'Leakage filter: pass (no match against 5/12) · Readability gate: pass (grade 3.8)'],
    ],
    [1.9, 7.25], body_size=9, header_size=9.5,
)

# =====================================================================
# SLIDE 14 -- MODULE DESCRIPTION: architecture (1/2)  (new)
# =====================================================================
s = new_slide()
add_title(s, 'Module Description / System Design — Architecture (1/2)', 18)
add_subtitle(s, 'Eight services sit behind a single API layer, backed by two datastores split by durability need.', 0.9, size=10)
add_corner_mask(s)
add_table(
    s, 0.4, 1.55, 9.15, 3.7,
    ['Component', 'Layer', 'Role'],
    [
        ['Client', 'Presentation', 'React web app — structured step submission and streaming chat.'],
        ['API Layer', 'Gateway', 'FastAPI, async throughout — the single entry point for every request.'],
        ['Curriculum Service', 'Domain', 'Problems, step schemas, NCERT chapter metadata.'],
        ['Verification Service', 'Domain', 'Deterministic per-topic step checkers — the pipeline’s Gate 1.'],
        ['Error Classification', 'Domain', 'Buggy-rule matcher, with a closed-set LLM fallback.'],
    ],
    [2.1, 1.55, 5.5], body_size=9, header_size=9.5,
)

# =====================================================================
# SLIDE 15 -- MODULE DESCRIPTION: architecture (2/2)  (new)
# =====================================================================
s = new_slide()
add_title(s, 'Module Description / System Design — Architecture (2/2)', 18)
add_corner_mask(s)
add_table(
    s, 0.4, 1.15, 9.15, 4.0,
    ['Component', 'Layer', 'Role'],
    [
        ['Misconception Bank', 'Domain', 'Structured knowledge base, retrieval by topic + error signature.'],
        ['Dialogue Orchestrator', 'Domain', 'State machine — decide/generate, safety gates, timing policy.'],
        ['Student Model', 'Domain', 'Per-skill mastery and misconception history.'],
        ['Event / Analytics Log', 'Data', 'Every step, verdict, turn, and outcome — append-only, the research dataset. Experiment condition is assigned and persisted here from day one.'],
        ['Postgres & Redis', 'Data', 'Postgres is the durable source of truth for all of the above; Redis caches active per-step dialogue state only.'],
    ],
    [2.1, 1.55, 5.5], body_size=9, header_size=9.5,
)

# =====================================================================
# SLIDE 16 -- MODULE DESCRIPTION: responsibilities (1/2)  (new)
# =====================================================================
s = new_slide()
add_title(s, 'Module Description / System Design — Module Responsibilities (1/2)', 17)
add_corner_mask(s)
add_table(
    s, 0.4, 1.15, 9.15, 4.1,
    ['Module', 'Responsibility', 'Key implementation detail'],
    [
        ['Verification Service', 'Checks a submitted step against every reachable node in the problem’s step-graph, not just the prescribed next one.', 'Sympy symbolic equivalence + a per-topic procedural rule engine, behind one uniform verify_step() interface.'],
        ['Error Classification', 'Names the specific error, closed-set only — never a freely-generated diagnosis.', 'Pattern-matchable buggy-rule library first; LLM only picks among retrieved candidates for that (topic, step_type).'],
        ['Misconception Bank', 'Structured, versioned knowledge base of named misconceptions per topic/step-type.', 'Postgres table: bug signature, typical mindset, remediation strategy, one-shot example dialogue, source, review status.'],
    ],
    [1.85, 3.55, 3.75], body_size=8.6, header_size=9.5,
)

# =====================================================================
# SLIDE 17 -- MODULE DESCRIPTION: responsibilities (2/2)  (new)
# =====================================================================
s = new_slide()
add_title(s, 'Module Description / System Design — Module Responsibilities (2/2)', 17)
add_corner_mask(s)
add_table(
    s, 0.4, 1.15, 9.15, 4.1,
    ['Module', 'Responsibility', 'Key implementation detail'],
    [
        ['Dialogue Orchestrator', 'Runs the bounded, multi-turn Socratic conversation as an explicit state machine.', 'ErrorDetected → Explaining → AwaitingRetry → {Resolved / Explaining / Escalated}; decide-then-generate, turn-capped.'],
        ['Leakage & Readability Gates', 'Blocks any generated message before it reaches the child.', 'Value/string match against the known correct step and answer; a Flesch-Kincaid ceiling for a Class 5 reader.'],
        ['Event / Analytics Log', 'Records the full pipeline trace of every submission — the research dataset itself.', 'Structured JSON logging: step, verdict, error type, turn count, resolution, escalation, experiment condition.'],
    ],
    [1.85, 3.55, 3.75], body_size=8.6, header_size=9.5,
)

# =====================================================================
# SLIDE 18 -- MODULE DESCRIPTION: tech stack + compliance  (new)
# =====================================================================
s = new_slide()
add_title(s, 'Module Description / System Design — Technology Stack', 19)
add_corner_mask(s)

add_title(s, 'Backend & Data', 12, top=1.15, left=0.5, width=4.3, height=0.3)
box = s.shapes.add_textbox(Inches(0.5), Inches(1.55), Inches(4.3), Inches(0.9))
tf = box.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; r = p.add_run()
r.text = 'Python · FastAPI (async) · sympy · PostgreSQL + Alembic · Redis · Docker Compose'
set_run_style(r, BODY_FONT, 10.5)

add_title(s, 'LLM, Frontend & CI', 12, top=1.15, left=5.1, width=4.3, height=0.3)
box = s.shapes.add_textbox(Inches(5.1), Inches(1.55), Inches(4.3), Inches(0.9))
tf = box.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; r = p.add_run()
r.text = 'Groq API (llama-3.3-70b-versatile) behind a provider-agnostic client · React (streaming chat UI) · ruff · mypy · pytest · eslint · vitest'
set_run_style(r, BODY_FONT, 10.5)

box = s.shapes.add_textbox(Inches(0.5), Inches(2.65), Inches(8.9), Inches(0.85))
tf = box.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; r = p.add_run()
r.text = ('Groq, not a direct frontier-model API — a deliberate reliability tradeoff. Structured-output support was '
          'verified before committing, and the deterministic verifier + closed-set classification carry more weight '
          'precisely because open-weight models are flagged in the literature as weaker at open-ended diagnosis.')
set_run_style(r, BODY_FONT, 9.5)
p2 = tf.add_paragraph(); p2.space_before = Pt(6)
r2 = p2.add_run()
r2.text = ('Structured, math-aware step input — never free-text math parsing — sidesteps an entire class of '
           'notation-ambiguity bugs for very little research value.')
set_run_style(r2, BODY_FONT, 9.5)

warn = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(3.75), Inches(8.9), Inches(1.55))
warn.fill.solid(); warn.fill.fore_color.rgb = RGBColor(0xFB, 0xEE, 0xEE)
warn.line.color.rgb = RGBColor(0xE0, 0x8A, 0x8A); warn.line.width = Pt(0.75)
warn.shadow.inherit = False
tf = warn.text_frame; tf.word_wrap = True
tf.margin_left = Inches(0.25); tf.margin_top = Inches(0.15)
p = tf.paragraphs[0]; r = p.add_run()
r.text = 'Compliance flag — not an afterthought'
set_run_style(r, TITLE_FONT, 12, None, RGBColor(0xB0, 0x30, 0x30))
p2 = tf.add_paragraph(); p2.space_before = Pt(6)
r2 = p2.add_run()
r2.text = ('This system will handle data from children under 18 in India. The DPDP Act 2023 + DPDP Rules 2025 '
           '(Rule 10) require verifiable parental consent and restrict behavioral tracking of children’s data. '
           'Qualified legal guidance is needed before any real student data is collected, even in a small pilot.')
set_run_style(r2, BODY_FONT, 9.5, None, GRAY)

# =====================================================================
# SLIDE 19 -- NEXT STEPS  (clone of template slide 7)
# =====================================================================
s = duplicate_slide(prs, 7)
set_text(shape_by_name(s, 'Text 0'), 'Next Steps — From Specified Pipeline to Pilot-Ready System', TITLE_FONT, 20)

set_text(shape_by_name(s, 'Text 2'), '🔍 Phase 1 — Verify', TITLE_FONT, 13.5)
set_text(shape_by_name(s, 'Text 3'),
         'Complete the pilot topic. Finish golden-regression and end-to-end testing on the fractions topic slice before extending to further chapters.',
         BODY_FONT, 10)

set_text(shape_by_name(s, 'Text 5'), '🧱 Phase 2 — Extend', TITLE_FONT, 13.5)
set_text(shape_by_name(s, 'Text 6'),
         'Grow topic coverage chapter by chapter, reusing the verifier interface and misconception-bank schema. Cluster novel LLM-flagged errors for human triage before any are promoted into the trusted taxonomy.',
         BODY_FONT, 10)

set_text(shape_by_name(s, 'Text 8'), '⚖️ Phase 3 — Study & Comply', TITLE_FONT, 13.5)
set_text(shape_by_name(s, 'Text 9'),
         'Obtain compliance sign-off and a parental-consent flow, then run the three-condition study: immediate interruption vs. delayed feedback vs. no-intervention control.',
         BODY_FONT, 10)

set_text(shape_by_name(s, 'Text 10'), 'Outcome Measures', TITLE_FONT, 13.5, None, DARK)
set_text(shape_by_name(s, 'Text 11'),
         'Same error recurring on later problems · Time-to-mastery · Retention after a 1-week delay · Engagement: time-on-task and abandonment rate.',
         BODY_FONT, 10.5)

set_text(shape_by_name(s, 'Text 13'),
         'The build sequence is the research plan — every phase produces both a working system and a dataset for the eventual study.',
         BODY_FONT, 10.5, None, RGBColor(0, 0, 0))

# =====================================================================
# SLIDE 20 -- VISION / BIGGER PICTURE  (clone of template slide 9)
# =====================================================================
s = duplicate_slide(prs, 9)
set_text(shape_by_name(s, 'Text 0'), 'The Bigger Picture — From One Topic to a Personal Tutor for Every Learner', TITLE_FONT, 15.5)

set_text(shape_by_name(s, 'Text 1'), 'Immediate Proof', TITLE_FONT, 6.5)
set_text(shape_by_name(s, 'Text 2'),
         'A working, tested pipeline that demonstrably helps Class 5 students master fractions — proof that point-of-error, misconception-aware tutoring works in practice.',
         BODY_FONT, 5.5)

set_text(shape_by_name(s, 'Text 3'), 'Research Contribution', TITLE_FONT, 6.5)
set_text(shape_by_name(s, 'Text 4'),
         'The first system combining real-time step-level detection, deterministic grounding, closed-set misconception diagnosis, and safety-gated Socratic dialogue.',
         BODY_FONT, 5.5)

set_text(shape_by_name(s, 'Text 5'), 'Research Output', TITLE_FONT, 6.5)
set_text(shape_by_name(s, 'Text 6'),
         'A three-condition RCT comparing immediate interruption, delayed feedback, and no-intervention control — designed in from day one, not retrofitted later.',
         BODY_FONT, 5.5)

set_text(shape_by_name(s, 'Text 7'), 'Long-Term Vision', TITLE_FONT, 6.5)
set_text(shape_by_name(s, 'Text 8'),
         'A patient, attentive personal tutor — not an answer machine — that scales chapter by chapter, subject by subject, to build a strong foundation for every learner.',
         BODY_FONT, 5.5)

# =====================================================================
# SLIDE 21 -- DISCUSSION  (new, closing slide)
# =====================================================================
s = new_slide()
add_corner_mask(s)
box = s.shapes.add_textbox(Inches(0.7), Inches(2.0), Inches(8.5), Inches(1.0))
tf = box.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; r = p.add_run()
r.text = 'Discussion'
set_run_style(r, TITLE_FONT, 30, None, DARK)

box = s.shapes.add_textbox(Inches(0.7), Inches(2.85), Inches(8.5), Inches(0.7))
tf = box.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; r = p.add_run()
r.text = 'Questions on the problem framing, the literature synthesis, the methodology, or the system design are welcome.'
set_run_style(r, BODY_FONT, 13, None, GRAY)

box = s.shapes.add_textbox(Inches(0.7), Inches(4.9), Inches(8.5), Inches(0.5))
tf = box.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; r = p.add_run()
r.text = 'StudyHelp — Project Review · Arnav Mendiratta, Aryan Mehesare, Sudhansh Goyal · Faculty Guide: Jegannathan L'
set_run_style(r, BODY_FONT, 10, None, GRAY)

# =====================================================================
# Remove the 10 original template slides (now duplicated/superseded)
# =====================================================================
for _ in range(10):
    delete_slide(prs, 0)

prs.save(OUT)
print(f"Saved {OUT} with {len(prs.slides)} slides")
