# Milestone 6: the one check on fresh scenes (seed base + 300 to + 319), smooth6.py frozen; waits for dev_rest.sh.
cd "$(dirname "$0")/../.."
while pgrep -f results/m6/dev_rest.sh > /dev/null; do sleep 5; done
sha256sum smooth6.py run_trials6.py lib5/__init__.py > results/m6/fresh1.sha256
bash gates6.sh smooth fresh1 300 > results/m6/fresh1_smooth.txt 2>&1
bash gates6.sh kit fresh1 300 > results/m6/fresh1_kit.txt 2>&1
