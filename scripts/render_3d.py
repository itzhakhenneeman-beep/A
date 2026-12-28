# Blender background renderer: stylized original 3D family-animation look.
# Each 15-second scene is a real animated 3D set with articulated characters.
import bpy, math, os, json, random, subprocess
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "output", "work")
os.makedirs(OUT, exist_ok=True)
DATA = json.load(open(os.path.join(ROOT, "film", "scenes.json"), encoding="utf-8"))
W, H, FPS, SECONDS = 640, 360, 12, 15
FRAMES = FPS * SECONDS

def mat(name, color, rough=0.75, metallic=0.0, emission=0.0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*color,1)
    bs.inputs["Roughness"].default_value=rough
    bs.inputs["Metallic"].default_value=metallic
    if emission:
        bs.inputs["Emission Color"].default_value=(*color,1)
        bs.inputs["Emission Strength"].default_value=emission
    return m

BLUE=mat("Yoav - deep blue jacket",(0.035,.12,.28))
SKIN=mat("Warm skin",(0.72,.43,.28))
HAIR=mat("Dark hair",(0.035,.025,.02))
PANTS=mat("Charcoal trousers",(.055,.07,.09))
SHOE=mat("Shoes",(.012,.018,.025),.35)
GOLD=mat("Warm practical light",(1,.48,.12),.35,0,1.5)
RED=mat("Alert red",(.7,.025,.018),.4,0,.5)
GLASS=mat("Blue glass",(.025,.22,.32),.2,.35)
WALL=mat("Concrete",(.19,.22,.25))
DARK=mat("Night asphalt",(.025,.035,.05))
WHITE=mat("Warm shirt",(.8,.77,.68))
GREEN=mat("Olive coat",(.12,.18,.12))
PURPLE=mat("Noa jacket",(.24,.09,.22))

def clear_scene():
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        pass

def cube(name, loc, scale, material, bevel=.06):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if material: o.data.materials.append(material)
    if bevel:
        mod=o.modifiers.new("Soft rounded cartoon edges","BEVEL"); mod.width=bevel; mod.segments=2
        o.modifiers.new("Weighted corner normals","WEIGHTED_NORMAL")
    return o

def sphere(name, loc, scale, material, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale
    if material:o.data.materials.append(material)
    if parent:o.parent=parent
    bpy.ops.object.shade_smooth()
    return o

def cylinder(name, a, b, radius, material, parent=None):
    mid=(Vector(a)+Vector(b))/2; vec=Vector(b)-Vector(a)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=vec.length, location=mid)
    o=bpy.context.object; o.name=name; o.rotation_mode='QUATERNION'; o.rotation_quaternion=vec.to_track_quat('Z','Y')
    if material:o.data.materials.append(material)
    if parent:o.parent=parent
    return o

