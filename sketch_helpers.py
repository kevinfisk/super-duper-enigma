"""
OnShape Helpers - Smart Sketch Tools
=====================================

Provides OnShape-like sketch interaction including:
- Auto-coincident constraints when clicking near geometry
- Press-Pull (automatic extrude/cut detection)
- Quick construction geometry toggle
- Midpoint/centerpoint snapping
- Smart constraint inference
"""

import FreeCAD
import FreeCADGui
import Part
import Sketcher
import math


# ============================================================================
# AUTO-CONSTRAINT SYSTEM
# ============================================================================

class SketchConstraintHelper:
    """
    Provides automatic constraint detection and application.
    
    Mimics OnShape's behavior of automatically adding coincident,
    horizontal, vertical, and tangent constraints based on cursor
    position and nearby geometry.
    """
    
    SNAP_TOLERANCE = 2.0  # mm
    ANGLE_TOLERANCE = 5.0  # degrees
    
    def __init__(self, sketch):
        self.sketch = sketch
        self._last_point = None
        self._pending_constraints = []
    
    def find_nearby_geometry(self, point, tolerance=None):
        """Find sketch geometry near a point."""
        if tolerance is None:
            tolerance = self.SNAP_TOLERANCE
        
        if isinstance(point, (tuple, list)):
            point = FreeCAD.Vector(point[0], point[1], 0)
        
        nearby = []
        
        for i, geo in enumerate(self.sketch.Geometry):
            if hasattr(geo, 'Construction') and geo.Construction:
                continue
            
            if hasattr(geo, 'StartPoint'):
                start = FreeCAD.Vector(geo.StartPoint.x, geo.StartPoint.y, 0)
                end = FreeCAD.Vector(geo.EndPoint.x, geo.EndPoint.y, 0)
                
                d_start = (point - start).Length
                d_end = (point - end).Length
                
                if d_start < tolerance:
                    nearby.append((i, 'start', start, d_start))
                if d_end < tolerance:
                    nearby.append((i, 'end', end, d_end))
                
                closest_on_line = self._closest_point_on_segment(point, start, end)
                d_line = (point - closest_on_line).Length
                if d_line < tolerance:
                    nearby.append((i, 'line', closest_on_line, d_line))
            
            elif hasattr(geo, 'Center'):
                center = FreeCAD.Vector(geo.Center.x, geo.Center.y, 0)
                d_center = (point - center).Length
                
                if d_center < tolerance:
                    nearby.append((i, 'center', center, d_center))
                
                if hasattr(geo, 'Radius') and d_center > 0.001:
                    direction = (point - center).normalize()
                    on_circle = center + direction * geo.Radius
                    d_circle = (point - on_circle).Length
                    if d_circle < tolerance:
                        nearby.append((i, 'circumference', on_circle, d_circle))
        
        nearby.sort(key=lambda x: x[3])
        return nearby
    
    def _closest_point_on_segment(self, point, start, end):
        """Find closest point on line segment."""
        line_vec = end - start
        line_len = line_vec.Length
        
        if line_len < 0.0001:
            return start
        
        line_unit = line_vec / line_len
        point_vec = point - start
        t = max(0, min(line_len, point_vec.dot(line_unit)))
        
        return start + line_unit * t
    
    def find_midpoint(self, geo_index):
        """Find midpoint of a geometry element."""
        geo = self.sketch.Geometry[geo_index]
        
        if hasattr(geo, 'StartPoint') and hasattr(geo, 'EndPoint'):
            start = FreeCAD.Vector(geo.StartPoint.x, geo.StartPoint.y, 0)
            end = FreeCAD.Vector(geo.EndPoint.x, geo.EndPoint.y, 0)
            return (start + end) / 2
        
        return None
    
    def suggest_constraints(self, new_point, previous_point=None):
        """Suggest constraints for a new point."""
        suggestions = []
        nearby = self.find_nearby_geometry(new_point)
        
        if nearby:
            closest = nearby[0]
            geo_idx, geo_type, snap_point, distance = closest
            
            if geo_type in ('start', 'end', 'center'):
                suggestions.append({
                    'type': 'Coincident',
                    'geo_index': geo_idx,
                    'point_type': geo_type,
                    'snap_to': snap_point
                })
            elif geo_type in ('line', 'circumference'):
                suggestions.append({
                    'type': 'PointOnObject',
                    'geo_index': geo_idx,
                    'snap_to': snap_point
                })
        
        if previous_point is not None:
            if isinstance(previous_point, (tuple, list)):
                previous_point = FreeCAD.Vector(previous_point[0], previous_point[1], 0)
            if isinstance(new_point, (tuple, list)):
                new_point = FreeCAD.Vector(new_point[0], new_point[1], 0)
            
            delta = new_point - previous_point
            
            if abs(delta.y) < self.SNAP_TOLERANCE and abs(delta.x) > self.SNAP_TOLERANCE:
                suggestions.append({
                    'type': 'Horizontal',
                    'snap_to': FreeCAD.Vector(new_point.x, previous_point.y, 0)
                })
            elif abs(delta.x) < self.SNAP_TOLERANCE and abs(delta.y) > self.SNAP_TOLERANCE:
                suggestions.append({
                    'type': 'Vertical',
                    'snap_to': FreeCAD.Vector(previous_point.x, new_point.y, 0)
                })
        
        return suggestions
    
    def apply_constraint(self, constraint_info, element_index):
        """Apply a suggested constraint."""
        ctype = constraint_info['type']
        
        try:
            if ctype == 'Coincident':
                target_geo = constraint_info['geo_index']
                point_map = {'start': 1, 'end': 2, 'center': 3}
                target_point = point_map.get(constraint_info['point_type'], 1)
                
                self.sketch.addConstraint(
                    Sketcher.Constraint('Coincident', 
                                        element_index, 1,
                                        target_geo, target_point)
                )
            
            elif ctype == 'PointOnObject':
                self.sketch.addConstraint(
                    Sketcher.Constraint('PointOnObject',
                                        element_index, 1,
                                        constraint_info['geo_index'])
                )
            
            elif ctype == 'Horizontal':
                self.sketch.addConstraint(
                    Sketcher.Constraint('Horizontal', element_index)
                )
            
            elif ctype == 'Vertical':
                self.sketch.addConstraint(
                    Sketcher.Constraint('Vertical', element_index)
                )
            
            FreeCAD.Console.PrintMessage(f"Auto-applied: {ctype}\n")
            
        except Exception as e:
            FreeCAD.Console.PrintWarning(f"Failed to apply {ctype}: {e}\n")


