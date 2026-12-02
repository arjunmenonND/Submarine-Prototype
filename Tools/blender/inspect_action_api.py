import bpy

obj = bpy.data.objects["SM_Hull_Main"]
obj.keyframe_insert(data_path="rotation_euler", index=1, frame=1)
action = obj.animation_data.action
print("ACTION_ATTRS", [x for x in dir(action) if "curve" in x or "layer" in x or "slot" in x])
print("LAYERS", len(action.layers), [x.name for x in action.layers])
layer = action.layers[0]
print("STRIPS", len(layer.strips))
strip = layer.strips[0]
print("STRIP_ATTRS", [x for x in dir(strip) if "channel" in x or "curve" in x])
print("BAGS", len(strip.channelbags))
bag = strip.channelbags[0]
print("BAG_ATTRS", [x for x in dir(bag) if "curve" in x])
print("FCURVES", list(bag.fcurves))
