# Is the action library / task-program approach novel? (2026-12-08)

Owner's question after the action library (so101-viz `v2d_demo/actions/`, `programs/`). Review by a research agent,
from arXiv abstracts and project pages, mostly abstract-level reads. I then checked that ten of the 2026 arXiv IDs
exist with matching titles (arXiv API). I read the abstracts of the four most relevant: CaP-X, SO-101 Bench, FORCA
and Contact Harness.

## Answer

The approach is not novel; its setting and one result may be. LLM-written robot programs against a documented
perception/control API is the established "code as policies" line (2022 onward). Comparing model tiers on such code,
with ground truth kept from inference, has been done systematically in 2026. What looks under-explored:
- contact-rich tasks (insertion with jam detection and search, pouring, lid off/on) on a sensorless 5-DOF hobby arm;
- the ablation showing that the video-derived numbers do not drive success.

## Closest work

| Work | What it does | Difference from ours |
|---|---|---|
| Code as Policies 2022 (2209.07753); ProgPrompt (2209.11302); ChatGPT for Robotics (Microsoft 2023); Instruct2Act (2305.11176) | LLM writes Python against perception and control APIs; API documented for the LLM | The core idea; pick-and-place, no contact skills |
| **CaP-X** 2026 (2603.22435), abstract checked | Benchmarks 12 models writing robot code at several abstraction levels; success rises with human-crafted abstractions and falls as they are removed; agentic test-time compute closes part of the gap; sim and real | Almost exactly our planned tier test. Robosuite, LIBERO and BEHAVIOR tasks, not sensorless contact tasks |
| CodeActionBench 2026 (2609.33807); ALRM 2026 (2601.19510); RoboScript (2402.14623) | Code-as-policy benchmarks: shared API, hidden outcome verifier, many LLMs | Separation of ground truth and model comparison already done |
| **SO-101 Bench** 2026 (2610.36420), abstract checked | Isaac Lab twin of the SO-101; the sim ranking of 9 policies matched the real arm. An LLM agent that writes code but hands grasping to a learned policy scores 83.2% | Same arm, LLM-written code; spatial pick-and-place, no contact tasks |
| **FORCA** 2026 (2610.31841), **Contact Harness** 2026 (2611.29377), abstracts checked | Coding/VLM agents for contact-rich tasks (insertion over 15 connector types at 90.7%, wiping, peeling) | Need wrist force/torque sensing and Franka- or Rokae-class arms; ours has encoders only |
| GPT-4V for Robotics (Wake et al. 2311.12015); LfO (2008.01513) | One human video becomes a task plan plus affordance parameters for predefined skills | Closest to our video step; no test of whether the parameters matter |
| Demo2Code (2305.16744); RoboPro (2501.04268); NeSyCR (2603.18495); MoCaP (2610.20998); SeeDo (2410.08792) | A demonstration or video is turned into code or a plan | The program is generated from the video; ours is written, and the video gives numbers |
| DITTO (2403.15203); ORION (2405.20321); Robot See Robot Do (2409.18121); Human2Sim2Robot (2504.12609); DexAgent (2609.35318) | Object or part trajectories from one video, warped or used for RL | Transfer trajectories or learn policies |
| GenSim, RoboGen, Eureka, RoboTwin 2.0 | LLM writes simulation tasks, demo code or rewards | Aimed at data or rewards |
| SkiROS2 (2306.17030); Pedersen et al. 2016; NeuralActuator (RSS 2026) | Skills with pre- and post-condition checks; sensorless force estimation on the SO-101 | Encoder checks and failure-reporting skills are known |

## Claims

**Safe:**
- "Code-as-policy extended to sensorless, contact-rich tasks on an SO-101, in simulation, with inference separated
  from ground truth."
- "Replacing the video-derived numbers by generic ones did not change success on our three tasks." Measured.
- "Reference programs score 100/98/99 out of 100 randomised seeds."

**Avoid:**
- Any "first" for:
  - LLM-written robot programs;
  - an LLM-facing action library;
  - video-to-program;
  - model-tier comparison;
  - SO-101 code generation;
  - sensorless compliance.
- "Learned from one video" as the reason for success: our own ablation contradicts it.
- Real-robot or general claims: MuJoCo only, three tasks.

## Consequence for the planned LLM tier test

CaP-X has done the general version. Ours would answer a narrower, practical question: which model can write these
contact tasks on this arm from `API.md`. Its value is engineering (choosing a model, measuring the cost per working
program), not a research first. A research angle that may be open: how far down the abstraction ladder (CaP-X's
finding) a model can go on sensorless contact tasks, e.g. with and without `insert`, `grasp` and `relax` in the
library.