# ============================================================================
# PRESS-PULL TOOL
# ============================================================================

class PressPullTool:
    """
    OnShape-style Press-Pull tool for automatic extrude/cut detection.
    """
    
    def __init__(self, doc=None):
        self.doc = doc or FreeCAD.ActiveDocument
    
    def get_selected_faces(self):
        """Get currently selected faces."""
        faces = []
        for sel in FreeCADGui.Selection.getSelectionEx():
            for sub in sel.SubObjects:
                if isinstance(sub, Part.Face):
                    faces.append((sel.Object, sub, sel.SubElementNames))
        return faces
    
    def detect_operation(self, face, parent_shape):
        """
        Detect whether to extrude or cut based on face context.
        
        Returns: 'extrude', 'cut', or 'pocket'
        """
        normal = face.normalAt(0.5, 0.5)
        center = face.CenterOfMass
        
        # Test point slightly inside and outside the face
        test_distance = 0.1
        point_outside = center + normal * test_distance
        point_inside = center - normal * test_distance
        
        # Check if points are inside the solid
        outside_inside_solid = parent_shape.isInside(point_outside, 0.01, True)
        inside_inside_solid = parent_shape.isInside(point_inside, 0.01, True)
        
        if outside_inside_solid and not inside_inside_solid:
            # Normal points into solid - this is an internal face, cut removes material
            return 'pocket'
        elif not outside_inside_solid and inside_inside_solid:
            # Normal points outward - extrude adds material
            return 'extrude'
        else:
            # Ambiguous - default to extrude
            return 'extrude'
    
    def execute(self, distance, symmetric=False):
        """
        Execute press-pull on selected faces.
        
        Args:
            distance: Extrusion distance (positive = normal direction)
            symmetric: Extrude equally in both directions
        """
        faces = self.get_selected_faces()
        
        if not faces:
            FreeCAD.Console.PrintError("No faces selected for Press-Pull\n")
            return None
        
        results = []
        
        for parent_obj, face, sub_names in faces:
            operation = self.detect_operation(face, parent_obj.Shape)
            
            # Get face normal for extrusion direction
            normal = face.normalAt(0.5, 0.5)
            
            if symmetric:
                # Extrude in both directions
                extrude_vec = normal * (distance / 2)
                
                extruded = face.extrude(extrude_vec)
                extruded2 = face.extrude(normal * (-distance / 2))
                extruded = extruded.fuse(extruded2)
            else:
                extrude_vec = normal * distance
                extruded = face.extrude(extrude_vec)
            
            # Apply operation
            if operation == 'extrude':
                new_shape = parent_obj.Shape.fuse(extruded)
                action = "Extruded"
            else:  # pocket/cut
                new_shape = parent_obj.Shape.cut(extruded)
                action = "Cut"
            
            # Update or create new object
            try:
                new_shape = new_shape.removeSplitter()
            except:
                pass
            
            # Create new feature
            feature_name = f"PressPull_{len(self.doc.Objects):03d}"
            new_obj = self.doc.addObject("Part::Feature", feature_name)
            new_obj.Shape = new_shape
            
            results.append(new_obj)
            FreeCAD.Console.PrintMessage(f"{action} by {distance}mm\n")
        
        self.doc.recompute()
        return results


