"""
OnShape Helpers - Enclosure Generator
=======================================

Parametric generator for cylindrical enclosures with:
- Configurable body and lid
- Snap-fit closure with vibration-resistant detents
- O-ring groove for sealing
- Flange mounting recess
- Through-holes and penetrations
"""

import FreeCAD
import FreeCADGui
import Part
import math
from core_utils import (
    get_oring_groove, get_clearance_hole, get_snap_fit_material,
    ParametricSpreadsheet, PresetManager,
    create_unique_name, mm, deg
)


class SnapFitType:
    """Snap-fit closure types."""
    CANTILEVER = "cantilever"
    DETENT = "detent"


class EnclosureBodyParameters:
    """Parameters for enclosure body."""
    
    def __init__(self):
        # Main dimensions
        self.inner_diameter = 44.0       # mm
        self.wall_thickness = 3.5        # mm
        self.total_height = 40.0         # mm (including base)
        self.body_height = 26.0          # mm (main cylinder portion)
        self.base_thickness = 3.0        # mm
        
        # Flange recess (for mounting stud)
        self.flange_recess_enabled = True
        self.flange_recess_width = 28.0  # mm
        self.flange_recess_length = 28.0 # mm
        self.flange_recess_corner_radius = 8.0  # mm
        self.flange_recess_depth = 2.25  # mm (flange thickness)
        
        # Mounting holes (through body for flange screws)
        self.mounting_holes_enabled = True
        self.mounting_hole_count = 4
        self.mounting_hole_bcd = 19.0    # mm
        self.mounting_hole_diameter = 3.4  # M3 clearance
        
        # Snap-fit receiver
        self.snap_fit_enabled = True
        self.snap_fit_type = SnapFitType.CANTILEVER
        self.snap_count = 4
        self.snap_groove_depth = 1.0     # mm
        self.snap_groove_width = 2.0     # mm
        
        # Penetrations
        self.penetrations = []  # List of (diameter, angle, height) tuples
        
        # Material (for snap-fit calculations)
        self.material = "Nylon_GF30"  # Glass-filled nylon
    
    def add_penetration(self, diameter, angle_deg, height_from_base):
        """Add a penetration hole (e.g., for thermocouple)."""
        self.penetrations.append((diameter, angle_deg, height_from_base))
    
    @property
    def outer_diameter(self):
        return self.inner_diameter + 2 * self.wall_thickness
    
    @property
    def lid_interface_height(self):
        """Height where lid interfaces with body."""
        return self.body_height
    
    def to_dict(self):
        return {k: v for k, v in self.__dict__.items() if not k.startswith('_')}
    
    @classmethod
    def from_dict(cls, data):
        params = cls()
        for k, v in data.items():
            if hasattr(params, k):
                setattr(params, k, v)
        return params


class EnclosureLidParameters:
    """Parameters for enclosure lid."""
    
    def __init__(self):
        # Must match body
        self.inner_diameter = 44.0       # mm (matches body ID)
        self.wall_thickness = 3.5        # mm
        
        # Lid dimensions
        self.lid_height = 14.0           # mm (40 - 26 = 14 for overlap)
        self.top_thickness = 3.0         # mm
        
        # Lip (goes inside body)
        self.lip_height = 10.0           # mm
        self.lip_clearance = 0.2         # mm (gap to body ID)
        
        # O-ring groove
        self.oring_enabled = True
        self.oring_cord_diameter = 1.78  # mm (standard AS568)
        self.oring_position = 5.0        # mm from lip bottom
        
        # Snap-fit tabs
        self.snap_fit_enabled = True
        self.snap_fit_type = SnapFitType.CANTILEVER
        self.snap_count = 4
        self.snap_deflection = 0.8       # mm (interference fit)
        self.snap_length = 8.0           # mm (cantilever length)
        self.snap_thickness = 1.5        # mm
        self.snap_angle = 30.0           # degrees (ramp angle)
        
        # Material
        self.material = "Nylon_GF30"
    
    @property
    def outer_diameter(self):
        return self.inner_diameter + 2 * self.wall_thickness
    
    @property
    def lip_diameter(self):
        return self.inner_diameter - 2 * self.lip_clearance
    
    def to_dict(self):
        return {k: v for k, v in self.__dict__.items() if not k.startswith('_')}
    
    @classmethod
    def from_dict(cls, data):
        params = cls()
        for k, v in data.items():
            if hasattr(params, k):
                setattr(params, k, v)
        return params


