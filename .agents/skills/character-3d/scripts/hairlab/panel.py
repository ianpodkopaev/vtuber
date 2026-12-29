"""Blender sidebar editing the embedded recipe. No external processes or network."""
import json
import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty,
                       PointerProperty, StringProperty)
from .engine import Design
from .mesh import generate
from .geometry import arc
from .binding import paths


def state(ctx):
    sc = ctx.scene
    if "HairLab.document" not in sc:
        raise ValueError("请打开 HairLab 生成的工程")
    doc = bpy.data.texts.get(sc["HairLab.document"])
    root = sc.collection.children.get(sc.get("HairLab.collection",""))
    if not doc or not root:
        raise ValueError("当前场景未包含可重建的参数发型")
    return doc,root,json.loads(doc.as_string())


def rebuild(ctx,doc,root,spec,previous=None):
    design = Design(spec)
    design.require_valid()
    sc = ctx.scene
    only = json.loads(sc["HairLab.only"])
    if only and not set(only)<=set(design.locks):
        raise ValueError("修改后的设计缺少部分输出发束")
    reuse={}
    if previous is not None and previous.cfg==design.cfg:
        changed=set(design.changes_from(previous))
        for obj in root.all_objects:
            k=obj.get("hair_id")
            if k in design.locks and k not in changed:
                reuse.setdefault(k,[]).append(obj)
    new,items = generate(design,sc["HairLab.mode"],only,sc,reuse)
    if design.cfg["mounts"]:
        from .output import fit_mounts
        fit_mounts(sc,design)
    sc.collection.children.unlink(root)
    sc["HairLab.collection"]=new.name
    sc["HairLab.local_edits"]=sc.get("HairLab.local_edits",0)+1
    doc.from_string(json.dumps(spec,ensure_ascii=False,indent=2))
    ctx.view_layer.update()
    current = next((o for o in items if o.get("hair_id")==sc.hairlab.key),None)
    if current:
        current.select_set(True)
        ctx.view_layer.objects.active=current
    return design


class HairSettings(bpy.types.PropertyGroup):
    key: StringProperty(name="发束 ID")
    width: FloatProperty(name="宽度倍率",default=1,min=.01,max=20)
    depth: FloatProperty(name="厚度倍率",default=1,min=.01,max=20)
    roll: FloatProperty(name="扭转 °",min=-360,max=360)
    shift: FloatVectorProperty(name="发尾偏移 mm",size=3,subtype="XYZ",precision=2)
    limit: FloatProperty(name="最大移动 mm",min=.01,max=100,default=1)
    start: FloatProperty(name="起点",min=0,max=1,default=0)
    end: FloatProperty(name="终点",min=0,max=1,default=1)
    keep: BoolProperty(name="保持平均长度",default=True)
    view: EnumProperty(name="固定视图",items=[("front","正面",""),("side","侧面",""),("top","顶部","")])
    status: StringProperty()


