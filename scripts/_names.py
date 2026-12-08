import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import agentic as AG
import research_data as R
print("ORIGINAL:", " | ".join(x[0] for x in R.SHORT))
print("AGENTIC:", " | ".join(x[0] for x in AG.A))
print("REJECTED:", " | ".join(x[0] for x in R.REJECTED))