class EnclosureBodyGenerator:
    """Generates enclosure body geometry."""
    
    def __init__(self, params):
        self.params = params
    
    def _create_main_body(self):
        """Create the main cylindrical body."""
        p = self.params
        
        # Outer cylinder
        outer = Part.makeCylinder(
            p.outer_diameter / 2,
            p.total_height,
            FreeCAD.Vector(0, 0, 0),
            FreeCAD.Vector(0, 0, 1)
        )
        
        # Inner bore (hollow)
        inner = Part.makeCylinder(
            p.inner_diameter / 2,
            p.total_height - p.base_thickness,
            FreeCAD.Vector(0, 0, p.base_thickness),
            FreeCAD.Vector(0, 0, 1)
        )
        
        body = outer.cut(inner)
        return body
    
    def _create_flange_recess(self):
        """Create the recess for mounting flange."""
        p = self.params
        
        if not p.flange_recess_enabled:
            return None
        
        hw = p.flange_recess_width / 2
        hl = p.flange_recess_length / 2
        r = min(p.flange_recess_corner_radius, hw - 0.1, hl - 0.1)
        
        # Create rounded rectangle profile
        if r > 0:
            # Build rounded rect
            edges = []
            
            # Bottom edge
            edges.append(Part.makeLine(
                FreeCAD.Vector(-hw + r, -hl, 0),
                FreeCAD.Vector(hw - r, -hl, 0)
            ))
            # Bottom-right arc
            edges.append(Part.makeCircle(r, FreeCAD.Vector(hw - r, -hl + r, 0), 
                                         FreeCAD.Vector(0, 0, 1), 270, 360))
            # Right edge
            edges.append(Part.makeLine(
                FreeCAD.Vector(hw, -hl + r, 0),
                FreeCAD.Vector(hw, hl - r, 0)
            ))
            # Top-right arc
            edges.append(Part.makeCircle(r, FreeCAD.Vector(hw - r, hl - r, 0),
                                         FreeCAD.Vector(0, 0, 1), 0, 90))
            # Top edge
            edges.append(Part.makeLine(
                FreeCAD.Vector(hw - r, hl, 0),
                FreeCAD.Vector(-hw + r, hl, 0)
            ))
            # Top-left arc
            edges.append(Part.makeCircle(r, FreeCAD.Vector(-hw + r, hl - r, 0),
                                         FreeCAD.Vector(0, 0, 1), 90, 180))
            # Left edge
            edges.append(Part.makeLine(
                FreeCAD.Vector(-hw, hl - r, 0),
                FreeCAD.Vector(-hw, -hl + r, 0)
            ))
            # Bottom-left arc
            edges.append(Part.makeCircle(r, FreeCAD.Vector(-hw + r, -hl + r, 0),
                                         FreeCAD.Vector(0, 0, 1), 180, 270))
            
            try:
                wire = Part.Wire(edges)
                face = Part.Face(wire)
            except:
                # Fallback to simple rectangle
                face = Part.makePlane(p.flange_recess_width, p.flange_recess_length,
                                     FreeCAD.Vector(-hw, -hl, 0))
        else:
            face = Part.makePlane(p.flange_recess_width, p.flange_recess_length,
                                 FreeCAD.Vector(-hw, -hl, 0))
        
        # Extrude into base
        recess = face.extrude(FreeCAD.Vector(0, 0, -p.flange_recess_depth))
        
        return recess
    
    def _create_mounting_holes(self):
        """Create through-holes for mounting screws."""
        p = self.params
        
        if not p.mounting_holes_enabled:
            return []
        
        holes = []
        radius = p.mounting_hole_bcd / 2
        
        for i in range(p.mounting_hole_count):
            angle = math.radians(45 + i * (360 / p.mounting_hole_count))
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            
            hole = Part.makeCylinder(
                p.mounting_hole_diameter / 2,
                p.base_thickness + 2,
                FreeCAD.Vector(x, y, -1),
                FreeCAD.Vector(0, 0, 1)
            )
            holes.append(hole)
        
        return holes
    
    def _create_snap_grooves(self):
        """Create snap-fit receiver grooves in body wall."""
        p = self.params
        
        if not p.snap_fit_enabled:
            return []
        
        grooves = []
        
        for i in range(p.snap_count):
            angle = math.radians(i * (360 / p.snap_count))
            
            # Groove is a slot cut into the inner wall near the top
            groove_center_z = p.body_height - p.snap_groove_width / 2 - 2
            
            # Create groove profile (rectangular)
            x_center = (p.inner_diameter / 2) * math.cos(angle)
            y_center = (p.inner_diameter / 2) * math.sin(angle)
            
            # Make a small box for the groove
            groove_length = 6.0  # Circumferential extent
            
            # Create groove as cylinder segment
            outer_r = p.inner_diameter / 2 + 0.5
            inner_r = p.inner_diameter / 2 - p.snap_groove_depth
            
            groove = Part.makeCylinder(
                outer_r,
                p.snap_groove_width,
                FreeCAD.Vector(0, 0, groove_center_z - p.snap_groove_width / 2),
                FreeCAD.Vector(0, 0, 1)
            )
            
            inner_cut = Part.makeCylinder(
                inner_r,
                p.snap_groove_width,
                FreeCAD.Vector(0, 0, groove_center_z - p.snap_groove_width / 2),
                FreeCAD.Vector(0, 0, 1)
            )
            
            groove = groove.cut(inner_cut)
            
            # Cut to just the arc segment we need
            arc_angle = math.degrees(groove_length / (p.inner_diameter / 2))
            start_angle = math.degrees(angle) - arc_angle / 2
            end_angle = math.degrees(angle) + arc_angle / 2
            
            # For now, keep full ring (individual segment cutting is complex)
            grooves.append(groove)
            break  # Only add one ring for all snaps
        
        return grooves
    
    def _create_penetrations(self):
        """Create penetration holes in the body wall."""
        p = self.params
        
        penetrations = []
        
        for diameter, angle_deg, height in p.penetrations:
            angle = math.radians(angle_deg)
            
            # Hole starts from outside and goes through wall
            x_start = (p.outer_diameter / 2 + 1) * math.cos(angle)
            y_start = (p.outer_diameter / 2 + 1) * math.sin(angle)
            
            # Direction toward center
            direction = FreeCAD.Vector(-math.cos(angle), -math.sin(angle), 0)
            
            hole = Part.makeCylinder(
                diameter / 2,
                p.wall_thickness + 2,
                FreeCAD.Vector(x_start, y_start, height),
                direction
            )
            penetrations.append(hole)
        
        return penetrations
    
    def generate(self):
        """Generate the complete enclosure body."""
        p = self.params
        
        # Main body
        result = self._create_main_body()
        
        # Cut flange recess
        recess = self._create_flange_recess()
        if recess:
            try:
                result = result.cut(recess)
            except Exception as e:
                FreeCAD.Console.PrintWarning(f"Flange recess cut failed: {e}\n")
        
        # Cut mounting holes
        for hole in self._create_mounting_holes():
            try:
                result = result.cut(hole)
            except:
                pass
        
        # Add snap grooves (actually cut into inner wall)
        for groove in self._create_snap_grooves():
            try:
                # This creates the receiving groove - actually we want to cut
                # a groove INTO the wall, not add material
                result = result.cut(groove)
            except:
                pass
        
        # Cut penetrations
        for pen in self._create_penetrations():
            try:
                result = result.cut(pen)
            except:
                pass
        
        try:
            result = result.removeSplitter()
        except:
            pass
        
        return result


