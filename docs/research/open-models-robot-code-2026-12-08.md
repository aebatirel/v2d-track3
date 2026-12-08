# Open-weight models for writing the robot task programs (review, 2026-12-08)

**Question (owner):** which open models suit writing the pour, lid and slot programs on the action library? Can they
run on edge hardware next to an arm, in view of a later industrial arm?

**Method:**
- A focused web review of model cards, vendor reports, independent leaderboards and robot-code papers, by a research
  subagent.
- I spot-checked licences and parameter counts against the Hugging Face API. All four checked match: Qwen4-35B-A3B,
  Qwen3.8-27B, Inkling-2-Mini, GLM-5.3-Flash.
- **Source labels:**
  - [vendor]: the model maker's own figure;
  - [AA]: Artificial Analysis, independent, model pages read 2026-12-08;
  - [LB]: LiveBench, independent, November 2026 data;
  - [est]: an estimate, not measured.

**Main caveat:**
- No robot-code benchmark tests any of the edge-class models below. The ranking is an inference from coding and
  agentic benchmarks.
- Our own test (`so101-viz v2d_demo/llm_test`) is what measures it for these tasks.
- The official SWE-bench leaderboard has no entries after February 2026.

## Edge-class: one 24-48 GB GPU, or Jetson Orin 64 / Thor 128, at 4-bit

| # | OpenRouter id | params total / active | 4-bit memory | licence | key numbers | note |
|---|---|---|---|---|---|---|
| 1 | `qwen/qwen4-35b-a3b` | 35B / 3B, plus a 20B n-gram table (57B in the weights, checked) | Q4_K_M 33-35 GB; about 22 GiB peak with the n-gram table on SSD (llama.cpp) | Apache-2.0 (checked) | AA index 25, the highest small model; Terminal-Bench 4.1 21.2 % [AA]; LiveBench coding 77.8 [LB] | Best independent coding numbers in the class. Released 2026-12-04; nothing found yet on Jetson/TensorRT. Very verbose (AA: 175M tokens against a 96M median). |
| 2 | `qwen/qwen3.8-27b` | 27.8B dense (checked) | 16-19 GB, fits a 24 GB GPU | Apache-2.0 (checked) | LiveCodeBench v6 90.3, Terminal-Bench 2.1 73.0, ERQA (embodied reasoning) 65.5 [vendor]; AA index 20, Terminal-Bench 4.1 5.6 % [AA]; LiveBench coding 69.3 [LB] | The most mature tooling. Its predecessor, Qwen3.6-27B (same layout), ran at 52 tok/s on Jetson Thor at NVFP4 (NVIDIA, 2026-09-16). That this carries over to 3.8 is an inference. |
| 3 | `thinkingmachines/inkling-2-mini` | 26.4B / 3.4B (checked) | checkpoint about 20 GB; the card recommends ≥ 32 GB | Apache-2.0 (checked) | SWE-bench Verified 79.2, Terminal-Bench 2.1 71.6 [vendor]; AA index 20 [AA]; LiveBench coding 59.0 [LB] | Its card warns about long reasoning loops. |
| 4 | `qwen/qwen3.8-flash` | 125B / 6B, plus a 51B n-gram table | about 64 GB: Thor or DGX Spark, not a 48 GB GPU | Qwen Community License, so check the commercial terms | AA index 28, Terminal-Bench 2.1 86.1 % [AA]; ERQA 72.3 [vendor] | The strongest model that fits on Jetson Thor. |
| 5 | `nvidia/nemotron-3.5-super-vl:free` | 120B / 12B | about 65 GB [est]; NVFP4 on one DGX Spark [vendor] | OpenMDW-1.1 | SWE-bench Verified 71.1 [vendor]; AA index 14 [AA] | Free to test. |
| 6 | `google/gemma-4-31b-it:free` | 31B dense | about 17 GB [est] | Apache-2.0 | AA index 4, Terminal-Bench 4.1 0 % [AA]; last of 16 open models on LiveBench coding, 20.3 [LB] | A weak free baseline. |
| 7 | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | 30B / 3B | 21 GB at NVFP4 | NVIDIA open | no coding scores published | The only one with Jetson Thor support stated on its card. Expect it to be weak. |

