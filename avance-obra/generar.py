"""Genera las fotos de ejemplo (días 1, 5 y 10), el modelo .glb y, con --prueba N, N fotos al azar para medir aciertos."""
import json, random, subprocess, sys, tempfile
from pathlib import Path
import obra as O
AQUI = Path(__file__).parent
(AQUI / "fotos").mkdir(exist_ok=True)
t = [{"glb": str(AQUI / "web" / "obra.glb")}] + [dict(salida=str(AQUI / "fotos" / f"dia{d}.jpg"), estado=e, camara=O.CAMARA, semilla=d) for d, e in O.REAL.items()]
if "--prueba" in sys.argv:
    n = int(sys.argv[sys.argv.index("--prueba") + 1]); d = AQUI / "prueba"; d.mkdir(exist_ok=True); R = random.Random(2026); t = []
    for i in range(n):
        est = {e["id"]: R.choice(list(O.ETAPAS[e["tipo"]])) for e in O.ELEMENTOS if e["tipo"] != "oculto"}
        c = dict(O.CAMARA, pos=[O.CAMARA["pos"][0] + R.uniform(-.9, 1.6), O.CAMARA["pos"][1] + R.uniform(-.7, .7), O.CAMARA["pos"][2] + R.uniform(-.8, .8)])
        t.append(dict(salida=str(d / f"{i:02}.jpg"), estado=est, camara=c, semilla=100 + i))
    (d / "verdad.json").write_text(json.dumps(t, indent=1))
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
    json.dump(t, f)
r = subprocess.run(["blender", "-b", "--python-exit-code", "1", "-P", str(AQUI / "blender_fotos.py"), "--", f.name], capture_output=True, text=True)
print((r.stdout + r.stderr)[-1500:] if r.returncode else f"listo: {len(t)} trabajos"); sys.exit(r.returncode)