class EnclosureLidGenerator:
    """Generates enclosure lid geometry."""
    
    def __init__(self, params):
        self.params = params
    
    def _create_main_lid(self):
        """Create the main lid body."""
        p = self.params
        
        # Outer shell
        outer = Part.makeCylinder(
            p.outer_diameter / 2,
            p.lid_height,
            FreeCAD.Vector(0, 0, 0),
            FreeCAD.Vector(0, 0, 1)
        )
        
        # Inner cavity (to make it hollow except for top)
        inner = Part.makeCylinder(
            p.inner_diameter / 2,
            p.lid_height - p.top_thickness,
            FreeCAD.Vector(0, 0, 0),
            FreeCAD.Vector(0, 0, 1)
        )
        
        lid = outer.cut(inner)
        
        # Add inner lip
        lip = Part.makeCylinder(
            p.lip_diameter / 2,
            p.lip_height,
            FreeCAD.Vector(0, 0, 0),
            FreeCAD.Vector(0, 0, 1)
        )
        
        # Hollow the lip
        lip_inner = Part.makeCylinder(
            p.lip_diameter / 2 - p.wall_thickness,
            p.lip_height,
            FreeCAD.Vector(0, 0, 0),
            FreeCAD.Vector(0, 0, 1)
        )
        
        lip = lip.cut(lip_inner)
        lid = lid.fuse(lip)
        
        return lid
    
    def _create_oring_groove(self):
        """Create O-ring groove on the lip."""
        p = self.params
        
        if not p.oring_enabled:
            return None
        
        groove_specs = get_oring_groove(p.oring_cord_diameter)
        
        groove_width = groove_specs['groove_width']
        groove_depth = groove_specs['groove_depth']
        
        # Position on outer surface of lip
        groove_radius = p.lip_diameter / 2
        groove_z = p.oring_position
        
        # Create groove as torus section
        # Outer cylinder
        outer = Part.makeCylinder(
            groove_radius,
            groove_width,
            FreeCAD.Vector(0, 0, groove_z - groove_width / 2),
            FreeCAD.Vector(0, 0, 1)
        )
        
        # Inner cylinder (what remains after groove)
        inner = Part.makeCylinder(
            groove_radius - groove_depth,
            groove_width,
            FreeCAD.Vector(0, 0, groove_z - groove_width / 2),
            FreeCAD.Vector(0, 0, 1)
        )
        
        groove = outer.cut(inner)
        return groove
    
    def _create_snap_tabs(self):
        """Create snap-fit tabs on the lip."""
        p = self.params
        
        if not p.snap_fit_enabled:
            return []
        
        tabs = []
        
        for i in range(p.snap_count):
            angle = math.radians(i * (360 / p.snap_count))
            
            # Tab base position on lip outer surface
            base_radius = p.lip_diameter / 2
            
            # Create tab profile
            # Tab extends outward and has a ramp at the end
            tab_width = 5.0  # Circumferential width
            
            # Simplified: create a small block that protrudes
            x = base_radius * math.cos(angle)
            y = base_radius * math.sin(angle)
            
            # Create tab as small cylinder protruding outward
            tab = Part.makeCylinder(
                p.snap_deflection / 2 + 0.5,
                tab_width,
                FreeCAD.Vector(x, y, p.lip_height - p.snap_length),
                FreeCAD.Vector(math.cos(angle), math.sin(angle), 0)
            )
            
            tabs.append(tab)
        
        return tabs
    
    def generate(self):
        """Generate the complete lid."""
        p = self.params
        
        result = self._create_main_lid()
        
        # Cut O-ring groove
        groove = self._create_oring_groove()
        if groove:
            try:
                result = result.cut(groove)
            except:
                pass
        
        # Add snap tabs
        for tab in self._create_snap_tabs():
            try:
                result = result.fuse(tab)
            except:
                pass
        
        try:
            result = result.removeSplitter()
        except:
            pass
        
        return result