## Server-class open: several GPUs, for an on-prem server

| OpenRouter id | params total / active | memory, 4-bit | licence | key numbers | note |
|---|---|---|---|---|---|
| `moonshotai/kimi-k3.1-pro` | 2.8T / 104B | about 1.5 TB [est] | custom | AA index 47, the top open model; Terminal-Bench 4.1 68.2 % [AA] | The open upper bound. Output costs $8.10 per M tokens. |
| `deepseek/deepseek-v4.1-flash-1017` | 552-763B / 16B | 300-400 GB [est] | MIT | AA index 32, Terminal-Bench 4.1 32.3 % [AA] | The cheapest, at $0.02 / $0.20 per M tokens. |
| `z-ai/glm-5.3-flash` | 321B / 18B (checked) | about 180 GB, two 96 GB GPUs [est] | MIT (checked) | AA index 28, Terminal-Bench 2.1 84.3 % [AA]; SWE-bench Verified 79.1 (NVIDIA) | The smallest strong server model. |

`z-ai/glm-5.4` has no public weights yet (Hugging Face 401), so it is not counted as open.

## Robot-code evidence

- **CaP-X**, arXiv 2603.22435 (ICML 2026), 12 models:
  - Closed models consistently beat open ones.
  - Text execution feedback over several turns helps every model. Raw images hurt; text descriptions of the images
    help.
  - Success drops as high-level primitives are removed. No model matched human-written programs zero-shot; the best
    average was just over 30 %.
  - RL fine-tuning (CaP-RL) took Qwen2.5-Coder-7B from about 20 % to 72 % in sim and 76-84 % on a real Franka.
- **CodeActionBench**, arXiv 2609.33807, 25 dual-arm code-as-action tasks:
  - GPT-6 Astra 73.3 %, Opus 5 49.3 %. The only open model, Kimi K3, got 12 % (9/75).
  - Failure modes: spatial misalignment, losing the object, false claims of success.
- **CaAP**, arXiv 2611.40563: keeping lessons and reusable tools from earlier attempts lifted LIBERO-PRO from 18.0 %
  to 53.9 % zero-shot, and to 73.1 % after 15 trials. This is relevant to our 5-round revision loop.
- **Ro-SLM**, arXiv 2604.10929: a fine-tuned Llama-3.1-8B on a drone code API scored 97.7 % on simple tasks and
  about 70 % on complex ones, comparable to o4-mini. So fine-tuning a small model on our API is a fallback.

## What this means for the project (inference)

- **Our setting favours models more than general robot-code benchmarks do.** We give a narrow, high-level API
  (CaP-X: success rises with primitives), text feedback over 5 rounds, and no raw images. So edge-class models may
  do better here than on CodeActionBench. That is a hypothesis, and our test measures it.
- **For an industrial deployment:**
  - Qwen3.8-27B is the safest edge choice today: dense, Apache-2.0, proven Thor path for its predecessor.
  - Qwen4-35B-A3B is the strongest on paper, but new.
  - Qwen3.8-Flash is the strongest that fits on a Thor, but check its licence.
- **If no edge model writes working programs,** the evidence points to two options:
  - fine-tuning a small model on our API and task traces (CaP-RL, Ro-SLM);
  - keeping a library of verified programs that the model adapts (CaAP).

## Sources

- https://huggingface.co/Qwen/Qwen4-35B-A3B
- https://artificialanalysis.ai/models/qwen4-35b-a3b
- https://sebastianraschka.com/blog/2026/good-morning-qwen4.html
- https://huggingface.co/thinkingmachines/Inkling-2-Mini
- https://developer.nvidia.com/blog/tensorrt-edge-llm-completes-the-mlperf-edge-agentic-benchmark-6-4x-faster-on-jetson-agx-thor/
- https://arxiv.org/abs/2603.22435
- https://arxiv.org/abs/2609.33807
- https://arxiv.org/abs/2611.40563
- https://arxiv.org/abs/2604.10929
