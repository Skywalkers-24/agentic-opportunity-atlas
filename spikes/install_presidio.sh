# Separate venv so the research environment stays minimal. Public packages only.
_SR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$_SR/spikes"
{
python3.12 -m venv .venv-spike &&
.venv-spike/bin/pip install -q "presidio-analyzer>=2.2,<3" spacy &&
.venv-spike/bin/python -m spacy download en_core_web_sm &&
.venv-spike/bin/python -c "import presidio_analyzer, spacy; print('presidio', presidio_analyzer.__version__ if hasattr(presidio_analyzer,'__version__') else 'ok')"
} > "$_SR/logs/run_presidio_install.log" 2>&1 < /dev/null
echo "DONE $?" >> "$_SR/logs/run_presidio_install.log"