# ============================================================================
# CONSTRUCTION GEOMETRY TOGGLE
# ============================================================================

class ConstructionToggle:
    """
    Quick toggle for construction geometry in sketches.
    """
    
    @staticmethod
    def toggle_selected():
        """Toggle construction mode for selected sketch elements."""
        sketch = None
        
        # Find active sketch
        for sel in FreeCADGui.Selection.getSelection():
            if hasattr(sel, 'TypeId') and 'Sketch' in sel.TypeId:
                sketch = sel
                break
        
        if sketch is None:
            FreeCAD.Console.PrintError("No sketch selected\n")
            return
        
        # Get selected geometry indices
        selected_indices = []
        for sel in FreeCADGui.Selection.getSelectionEx():
            if sel.Object == sketch:
                for sub_name in sel.SubElementNames:
                    if sub_name.startswith('Edge'):
                        try:
                            idx = int(sub_name[4:]) - 1
                            selected_indices.append(idx)
                        except ValueError:
                            pass
        
        if not selected_indices:
            FreeCAD.Console.PrintMessage("Select sketch edges to toggle construction\n")
            return
        
        # Toggle each selected element
        for idx in selected_indices:
            try:
                geo = sketch.Geometry[idx]
                current = geo.Construction if hasattr(geo, 'Construction') else False
                sketch.toggleConstruction(idx)
                new_state = "Construction" if not current else "Normal"
                FreeCAD.Console.PrintMessage(f"Edge{idx+1} -> {new_state}\n")
            except Exception as e:
                FreeCAD.Console.PrintWarning(f"Failed to toggle Edge{idx+1}: {e}\n")
        
        FreeCAD.ActiveDocument.recompute()
    
    @staticmethod
    def set_construction(indices, construction=True):
        """
        Set construction mode for specific geometry indices.
        
        Args:
            indices: List of geometry indices
            construction: True for construction, False for normal
        """
        sketch = None
        for sel in FreeCADGui.Selection.getSelection():
            if hasattr(sel, 'TypeId') and 'Sketch' in sel.TypeId:
                sketch = sel
                break
        
        if sketch is None:
            return
        
        for idx in indices:
            try:
                geo = sketch.Geometry[idx]
                current = geo.Construction if hasattr(geo, 'Construction') else False
                if current != construction:
                    sketch.toggleConstruction(idx)
            except:
                pass


