"""Arma la obra en Blender y saca las fotos de ejemplo y el modelo .glb.
   blender -b -P blender_fotos.py -- trabajo.json   (trabajo: [{salida, estado, camara, semilla}], o {"glb": ruta})"""
import json, random, sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).parent))
import obra as O

trabajo = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text())


def mat(n, color, rug=.7, metal=0, ruido=0, escala=8, vidrio=False):
    m = bpy.data.materials.new(n); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rug; b.inputs["Metallic"].default_value = metal
    if vidrio:
        b.inputs["Transmission Weight"].default_value = .85; b.inputs["Roughness"].default_value = .05
    if ruido:
        co = nt.nodes.new("ShaderNodeTexCoord"); t = nt.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = escala; t.inputs["Detail"].default_value = 8
        r = nt.nodes.new("ShaderNodeMapRange"); r.inputs["To Min"].default_value = 1 - ruido; r.inputs["To Max"].default_value = 1 + ruido
        v = nt.nodes.new("ShaderNodeVectorMath"); v.operation = "SCALE"; v.inputs[0].default_value = color
        nt.links.new(co.outputs["Object"], t.inputs["Vector"]); nt.links.new(t.outputs["Fac"], r.inputs["Value"])
        nt.links.new(r.outputs["Result"], v.inputs["Scale"]); nt.links.new(v.outputs["Vector"], b.inputs["Base Color"])
    return m


