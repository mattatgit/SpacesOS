import bpy as b
s=b.context.scene
assert s.frame_end==44
for i in [1,7,11,18,31,44]:
 s.frame_set(i)
 head=b.data.objects['01   Shell']
 assert head.modifiers['Lower arc'].show_render and head.modifiers["Lower arc"].show_viewport
 assert len(head.evaluated_get(b.context.evaluated_depsgraph_get()).data.polygons)>9500
 print(i,[round(b.data.objects[name].data.materials[0].node_tree.nodes.get('Math').inputs[0].default_value,3) for name in ('06   Outer optic','07   Inner optic')])