# ============================================================================
# QUICK DATUM TOOLS
# ============================================================================

class QuickDatumTools:
    """
    OnShape-style quick reference geometry creation.
    """
    
    @staticmethod
    def create_offset_plane(base_face=None, offset=10.0, name=None):
        """
        Create a datum plane offset from a face.
        
        Args:
            base_face: Face to offset from (uses selection if None)
            offset: Offset distance in mm
            name: Plane name (auto-generated if None)
        """
        doc = FreeCAD.ActiveDocument
        if doc is None:
            FreeCAD.Console.PrintError("No active document\n")
            return None
        
        # Get face from selection if not provided
        if base_face is None:
            for sel in FreeCADGui.Selection.getSelectionEx():
                for sub in sel.SubObjects:
                    if isinstance(sub, Part.Face):
                        base_face = sub
                        break
                if base_face:
                    break
        
        if base_face is None:
            FreeCAD.Console.PrintError("Select a face for offset plane\n")
            return None
        
        # Get face center and normal
        center = base_face.CenterOfMass
        normal = base_face.normalAt(0.5, 0.5)
        
        # Create offset point
        offset_center = center + normal * offset
        
        # Create datum plane
        name = name or f"DatumPlane_{len(doc.Objects):03d}"
        plane = doc.addObject("Part::Plane", name)
        plane.Length = 50
        plane.Width = 50
        
        # Position the plane
        plane.Placement = FreeCAD.Placement(
            offset_center - FreeCAD.Vector(25, 25, 0),
            FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), normal)
        )
        
        # Make it a datum (reference) appearance
        if hasattr(plane, 'ViewObject'):
            plane.ViewObject.Transparency = 80
            plane.ViewObject.ShapeColor = (0.5, 0.5, 1.0)
        
        doc.recompute()
        FreeCAD.Console.PrintMessage(f"Created offset plane: {name}\n")
        return plane
    
    @staticmethod
    def create_axis_through_points(point1=None, point2=None, name=None):
        """
        Create a datum axis through two points.
        
        Uses selected vertices/points if not provided.
        """
        doc = FreeCAD.ActiveDocument
        if doc is None:
            return None
        
        # Get points from selection if not provided
        if point1 is None or point2 is None:
            points = []
            for sel in FreeCADGui.Selection.getSelectionEx():
                for sub in sel.SubObjects:
                    if isinstance(sub, Part.Vertex):
                        points.append(sub.Point)
                    elif isinstance(sub, Part.Edge) and sub.Curve.TypeId == 'Part::GeomLine':
                        points.append(sub.Vertexes[0].Point)
                        points.append(sub.Vertexes[1].Point)
            
            if len(points) >= 2:
                point1, point2 = points[0], points[1]
        
        if point1 is None or point2 is None:
            FreeCAD.Console.PrintError("Select two points for axis\n")
            return None
        
        # Create line
        name = name or f"DatumAxis_{len(doc.Objects):03d}"
        line = doc.addObject("Part::Line", name)
        line.X1, line.Y1, line.Z1 = point1.x, point1.y, point1.z
        line.X2, line.Y2, line.Z2 = point2.x, point2.y, point2.z
        
        if hasattr(line, 'ViewObject'):
            line.ViewObject.LineColor = (1.0, 0.5, 0.0)
            line.ViewObject.LineWidth = 2.0
        
        doc.recompute()
        return line
    
    @staticmethod
    def create_midplane(face1=None, face2=None, name=None):
        """
        Create a datum plane midway between two parallel faces.
        """
        doc = FreeCAD.ActiveDocument
        if doc is None:
            return None
        
        # Get faces from selection
        if face1 is None or face2 is None:
            faces = []
            for sel in FreeCADGui.Selection.getSelectionEx():
                for sub in sel.SubObjects:
                    if isinstance(sub, Part.Face):
                        faces.append(sub)
            
            if len(faces) >= 2:
                face1, face2 = faces[0], faces[1]
        
        if face1 is None or face2 is None:
            FreeCAD.Console.PrintError("Select two faces for midplane\n")
            return None
        
        # Calculate midpoint
        center1 = face1.CenterOfMass
        center2 = face2.CenterOfMass
        mid_center = (center1 + center2) / 2
        
        # Use normal from first face
        normal = face1.normalAt(0.5, 0.5)
        
        name = name or f"MidPlane_{len(doc.Objects):03d}"
        plane = doc.addObject("Part::Plane", name)
        plane.Length = 50
        plane.Width = 50
        
        plane.Placement = FreeCAD.Placement(
            mid_center - FreeCAD.Vector(25, 25, 0),
            FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), normal)
        )
        
        if hasattr(plane, 'ViewObject'):
            plane.ViewObject.Transparency = 80
            plane.ViewObject.ShapeColor = (0.5, 1.0, 0.5)
        
        doc.recompute()
        return plane


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

