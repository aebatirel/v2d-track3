#!/bin/bash
# WiLoR + HACO on the 20 Track 3 EVAL colour videos (ego_cam_a), for the GT-free held-out Franka check F6c
# (docs/research/grasp-vision-2026-12-03/stepF6c_prereg.md, written before any eval rollout). Owner go-ahead 2026-12-06
# 14:29 UTC ("Go ahead", about $1). Only videos are read; eval episodes have no ground truth.
# Outputs: /content/results/gcp_p1_mano_eval/ -> HF store runs/<run_id>/results/gcp_p1_mano_eval/. Launch with SETUP=none.
MANO_SPLIT=evaluation exec bash /content/v2d-track3/ops/jobs/gcp_p1_mano.sh