class HAIRLAB_OT_action(bpy.types.Operator):
    bl_idname="hairlab.action"
    bl_label="HairLab"
    bl_options={"REGISTER","UNDO"}
    mode: StringProperty()

    def execute(self,ctx):
        opts = ctx.scene.hairlab
        try:
            doc,root,spec=state(ctx)
            key=opts.key
            if self.mode=="read":
                obj=ctx.active_object
                if obj and obj.name in root.all_objects and obj.get("hair_id"):
                    key=obj["hair_id"]
                if not key:
                    raise ValueError("请选中发束或输入 ID")
                opts.key=key
            if self.mode=="rebuild":
                result=rebuild(ctx,doc,root,spec)
                opts.status=f"已重建 {len(result.locks)} 束"
                return {"FINISHED"}
            if not key or not any(o.get("hair_id")==key for o in root.all_objects):
                raise ValueError(f"找不到发束 {key}")
            if self.mode in ("solo","show"):
                for ob in root.all_objects:
                    if ob.get("hair_part")!="guide":
                        ob.hide_set(self.mode=="solo" and ob["hair_id"]!=key)
                return {"FINISHED"}
            guide=next(o for o in root.all_objects if o["hair_id"]==key and o["hair_part"]=="guide")
            if self.mode=="guide":
                guide.hide_viewport=False
                ctx.view_layer.update()
                for ob in ctx.selected_objects:
                    ob.select_set(False)
                guide.select_set(True)
                ctx.view_layer.objects.active=guide
                if ctx.space_data and ctx.space_data.type=="VIEW_3D":
                    ctx.space_data.overlay.show_overlays=True
                opts.status="编辑导向线，返回物体模式后读取"
                return {"FINISHED"}
            if self.mode=="read":
                design=Design(spec)
                item=design.definitions[key]
                opts.width=item.get("width_scale",1.)
                opts.depth=item.get("thickness_scale",1.)
                opts.roll=item.get("roll_deg",0.)
                opts.shift=item.get("tip_offset_mm",[0,0,0])
                data=design.metrics[key]
            else:
                previous=Design(json.loads(doc.as_string()))
                if self.mode=="edit":
                    item=spec["locks"].setdefault(key,{})
                    item.update(width_scale=opts.width,thickness_scale=opts.depth,roll_deg=opts.roll,
                                tip_offset_mm=list(opts.shift))
                elif self.mode=="solve":
                    spec["solves"].append(dict(lock=key,range=[opts.start,opts.end],
                                              preserve=opts.view,length=opts.keep,limit_mm=opts.limit))
                elif self.mode=="capture":
                    current=previous.locks[key]
                    rows=paths(guide)[0]
                    if len(rows)<8:
                        raise ValueError("导向线需要至少八个点")
                    import numpy as np
                    profile=np.column_stack((arc(current.points),current.profile))
                    spec["locks"][key]=dict(group=current.group,points=rows.tolist(),
                        stations=len(rows),axis=current.axis.tolist(),profile=profile.tolist(),
                        tip="point" if current.profile[-1,0]==0 else "flat")
                    spec["solves"]=[op for op in spec["solves"] if op["lock"]!=key]
                else:
                    raise ValueError("未知操作")
                result=rebuild(ctx,doc,root,spec,previous)
                data=result.metrics[key]
            opts.status=f"{key}   {data['length_mm']:.1f} mm   最大折角 {data['peak_deg']['3d']['worst']:.1f}°"
        except Exception as e:
            self.report({"ERROR"},str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


class HAIRLAB_PT_panel(bpy.types.Panel):
    bl_label="发束设计"
    bl_idname="HAIRLAB_PT_panel"
    bl_space_type="VIEW_3D"
    bl_region_type="UI"
    bl_category="HairLab"

    def draw(self,ctx):
        sc=ctx.scene
        ui=self.layout
        opts=sc.hairlab
        if "HairLab.collection" not in sc or sc.get("HairLab.bound"):
            ui.label(text="请打开由配方生成的发型")
            return
        if ctx.mode!="OBJECT":
            ui.label(text="请返回物体模式应用修改")
            return
        def button(row,title,cmd):
            row.operator("hairlab.action",text=title).mode=cmd
        ui.prop(opts,"key")
        button(ui,"读取选中发束","read")
        row=ui.row(align=True)
        button(row,"单独显示","solo")
        button(row,"显示全部","show")
        ui.separator()
        for key in ("width","depth","roll","shift"):
            ui.prop(opts,key)
        button(ui,"更新造型","edit")
        ui.separator()
        row=ui.row(align=True)
        button(row,"选中导向线","guide")
        button(row,"转为独立路径","capture")
        ui.separator()
        ui.prop(opts,"view")
        row=ui.row(align=True)
        row.prop(opts,"start")
        row.prop(opts,"end")
        ui.prop(opts,"limit")
        ui.prop(opts,"keep")
        button(ui,"求解局部平滑","solve")
        if opts.status:
            ui.label(text=opts.status)
        ui.separator()
        button(ui,"按内嵌 JSON 重建","rebuild")


classes=(HairSettings,HAIRLAB_OT_action,HAIRLAB_PT_panel)


def register():
    if hasattr(bpy.types.Scene,"hairlab"):
        return
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.hairlab=PointerProperty(type=HairSettings)


def unregister():
    if hasattr(bpy.types.Scene,"hairlab"):
        del bpy.types.Scene.hairlab
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