def smart_line(sketch, start, end, auto_constrain=True):
    """
    Add a line to sketch with automatic constraint detection.
    
    Args:
        sketch: Target Sketcher object
        start: Start point (x, y) or Vector
        end: End point (x, y) or Vector
        auto_constrain: Apply automatic constraints
    
    Returns:
        Index of the new line element
    """
    if isinstance(start, (tuple, list)):
        start = FreeCAD.Vector(start[0], start[1], 0)
    if isinstance(end, (tuple, list)):
        end = FreeCAD.Vector(end[0], end[1], 0)
    
    # Add the line
    line_idx = sketch.addGeometry(Part.LineSegment(start, end))
    
    if auto_constrain:
        helper = SketchConstraintHelper(sketch)
        
        # Check start point
        start_constraints = helper.suggest_constraints(start)
        for c in start_constraints:
            if c['type'] in ('Coincident', 'PointOnObject'):
                helper.apply_constraint(c, line_idx)
                break
        
        # Check end point
        end_constraints = helper.suggest_constraints(end, start)
        for c in end_constraints:
            if c['type'] in ('Coincident', 'PointOnObject', 'Horizontal', 'Vertical'):
                # Modify to apply to end point
                if c['type'] == 'Coincident':
                    try:
                        target_geo = c['geo_index']
                        point_map = {'start': 1, 'end': 2, 'center': 3}
                        target_point = point_map.get(c['point_type'], 1)
                        sketch.addConstraint(
                            Sketcher.Constraint('Coincident', 
                                                line_idx, 2,  # End point
                                                target_geo, target_point)
                        )
                    except:
                        pass
                elif c['type'] in ('Horizontal', 'Vertical'):
                    helper.apply_constraint(c, line_idx)
    
    return line_idx


def press_pull(distance, symmetric=False):
    """
    Execute press-pull on selected faces.
    
    Args:
        distance: Extrusion distance in mm
        symmetric: Extrude in both directions
    """
    tool = PressPullTool()
    return tool.execute(distance, symmetric)


def toggle_construction():
    """Toggle construction mode for selected sketch elements."""
    ConstructionToggle.toggle_selected()


def offset_plane(distance=10.0):
    """Create a datum plane offset from selected face."""
    return QuickDatumTools.create_offset_plane(offset=distance)
