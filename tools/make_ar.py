#!/usr/bin/env python3
"""Build the AR (augmented reality) files for one carpet: ar/<id>.glb (Android) and ar/<id>.usdz (iPhone).

  python3 tools/make_ar.py <id> <width_cm> <length_cm> <photo.jpg> [qr_url]

photo.jpg = the carpet cut to its woven edges, seen straight from above, fringes at top and bottom.
The model is a flat slab of exactly width x length, 8 mm thick, lying on the floor.
Needs: numpy, usd-core (pip install usd-core). qrcode is optional (desktop QR image).
"""
import sys, os, json, struct, shutil, tempfile
import numpy as np

def glb(path, w, l, t, jpg):
    x, z = w/2, l/2
    top_p = [(-x,t,-z),(x,t,-z),(x,t,z),(-x,t,z)]
    top_n = [(0,1,0)]*4
    top_uv = [(0,0),(1,0),(1,1),(0,1)]
    top_i = [0,2,1,0,3,2]
    sp, sn, si = [], [], []
    ring = [(-x,-z),(x,-z),(x,z),(-x,z)]
    for k in range(4):
        (ax,az),(bx,bz) = ring[k], ring[(k+1)%4]
        n = (bz-az, 0, -(bx-ax)); m = (n[0]**2+n[2]**2)**.5; n = (n[0]/m,0,n[2]/m)
        b = len(sp)
        sp += [(ax,0,az),(bx,0,bz),(bx,t,bz),(ax,t,az)]; sn += [n]*4
        si += [b,b+2,b+1,b,b+3,b+2]
    # flip side winding if normals face inward
    if np.dot(np.cross(np.subtract(sp[2],sp[0]),np.subtract(sp[1],sp[0])), sn[0]) < 0:
        si = [i for tri in zip(si[0::3],si[2::3],si[1::3]) for i in tri]
    bufs, views, accs = [], [], []
    def add(arr, comp, typ, target=None, minmax=False):
        raw = arr.tobytes(); off = sum(len(b) for b in bufs)
        raw += b"\0" * (-len(raw) % 4); bufs.append(raw)
        v = {"buffer":0,"byteOffset":off,"byteLength":arr.nbytes}
        if target: v["target"] = target
        views.append(v)
        a = {"bufferView":len(views)-1,"componentType":comp,"count":len(arr),"type":typ}
        if minmax: a["min"] = arr.min(0).tolist(); a["max"] = arr.max(0).tolist()
        accs.append(a); return len(accs)-1
    f = lambda v: np.array(v, dtype=np.float32)
    u = lambda v: np.array(v, dtype=np.uint16)
    a = [add(f(top_p),5126,"VEC3",34962,True), add(f(top_n),5126,"VEC3",34962), add(f(top_uv),5126,"VEC2",34962), add(u(top_i),5123,"SCALAR",34963),
         add(f(sp),5126,"VEC3",34962,True), add(f(sn),5126,"VEC3",34962), add(u(si),5123,"SCALAR",34963)]
    img = open(jpg,"rb").read(); off = sum(len(b) for b in bufs)
    bufs.append(img + b"\0" * (-len(img) % 4)); views.append({"buffer":0,"byteOffset":off,"byteLength":len(img)})
    g = {"asset":{"version":"2.0","generator":"nikouierugs make_ar.py"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0,"name":"carpet"}],
         "meshes":[{"primitives":[
             {"attributes":{"POSITION":a[0],"NORMAL":a[1],"TEXCOORD_0":a[2]},"indices":a[3],"material":0},
             {"attributes":{"POSITION":a[4],"NORMAL":a[5]},"indices":a[6],"material":1}]}],
         "materials":[{"name":"pile","pbrMetallicRoughness":{"baseColorTexture":{"index":0},"metallicFactor":0,"roughnessFactor":0.85}},
                      {"name":"edge","pbrMetallicRoughness":{"baseColorFactor":[0.03,0.03,0.035,1],"metallicFactor":0,"roughnessFactor":0.95}}],
         "textures":[{"source":0,"sampler":0}],"samplers":[{"magFilter":9729,"minFilter":9987,"wrapS":33071,"wrapT":33071}],
         "images":[{"bufferView":len(views)-1,"mimeType":"image/jpeg"}],
         "accessors":accs,"bufferViews":views,"buffers":[{"byteLength":sum(len(b) for b in bufs)}]}
    js = json.dumps(g,separators=(",",":")).encode(); js += b" " * (-len(js) % 4); bn = b"".join(bufs)
    with open(path,"wb") as o:
        o.write(struct.pack("<4sII",b"glTF",2,28+len(js)+len(bn)))
        o.write(struct.pack("<I4s",len(js),b"JSON")+js); o.write(struct.pack("<I4s",len(bn),b"BIN\0")+bn)

