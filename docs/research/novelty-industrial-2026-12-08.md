# Novelty for an industrial arm: the video → action library → program approach (2026-12-08)

The owner's question: the work "won't stay hobby level", the next step is a larger industrial arm, so is the approach
novel there? A research agent reviewed papers, vendor products and standards. I checked that the ten key arXiv IDs
exist with matching titles, through the arXiv API. I read the abstracts of the four closest: RESET, Agentic RSR,
ACE-CaP-0 and CaTS. Vendor and standards items come from the agent's reads of the pages it lists, or from search
snippets where marked. Numbers are the authors' or vendors' own.

## Answer

- **As research, the method is not novel, and is less so for an industrial arm than for the SO-101.**
  - RESET (arXiv 2611.31894, Nov 2026) covers almost our whole chain:
    - one real demonstration, a simulated world rebuilt from it, and a frozen, read-only success criterion;
    - LLM-evolved, readable skill code, deployed frozen with no LLM calls at run time;
    - 97 % success in simulation on unseen layouts, and 80 % over 280 real trials on 4 robots.
  - Agentic RSR (2610.10479), ACE-CaP-0 (2611.16872) and CaTS (2611.38632) cover the rest:
    - video to MuJoCo to a coding agent, moving from ground-truth poses to camera input;
    - frozen programs, 221/240 real;
    - one RGB-D demo compiled into a program with tactile checks.
- **Our "sensorless contact" angle is lost** on an industrial arm, which has F/T sensing or joint torques.
  ForceHarness (2611.21099) already estimates force from joint torques on a Franka.
- **What may still be ours** (my judgement, not established):
  1. **A product gap, medium confidence.** No vendor product found goes from a video to a qualified program:
     - KUKA iiQWorks.Copilot, the ABB RobotStudio AI Assistant, FANUC with NVIDIA, Siemens Process Simulate
       Copilot and Wandelbots NOVA turn language into code;
     - they leave validation to the user, in a digital twin;
     - ABB says its assistant "cannot program a robot entirely by itself".
  2. **An acceptance report for AI-written programs, medium confidence.** Randomised simulation with ground truth kept
     from inference, and the trial count planned against the customer's acceptance target:
     - NVIDIA's GB300 tray-assembly customer set ≥ 99.5 %; NVIDIA reached 90-95 % and over 95 %, so missed it;
     - automotive part approval (PPAP) runs at least 300 consecutive parts (search snippet).

     Nobody found reports confidence bounds against such targets. Our ground-truth leak case shows why a separated
     harness matters.
  3. **Frozen, readable programs, medium confidence, needs a legal check.** With no learning at run time, the
     program may stay outside the EU Machinery Regulation's (2023/1230, applies from 20 January 2027) category of
     safety components that "keep changing their behaviour" through machine learning. It also runs inside the safety
     envelope the robot controller already enforces.
  4. **The measured finding that the video's numbers do not carry success, medium-low confidence.** No paper with
     this ablation was found. But:
     - CaTS reports the opposite on tactile tasks: removing the demo prior dropped stage success from 80 % to 40 %
       in simulation;
     - it is three tasks on one library;
     - it must be re-tested on F/T industrial tasks, where force profiles or cycle time may depend on the demo.

## What our numbers support

| Result | Supports |
|---|---|
| 195/200 slot (two fresh ranges) | 95 % interval 94.3-98.9 %: below a 99.5 % target |
| 100/100 pour | ≥ 97.0 % (one-sided 95 %) |
| Showing ≥ 99.5 % at 95 % confidence | about 600 trials with no failure (rule of three: 3 / 0.005) |

**Sim-to-real loss:**
- Agentic RSR: real success was 80 % of simulation success.
- RESET: 97 % in simulation, 80 % real.

So a simulation qualification is a filter, not a certificate.

## Claims

**Safe:**
- "Frozen, readable programs on a documented action library; inference never reads ground truth, and the test
  harness enforces it."
- "Randomised-simulation results on held-out seeds, with confidence intervals (MuJoCo, SO-101)."
- "Within our three tasks, replacing every video-derived number with a generic value left success unchanged."
- "The same method family as NVIDIA's busbar assembly (pose estimation, motion primitives, compliance). The open
  problem is the gap from about 95 % to 99.5 %."

**Avoid:**
- "First video-to-program" or "first LLM industrial programming".
- "Industrial-grade" or any 99.x % claim: no real-robot data, and the 195/200 upper bound is below 99.5 %.
- "Qualified in simulation = qualified on the floor".
- "ISO 10218 compliant" or "certified": safety is assessed per application, and ISO 10218-1/-2:2025 now include
  ISO/TS 15066.
- "The video is needed for success": our own ablation contradicts it.

## Recommendation

Position the industrial version as engineering and product, not as a research first. The selling point:
- a task program from a demonstration plus a library;
- an auditable acceptance report: randomised simulation with ground truth separated, a trial count planned for the
  customer's target, and confidence bounds;
- the program frozen and readable.

The research contribution that may be open needs real-arm data:
1. how much the demonstration's numbers matter on F/T tasks;
2. how far simulation qualification predicts real acceptance runs (sim-to-real ratio with intervals).

**Hypotheses, each with the experiment that would falsify it:**
- "Video numbers do not drive success on F/T tasks": run the generic-numbers ablation on an F/T insertion task.
- "Sim qualification at n trials predicts real first-pass yield within its interval": paired sim and real runs of
  the same frozen program.

## Sources

**arXiv, checked to exist with matching titles:**
- RESET 2611.31894; Agentic RSR 2610.10479; ACE-CaP-0 2611.16872; CaTS 2611.38632; ForceHarness 2611.21099;
- ABB RAPID generation with simulation-based correction via MCP 2608.21417;
- Chain-of-Modality 2504.13351; LLM4Robot-Bench 2610.34527; "When the World Is the Test Suite" 2611.22291;
- IROSA 2603.03897.

**Earlier review:** `novelty-action-library-2026-12-08.md` (CaP-X 2603.22435, SO-101 Bench, FORCA, Contact Harness).

**Vendor and other sources, from the agent's reads:**
- KUKA: kuka.com future-production AI page; Microsoft customer story 24526.
- FANUC: fanucamerica.com press release (Mar 2026).
- Siemens: Tecnomatix blog (May 2026).
- Wandelbots blog.
- NVIDIA: developer blog "The machines that make the machines" (Oct 2026); CoRL post (Nov 2026).
- Sanctuary AI: The Robot Report (Jun 2026).
- EU Machinery Regulation: UL summary.
- ABB: AI Assistant news item 129285 (search snippet only).
