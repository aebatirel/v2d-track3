#!/bin/bash
# The weights stage of ops/jobs/gcp_p1_mano.sh, run by hand on box 64097161 (2026-12-04): same commands and sha256 checks;
# only the MANO download differs (one file per `hf download` call: with two names the CLI lists the whole store repo,
# which stalled). Weight files were prefetched by prefetch_weights.sh.
set -e -o pipefail
W=/content/WiLoR; H=/content/HACO
{ [ -d $W ] && [ -d $H ]; } || exit 3
mkdir -p /content/mano/weights && cp /content/mano_single/weights/MANO_RIGHT.pkl /content/mano_single/weights/MANO_LEFT.pkl /content/mano/weights/
mkdir -p $W/mano_data $W/pretrained_models
cp /content/mano/weights/MANO_RIGHT.pkl $W/mano_data/
echo '3e97aafc7dd08d883a4cc5a027df61fdb6fda6136dbd1319405413862ada6bb2  /content/wilor_w/pretrained_models/wilor_final.ckpt' | sha256sum -c
echo '5ef3df44e42d2db52d4ffe91f83a22ce9925e2acc9abebf453f2c5d22e380033  /content/wilor_w/pretrained_models/detector.pt' | sha256sum -c
mv /content/wilor_w/pretrained_models/wilor_final.ckpt /content/wilor_w/pretrained_models/detector.pt $W/pretrained_models/
echo '3f1c01e1c99c42228a621e1f463eb7630ecc050b94cc2630c94dd83d8aad1a85  /content/haco_w/NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt' | sha256sum -c
echo '5e7c9fc17cd89e6607b8f5bf89dba5b8deb68d994d4891ec3c40910b4dcc663a  /content/haco_w/demo/data/base_data.tar.gz' | sha256sum -c
mkdir -p $H/data && tar -xzf /content/haco_w/demo/data/base_data.tar.gz -C $H/data
rm /content/haco_w/demo/data/base_data.tar.gz
mkdir -p $H/data/base_data/human_models/mano
for s in RIGHT LEFT; do
  [ -s $H/data/base_data/human_models/mano/MANO_$s.pkl ] && echo "HACO base_data has MANO_$s.pkl" \
    || cp /content/mano/weights/MANO_$s.pkl $H/data/base_data/human_models/mano/
done
ls $H/data/base_data $H/data/base_data/human_models/mano $H/data/base_data/pretrained_models/hamer
du -sh $W/pretrained_models $H/data/base_data /content/haco_w
echo WEIGHTS-MANUAL-OK