def caja(c, m, nombre="caja"):
    x0, y0, z0, x1, y1, z1 = c
    v = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(v, [], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    o = bpy.data.objects.new(nombre, me); o.data.materials.append(m); bpy.context.collection.objects.link(o)
    return o


def tabique(c, etapa, M):
    x0, y0, z0, x1, y1, z1 = c
    eje = 0 if x1 - x0 > y1 - y0 else 1
    a, b = (x0, x1) if eje == 0 else (y0, y1)

    def tramo(p, q, zz0, zz1, margen=0.0):
        return [p, y0 + margen, zz0, q, y1 - margen, zz1] if eje == 0 else [x0 + margen, p, zz0, x1 - margen, q, zz1]
    if etapa == "estructura":
        caja(tramo(a + .002, b - .002, z0 + .002, z0 + .04, .018), M["metal"]); caja(tramo(a + .002, b - .002, z1 - .04, z1 - .002, .018), M["metal"])
        p = a
        while p < b - .02:
            caja(tramo(p, p + .04, z0, z1, .02), M["metal"]); p += .40
        caja(tramo(b - .041, b - .001, z0, z1, .021), M["metal"])
    else:
        caja(c, M["placa" if etapa == "placa" else "pintura"])
        if etapa == "placa":                                   # huinchas de junta a la vista
            p = a + 1.2
            while p < b - .1:
                caja(tramo(p - .04, p + .04, z0, z1 + .002, -.003), M["junta"]); p += 1.2
            for h in (1.3,):
                if z1 - z0 > 2:
                    caja(tramo(a + .003, b - .003, h - .03, h + .03, -.002), M["junta"])


def escena(estado, cam, semilla):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    R = random.Random(semilla or 0); s = bpy.context.scene
    M = dict(muro=mat("muro", (.62, .58, .50), .85, 0, .10, 3), radier=mat("radier", (.27, .26, .25), .9, 0, .35, 2.5), suelo=mat("suelo", (.20, .17, .14), .95, 0, .3, 1.5),
             metal=mat("metal", (.62, .64, .67), .35, .9), placa=mat("placa", (.50, .52, .53), .9, 0, .05, 5), junta=mat("junta", (.80, .79, .74), .9),
             pintura=mat("pintura", (.86, .86, .84), .55), madera=mat("madera", (.36, .18, .08), .5, 0, .25, 4), vinilo=mat("vinilo", (.48, .30, .16), .45, 0, .18, 6),
             pvc=mat("pvc", (.9, .9, .9), .4), vidrio=mat("vidrio", (.55, .75, .80), .05, vidrio=True), carton=mat("carton", (.42, .27, .13), .9, 0, .1), azul=mat("azul", (.05, .15, .45), .5), amarillo=mat("amarillo", (.75, .45, .02), .5))
    caja([-30, -30, -.3, 30, 30, -.12], M["suelo"]); caja([-.15, -.15, -.12, O.ANCHO + .15, O.FONDO + .12, 0], M["radier"])
    for c in O.EXISTENTE:
        caja(c, M["muro"], "existente")
    for e in O.ELEMENTOS:
        etapa = estado.get(e["id"], "falta")
        if etapa == "falta" or e["tipo"] == "oculto":
            continue
        for c in e["cajas"]:
            if e["tipo"] == "tabique":
                tabique(c, etapa, M)
            elif e["tipo"] == "puerta":
                caja(c, M["madera"]); caja([c[3] - .12, c[1] - .05, .98, c[3] - .06, c[1], 1.04], M["metal"])
            elif e["tipo"] == "piso":
                x = c[0]
                while x < c[3] - .01:                          # tablas
                    caja([x + .004, c[1], c[2], min(x + .18, c[3]), c[4], c[5]], M["vinilo"]); x += .18
            elif e["tipo"] == "ventana":
                x0, y0, z0, x1, y1, z1 = c
                caja([x0, y0 + .02, z0, x1, y1 - .02, z1], M["vidrio"])
                for x in (x0, 1.38, 2.95, x1 - .07):
                    caja([x, y0, z0, x + .07, y1, z1], M["pvc"])
                caja([x0 + .002, y0 - .003, z0 + .002, x1 - .002, y1 + .003, z0 + .07], M["pvc"]); caja([x0 + .002, y0 - .003, z1 - .07, x1 - .002, y1 + .003, z1 - .002], M["pvc"])
    # Cosas de obra que estorban, en lugares al azar (las referencias van limpias)
    for _ in range(0 if semilla is None else 3):
        x, y = R.uniform(.4, 3.8), R.uniform(.4, 1.6); h = R.uniform(.08, .35)
        caja([x, y, .01, x + R.uniform(.3, .6), y + R.uniform(.2, .4), .01 + h], M[R.choice(["carton", "azul", "amarillo"])])
    x = R.uniform(1.6, 2.8)
    for i in range(0 if semilla is None else int(R.uniform(2, 7))):
        caja([x, 3.3, .01 + i * .016, x + .8, 4.3, .022 + i * .016], M["placa"])
    # Luz de día
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.75, .85, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = R.uniform(.5, .9)
    sol = bpy.data.lights.new("sol", "SUN"); sol.energy = R.uniform(2, 4); sol.angle = .03; so = bpy.data.objects.new("sol", sol)
    so.rotation_euler = (R.uniform(.25, .6), R.uniform(-.3, .3), R.uniform(-.8, .8)); bpy.context.collection.objects.link(so)
    c = bpy.data.cameras.new("c"); c.sensor_fit = "HORIZONTAL"; c.angle = O.math.radians(cam["fov"]); co = bpy.data.objects.new("c", c); bpy.context.collection.objects.link(co)
    co.location = cam["pos"]; co.rotation_euler = (Vector(cam["mira"]) - Vector(cam["pos"])).to_track_quat("-Z", "Y").to_euler(); s.camera = co
    s.render.resolution_x, s.render.resolution_y = cam["ancho"], cam["alto"]
    s.render.engine = "CYCLES"; s.cycles.samples = 128 if semilla is not None else 32; s.cycles.use_denoising = True
    p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    s.cycles.device = "GPU"; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 88


for t in trabajo:
    if "glb" in t:
        bpy.ops.wm.read_factory_settings(use_empty=True); m = mat("base", (.8, .8, .8))
        for i, c in enumerate(O.EXISTENTE):
            caja(c, m, f"existente_{i}")
        for e in O.ELEMENTOS:
            for i, c in enumerate(e["cajas"]):
                caja(c, m, f'{e["id"]}_{i}')
        bpy.ops.export_scene.gltf(filepath=t["glb"], export_format="GLB")
        continue
    escena(t["estado"], t["camara"], t["semilla"])
    bpy.context.scene.render.filepath = t["salida"]; bpy.ops.render.render(write_still=True)