def usdz(path, w, l, t, jpg):
    from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, UsdUtils
    d = tempfile.mkdtemp(); shutil.copy(jpg, os.path.join(d,"carpet.jpg"))
    st = Usd.Stage.CreateNew(os.path.join(d,"carpet.usdc"))
    UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.y); UsdGeom.SetStageMetersPerUnit(st, 1.0)
    root = UsdGeom.Xform.Define(st,"/Carpet"); st.SetDefaultPrim(root.GetPrim())
    x, z = w/2, l/2
    top = UsdGeom.Mesh.Define(st,"/Carpet/Top")
    top.CreatePointsAttr([Gf.Vec3f(-x,t,-z),Gf.Vec3f(x,t,-z),Gf.Vec3f(x,t,z),Gf.Vec3f(-x,t,z)])
    top.CreateFaceVertexCountsAttr([4]); top.CreateFaceVertexIndicesAttr([0,3,2,1])
    top.CreateNormalsAttr([Gf.Vec3f(0,1,0)]*4); top.SetNormalsInterpolation("vertex")
    top.CreateSubdivisionSchemeAttr("none"); top.CreateExtentAttr([Gf.Vec3f(-x,t,-z),Gf.Vec3f(x,t,z)])
    pv = UsdGeom.PrimvarsAPI(top).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex)
    pv.Set([Gf.Vec2f(0,1),Gf.Vec2f(1,1),Gf.Vec2f(1,0),Gf.Vec2f(0,0)])   # USD: v runs upward
    side = UsdGeom.Mesh.Define(st,"/Carpet/Edge")
    side.CreatePointsAttr([Gf.Vec3f(-x,0,-z),Gf.Vec3f(x,0,-z),Gf.Vec3f(x,0,z),Gf.Vec3f(-x,0,z),Gf.Vec3f(-x,t,-z),Gf.Vec3f(x,t,-z),Gf.Vec3f(x,t,z),Gf.Vec3f(-x,t,z)])
    side.CreateFaceVertexCountsAttr([4]*4); side.CreateFaceVertexIndicesAttr([0,4,5,1, 1,5,6,2, 2,6,7,3, 3,7,4,0])
    side.CreateSubdivisionSchemeAttr("none"); side.CreateDoubleSidedAttr(True); side.CreateExtentAttr([Gf.Vec3f(-x,0,-z),Gf.Vec3f(x,t,z)])
    m = UsdShade.Material.Define(st,"/Carpet/Pile"); s = UsdShade.Shader.Define(st,"/Carpet/Pile/S"); s.CreateIdAttr("UsdPreviewSurface")
    s.CreateInput("roughness",Sdf.ValueTypeNames.Float).Set(0.85); s.CreateInput("metallic",Sdf.ValueTypeNames.Float).Set(0.0)
    rd = UsdShade.Shader.Define(st,"/Carpet/Pile/st"); rd.CreateIdAttr("UsdPrimvarReader_float2"); rd.CreateInput("varname",Sdf.ValueTypeNames.Token).Set("st")
    tx = UsdShade.Shader.Define(st,"/Carpet/Pile/tex"); tx.CreateIdAttr("UsdUVTexture")
    tx.CreateInput("file",Sdf.ValueTypeNames.Asset).Set("carpet.jpg"); tx.CreateInput("sourceColorSpace",Sdf.ValueTypeNames.Token).Set("sRGB")
    tx.CreateInput("wrapS",Sdf.ValueTypeNames.Token).Set("clamp"); tx.CreateInput("wrapT",Sdf.ValueTypeNames.Token).Set("clamp")
    tx.CreateInput("st",Sdf.ValueTypeNames.Float2).ConnectToSource(rd.ConnectableAPI(),"result")
    tx.CreateOutput("rgb",Sdf.ValueTypeNames.Float3)
    s.CreateInput("diffuseColor",Sdf.ValueTypeNames.Color3f).ConnectToSource(tx.ConnectableAPI(),"rgb")
    m.CreateSurfaceOutput().ConnectToSource(s.ConnectableAPI(),"surface")
    UsdShade.MaterialBindingAPI.Apply(top.GetPrim()).Bind(m)
    e = UsdShade.Material.Define(st,"/Carpet/EdgeMat"); es = UsdShade.Shader.Define(st,"/Carpet/EdgeMat/S"); es.CreateIdAttr("UsdPreviewSurface")
    es.CreateInput("diffuseColor",Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0.03,0.03,0.035)); es.CreateInput("roughness",Sdf.ValueTypeNames.Float).Set(0.95)
    e.CreateSurfaceOutput().ConnectToSource(es.ConnectableAPI(),"surface")
    UsdShade.MaterialBindingAPI.Apply(side.GetPrim()).Bind(e)
    st.GetRootLayer().Save()
    if os.path.exists(path): os.remove(path)
    assert UsdUtils.CreateNewARKitUsdzPackage(Sdf.AssetPath(os.path.join(d,"carpet.usdc")), path), "usdz packaging failed"
    shutil.rmtree(d)

if __name__ == "__main__":
    cid, w, l, jpg = sys.argv[1], float(sys.argv[2])/100, float(sys.argv[3])/100, sys.argv[4]
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ar"); os.makedirs(here, exist_ok=True)
    glb(os.path.join(here, cid+".glb"), w, l, 0.008, jpg)
    usdz(os.path.join(here, cid+".usdz"), w, l, 0.008, jpg)
    if len(sys.argv) > 5:
        import qrcode
        qrcode.make(sys.argv[5], box_size=6, border=2).save(os.path.join(here, cid+"-qr.png"))
    print("ok", cid, w, "x", l, "m")
