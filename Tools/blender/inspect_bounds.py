import bpy
from mathutils import Vector


rows = []
for obj in bpy.context.scene.objects:
    if obj.type != "MESH":
        continue
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    mn = tuple(min(c[i] for c in corners) for i in range(3))
    mx = tuple(max(c[i] for c in corners) for i in range(3))
    rows.append((obj.name, mn, mx, tuple(obj.dimensions), len(obj.data.vertices)))

print("SUBMARINE_BOUNDS_BEGIN")
for name, mn, mx, dims, verts in sorted(rows, key=lambda r: (-r[2][2], r[0])):
    print(
        f"{name}|min={','.join(f'{v:.4f}' for v in mn)}|"
        f"max={','.join(f'{v:.4f}' for v in mx)}|"
        f"dims={','.join(f'{v:.4f}' for v in dims)}|verts={verts}"
    )
print("SUBMARINE_BOUNDS_END")