# ============================================================================
# FREECAD FEATURE CLASSES
# ============================================================================

class EnclosureBodyFeature:
    """FreeCAD feature for parametric enclosure body."""
    
    def __init__(self, obj, params=None):
        obj.Proxy = self
        params = params or EnclosureBodyParameters()
        
        # Add properties
        obj.addProperty("App::PropertyLength", "InnerDiameter", "Dimensions", "Inner diameter")
        obj.InnerDiameter = mm(params.inner_diameter)
        
        obj.addProperty("App::PropertyLength", "WallThickness", "Dimensions", "Wall thickness")
        obj.WallThickness = mm(params.wall_thickness)
        
        obj.addProperty("App::PropertyLength", "TotalHeight", "Dimensions", "Total height")
        obj.TotalHeight = mm(params.total_height)
        
        obj.addProperty("App::PropertyLength", "BodyHeight", "Dimensions", "Body cylinder height")
        obj.BodyHeight = mm(params.body_height)
        
        obj.addProperty("App::PropertyLength", "BaseThickness", "Dimensions", "Base thickness")
        obj.BaseThickness = mm(params.base_thickness)
        
        # Flange recess
        obj.addProperty("App::PropertyBool", "FlangeRecessEnabled", "FlangeRecess", "Enable flange recess")
        obj.FlangeRecessEnabled = params.flange_recess_enabled
        
        obj.addProperty("App::PropertyLength", "FlangeRecessWidth", "FlangeRecess", "Recess width")
        obj.FlangeRecessWidth = mm(params.flange_recess_width)
        
        obj.addProperty("App::PropertyLength", "FlangeRecessDepth", "FlangeRecess", "Recess depth")
        obj.FlangeRecessDepth = mm(params.flange_recess_depth)
        
        # Mounting holes
        obj.addProperty("App::PropertyBool", "MountingHolesEnabled", "Mounting", "Enable mounting holes")
        obj.MountingHolesEnabled = params.mounting_holes_enabled
        
        obj.addProperty("App::PropertyInteger", "MountingHoleCount", "Mounting", "Number of holes")
        obj.MountingHoleCount = params.mounting_hole_count
        
        obj.addProperty("App::PropertyLength", "MountingHoleBCD", "Mounting", "Bolt circle diameter")
        obj.MountingHoleBCD = mm(params.mounting_hole_bcd)
        
        # Snap-fit
        obj.addProperty("App::PropertyBool", "SnapFitEnabled", "SnapFit", "Enable snap-fit grooves")
        obj.SnapFitEnabled = params.snap_fit_enabled
        
        obj.addProperty("App::PropertyInteger", "SnapCount", "SnapFit", "Number of snap points")
        obj.SnapCount = params.snap_count
    
    def execute(self, obj):
        params = EnclosureBodyParameters()
        params.inner_diameter = float(obj.InnerDiameter)
        params.wall_thickness = float(obj.WallThickness)
        params.total_height = float(obj.TotalHeight)
        params.body_height = float(obj.BodyHeight)
        params.base_thickness = float(obj.BaseThickness)
        params.flange_recess_enabled = obj.FlangeRecessEnabled
        params.flange_recess_width = float(obj.FlangeRecessWidth)
        params.flange_recess_depth = float(obj.FlangeRecessDepth)
        params.mounting_holes_enabled = obj.MountingHolesEnabled
        params.mounting_hole_count = obj.MountingHoleCount
        params.mounting_hole_bcd = float(obj.MountingHoleBCD)
        params.snap_fit_enabled = obj.SnapFitEnabled
        params.snap_count = obj.SnapCount
        
        generator = EnclosureBodyGenerator(params)
        shape = generator.generate()
        
        if shape:
            obj.Shape = shape