def aim(obj, target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()

def light(name, loc, power, color, size=5):
    bpy.ops.object.light_add(type='AREA', location=loc); o=bpy.context.object
    o.name=name; o.data.energy=power; o.data.color=color; o.data.shape='DISK'; o.data.size=size
    aim(o,(0,0,1)); return o

def character(name, x, outfit, role="young", start=1):
    root=bpy.data.objects.new(name+" animated root",None); bpy.context.collection.objects.link(root)
    root.location=(x,0,0)
    # torso, neck, head and readable friendly facial features
    sphere(name+" torso",(0,0,1.02),(.34,.23,.48),outfit,root)
    sphere(name+" neck",(0,-.005,1.43),(.12,.12,.16),SKIN,root)
    sphere(name+" head",(0,-.025,1.68),(.29,.25,.32),SKIN,root)
    sphere(name+" hair",(0,.005,1.88),(.29,.25,.16),HAIR,root)
    # front-facing eyes, brows, nose and smile
    for ex in (-.105,.105):
        sphere(name+" eye",(ex,-.252,1.72),(.045,.025,.055),WHITE,root)
        sphere(name+" pupil",(ex,-.275,1.715),(.019,.012,.027),HAIR,root)
        sphere(name+" brow",(ex,-.25,1.80),(.06,.018,.018),HAIR,root)
    sphere(name+" nose",(0,-.29,1.65),(.045,.045,.06),SKIN,root)
    # smile as a small curved-looking dark horizontal capsule
    sphere(name+" smile",(0,-.266,1.565),(.075,.018,.018),HAIR,root)
    # articulated arms, forearms, hands
    pivots=[]
    for side in (-1,1):
        p=bpy.data.objects.new(name+" shoulder pivot",None); bpy.context.collection.objects.link(p); p.parent=root; p.location=(side*.29,0,1.32)
        cylinder(name+" upper arm",(0,0,0),(side*.035,0,-.32),.105,outfit,p)
        sphere(name+" hand",(side*.04,-.01,-.43),(.095,.09,.10),SKIN,p)
        pivots.append((p,side))
    # articulated legs and shoes
    legs=[]
    for side in (-1,1):
        p=bpy.data.objects.new(name+" hip pivot",None); bpy.context.collection.objects.link(p); p.parent=root; p.location=(side*.15,0,.68)
        cylinder(name+" leg",(0,0,0),(0,0,-.48),.115,PANTS,p)
        sphere(name+" shoe",(0,-.09,-.50),(.14,.23,.09),SHOE,p)
        legs.append((p,side))
    # small messenger bag for the lead
    if role=="young":
        sphere(name+" satchel",( -.29,.16,1.02),(.16,.13,.23),PANTS,root)
    # gentle walk cycle and expressive upper-body motion
    for f in range(1,FRAMES+1,12):
        t=(f-1)/FPS
        root.location.x=x + (0.10*math.sin(t*.7) if start==1 else 0.0)
        root.location.z=.025*abs(math.sin(t*5))
        root.keyframe_insert("location",frame=f)
        for p,side in legs:
            p.rotation_euler[1]=side*.38*math.sin(t*5.5)
            p.keyframe_insert("rotation_euler",frame=f)
        for p,side in pivots:
            p.rotation_euler[1]=side*(.13+.22*math.sin(t*5.5+math.pi))
            p.keyframe_insert("rotation_euler",frame=f)
    return root

def set_stage(n):
    # floor and skyline / interior shell
    cube("stage floor",(0,0,-.16),(18,14,.3),DARK,.02)
    if n in (7,8,13,14,17):
        for i in range(5):
            cube("server rack",(-4+i*1.9,2,1.5),(1.05,.7,3),PANTS,.08)
            for j in range(5):
                cube("server status light",(-4.35+i*1.9,1.62,.55+j*.48),(.10,.025,.08),RED if j%2 else GOLD,.01)
        for x in (-5,5): cube("industrial wall",(x,3,2),(0.25,8,4),WALL)
        cube("ceiling beam",(0,3,4),(11,.3,.25),WALL)
    elif n in (4,5,6,9):
        cube("station platform",(0,3,.1),(16,1,.25),WALL)
        for x in range(-6,7,3):
            cube("station columns",(x,2,2),(.22,.3,4),WALL)
            cube("amber station lamps",(x,1.7,3.8),(.45,.18,.12),GOLD,.03)
        cube("dark station wall",(0,4,2),(16,.25,4),WALL)
    elif n in (10,19,20):
        for i in range(9):
            h=2+random.random()*4
            cube("distant city tower",(-8+i*2,4,h/2),(1.6,.5,h),GLASS,.04)
            for z in range(1,int(h),2):
                cube("lit windows",(-8+i*2,3.72,z),(.16,.03,.16),GOLD,.01)
    else:
        for x in (-6,6):
            cube("urban building",(x,3,2.5),(3,.6,5),WALL)
            for z in (1.4,2.5,3.6):
                cube("window",(x,2.67,z),(.65,.04,.55),GLASS,.02)
    # scene-specific readable props
    if n in (1,2,3,8,13,18):
        cube("smartphone",(1.2,-.45,.9),(.23,.08,.4),PANTS,.03)
        cube("phone glowing screen",(1.2,-.50,.92),(.18,.02,.31),GLASS,.01)
    if n in (7,8,14,17):
        cube("control console",(1,-.2,.7),(2,.8,1.1),PANTS)
        for i in range(5): cube("console indicator",(.25+i*.32,-.62,1.05),(.11,.03,.08),GOLD,.01)
    if n in (11,12,15):
        cube("mysterious house door",(2,2,1.5),(1.4,.2,3),GREEN,.05)
        sphere("door knob",(2.48,1.85,1.45),(.06,.06,.06),GOLD)
    if n==17:
        for x in (-4,-1.3,1.3,4):
            cube("public screen",(x,1,2.4),(1.2,.15,1.5),GLASS,.05)
    if n==9:
        for x in (-3,0,3): cube("closing security door",(x,1,1.8),(.12,.2,3.6),RED)
    # rain as individually animated streaks in exterior scenes
    if n in (1,2,3,4,9,10,11,19):
        rainmat=mat("rain silver",(.35,.52,.62),.2,0,.25)
        for i in range(55):
            x=random.uniform(-7,7); y=random.uniform(-1,4); z=random.uniform(.4,6)
            r=cylinder("falling rain",(x,y,z),(x-.06,y,z-.32),.012,rainmat)
            r.keyframe_insert("location",frame=1)
            r.location.z=z-1.5; r.keyframe_insert("location",frame=FRAMES)

def render_scene(scene, idx):
    clear_scene(); random.seed(2314+idx)
    n=scene["number"]; set_stage(n)
    # Lead character is always present; supporting characters enter key story beats.
    yoav=character("Yoav",-.9,BLUE,"young")
    if n in (5,6,8,14,15):
        other=character("The man in the coat",1.6,GREEN,"adult",0)
        other.rotation_euler.z=math.pi
    elif n==12:
        character("The witness",1.6,PURPLE,"adult",0)
    elif n==18:
        character("Noa",1.7,PURPLE,"adult",0)
    elif n in (9,):
        character("Pursuer",2.2,GREEN,"adult",0)
    # Narrative-specific staging / actions
    if n in (4,7,11,12,15):
        yoav.location.x=-1.8
    if n==9:
        yoav.location.x=-2.0
        yoav.keyframe_insert("location",frame=1)
        yoav.location.x=1.1; yoav.keyframe_insert("location",frame=FRAMES)
    if n in (16,17):
        for p in yoav.children:
            if "shoulder pivot" in p.name:
                p.rotation_euler[1]=-.8; p.keyframe_insert("rotation_euler",frame=1)
                p.rotation_euler[1]=.8; p.keyframe_insert("rotation_euler",frame=FRAMES)
    # Camera and lighting
    bpy.ops.object.camera_add(location=(0,-10,3.4)); cam=bpy.context.object; cam.data.lens=42
    aim(cam,(0,0,1.5)); bpy.context.scene.camera=cam
    cam.location.x=-.3; cam.keyframe_insert("location",frame=1)
    cam.location.x=.35; cam.keyframe_insert("location",frame=FRAMES)
    light("warm key",( -3,-4,7),950,(1,.68,.42),5)
    light("cool fill",(4,-1,5),1100,(.25,.48,1),5)
    light("rim light",(0,4,6),1300,(1,.32,.12),4)
    world=bpy.context.scene.world or bpy.data.worlds.new("Night world")
    bpy.context.scene.world=world; world.color=(.018,.025,.045)
    scene_bpy=bpy.context.scene
    scene_bpy.render.engine='BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys() else 'BLENDER_EEVEE'
    if hasattr(scene_bpy,'eevee'):
        scene_bpy.eevee.taa_render_samples=8
    scene_bpy.render.resolution_x=W; scene_bpy.render.resolution_y=H; scene_bpy.render.resolution_percentage=100
    scene_bpy.render.fps=FPS; scene_bpy.frame_start=1; scene_bpy.frame_end=FRAMES
    # Blender 5 no longer exposes FFMPEG as an image file format. Render PNG frames,
    # then encode the scene clip with the system FFmpeg binary.
    scene_bpy.render.image_settings.file_format='PNG'
    scene_bpy.render.image_settings.color_mode='RGB'
    frame_prefix=os.path.join(OUT,f"scene_{idx:02d}_")
    scene_bpy.render.filepath=frame_prefix
    scene_bpy.view_settings.view_transform='Standard'
    scene_bpy.display.shading.light='STUDIO'
    scene_bpy.camera=cam
    scene_bpy.frame_set(1)
    print("Rendering 3D animated scene",n,scene["title"],flush=True)
    bpy.ops.render.render(animation=True)
    clip=os.path.join(OUT,f"scene_{idx:02d}.mp4")
    subprocess.run([
        "ffmpeg","-y","-hide_banner","-loglevel","error",
        "-framerate",str(FPS),"-start_number","1","-i",frame_prefix+"%04d.png",
        "-c:v","libx264","-preset","veryfast","-crf","22","-pix_fmt","yuv420p",clip
    ],check=True)
    print("Finished 3D scene",n,flush=True)

for i, scene in enumerate(DATA["scenes"]):
    render_scene(scene,i)
print("All 20 animated 3D scenes rendered.",flush=True)
