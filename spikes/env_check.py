import shutil, subprocess, sys
for b in ["redis-server", "docker", "podman"]:
    print(b, shutil.which(b))
r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "fakeredis", "rq"], capture_output=True, text=True)
print("pip", r.returncode, r.stderr[-300:])
import fakeredis, rq
print("fakeredis", fakeredis.__version__, "rq", rq.__version__)