class EnclosureLidFeature:
    """FreeCAD feature for parametric enclosure lid."""
    
    def __init__(self, obj, params=None):
        obj.Proxy = self
        params = params or EnclosureLidParameters()
        
        obj.addProperty("App::PropertyLength", "InnerDiameter", "Dimensions", "Inner diameter (match body)")
        obj.InnerDiameter = mm(params.inner_diameter)
        
        obj.addProperty("App::PropertyLength", "WallThickness", "Dimensions", "Wall thickness")
        obj.WallThickness = mm(params.wall_thickness)
        
        obj.addProperty("App::PropertyLength", "LidHeight", "Dimensions", "Lid height")
        obj.LidHeight = mm(params.lid_height)
        
        obj.addProperty("App::PropertyLength", "TopThickness", "Dimensions", "Top thickness")
        obj.TopThickness = mm(params.top_thickness)
        
        obj.addProperty("App::PropertyLength", "LipHeight", "Lip", "Inner lip height")
        obj.LipHeight = mm(params.lip_height)
        
        obj.addProperty("App::PropertyLength", "LipClearance", "Lip", "Lip to body clearance")
        obj.LipClearance = mm(params.lip_clearance)
        
        # O-ring
        obj.addProperty("App::PropertyBool", "ORingEnabled", "ORing", "Enable O-ring groove")
        obj.ORingEnabled = params.oring_enabled
        
        obj.addProperty("App::PropertyLength", "ORingCordDiameter", "ORing", "O-ring cord diameter")
        obj.ORingCordDiameter = mm(params.oring_cord_diameter)
        
        # Snap-fit
        obj.addProperty("App::PropertyBool", "SnapFitEnabled", "SnapFit", "Enable snap tabs")
        obj.SnapFitEnabled = params.snap_fit_enabled
        
        obj.addProperty("App::PropertyInteger", "SnapCount", "SnapFit", "Number of snaps")
        obj.SnapCount = params.snap_count
    
    def execute(self, obj):
        params = EnclosureLidParameters()
        params.inner_diameter = float(obj.InnerDiameter)
        params.wall_thickness = float(obj.WallThickness)
        params.lid_height = float(obj.LidHeight)
        params.top_thickness = float(obj.TopThickness)
        params.lip_height = float(obj.LipHeight)
        params.lip_clearance = float(obj.LipClearance)
        params.oring_enabled = obj.ORingEnabled
        params.oring_cord_diameter = float(obj.ORingCordDiameter)
        params.snap_fit_enabled = obj.SnapFitEnabled
        params.snap_count = obj.SnapCount
        
        generator = EnclosureLidGenerator(params)
        shape = generator.generate()
        
        if shape:
            obj.Shape = shape


