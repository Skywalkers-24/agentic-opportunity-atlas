# Public data only: sparse, shallow clone of cal.com's Prisma migrations folder (no account needed).
_SR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$_SR/spikes"
{
.venv-spike/bin/pip install -q squawk-cli &&
.venv-spike/bin/squawk --version &&
rm -rf calcom && git clone --depth 1 --filter=blob:none --sparse https://github.com/calcom/cal.com.git calcom &&
cd calcom && git sparse-checkout set packages/prisma/migrations && git --no-pager log -1 --format='%H %cI' &&
ls packages/prisma/migrations | wc -l
} > "$_SR/logs/run_squawk_setup.log" 2>&1 < /dev/null
echo "DONE $?" >> "$_SR/logs/run_squawk_setup.log"
