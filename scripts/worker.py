import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cutbrio.jobs import worker
worker(sys.argv[1],sys.argv[2:])