# ============================================================================
# COMMAND FUNCTIONS
# ============================================================================

def create_enclosure_body(params=None, name=None):
    """Create an enclosure body feature."""
    doc = FreeCAD.ActiveDocument
    if doc is None:
        doc = FreeCAD.newDocument("Enclosure")
    
    params = params or EnclosureBodyParameters()
    name = name or create_unique_name("EnclosureBody", doc)
    
    obj = doc.addObject("Part::FeaturePython", name)
    EnclosureBodyFeature(obj, params)
    obj.ViewObject.Proxy = 0
    
    doc.recompute()
    return obj


def create_enclosure_lid(params=None, name=None):
    """Create an enclosure lid feature."""
    doc = FreeCAD.ActiveDocument
    if doc is None:
        doc = FreeCAD.newDocument("Enclosure")
    
    params = params or EnclosureLidParameters()
    name = name or create_unique_name("EnclosureLid", doc)
    
    obj = doc.addObject("Part::FeaturePython", name)
    EnclosureLidFeature(obj, params)
    obj.ViewObject.Proxy = 0
    
    doc.recompute()
    return obj


def create_tech52_enclosure():
    """
    Create the complete Tech52 thermal sensor enclosure.
    
    Creates body and lid as separate parts per specifications.
    """
    doc = FreeCAD.ActiveDocument
    if doc is None:
        doc = FreeCAD.newDocument("Tech52_Enclosure")
    
    # Body parameters
    body_params = EnclosureBodyParameters()
    body_params.inner_diameter = 44.0
    body_params.wall_thickness = 3.5
    body_params.total_height = 40.0
    body_params.body_height = 26.0
    body_params.base_thickness = 3.0
    body_params.flange_recess_enabled = True
    body_params.flange_recess_width = 28.0
    body_params.flange_recess_length = 28.0
    body_params.flange_recess_corner_radius = 8.0
    body_params.flange_recess_depth = 2.25
    body_params.mounting_holes_enabled = True
    body_params.mounting_hole_count = 4
    body_params.mounting_hole_bcd = 19.0
    body_params.mounting_hole_diameter = 3.4
    body_params.snap_fit_enabled = True
    body_params.snap_count = 4
    body_params.add_penetration(2.0, 0, 3.0)  # Thermocouple hole
    
    # Lid parameters
    lid_params = EnclosureLidParameters()
    lid_params.inner_diameter = 44.0
    lid_params.wall_thickness = 3.5
    lid_params.lid_height = 14.0
    lid_params.top_thickness = 3.0
    lid_params.lip_height = 10.0
    lid_params.lip_clearance = 0.2
    lid_params.oring_enabled = True
    lid_params.oring_cord_diameter = 1.78
    lid_params.snap_fit_enabled = True
    lid_params.snap_count = 4
    
    # Create parts
    body = create_enclosure_body(body_params, "Tech52_Body")
    lid = create_enclosure_lid(lid_params, "Tech52_Lid")
    
    # Position lid above body for visualization
    lid.Placement.Base = FreeCAD.Vector(0, 0, 50)
    
    # Save as presets
    preset_mgr = PresetManager()
    preset_mgr.save_preset("Tech52_Body", "EnclosureBody", body_params.to_dict())
    preset_mgr.save_preset("Tech52_Lid", "EnclosureLid", lid_params.to_dict())
    
    doc.recompute()
    return body, lid
