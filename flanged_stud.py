"""
OnShape Helpers - Flanged Stud Generator
==========================================

Parametric generator for flanged mounting studs with:
- Configurable flange shape (round, square, rounded rectangle)
- Threaded stud (modeled or cosmetic)
- Mounting hole patterns
- Optional bore hole for sensors/wiring
- Spreadsheet-linked parameters
"""

import FreeCAD
import FreeCADGui
import Part
import math
from core_utils import (
    get_thread_spec, get_clearance_hole,
    ParametricSpreadsheet, PresetManager,
    create_unique_name, mm, deg
)
from thread_generator import ModeledThreadGenerator, CosmeticThreadGenerator


class FlangeShape:
    """Enumeration of flange shapes."""
    ROUND = "round"
    SQUARE = "square"
    ROUNDED_RECT = "rounded_rectangle"


class MountingPattern:
    """Enumeration of mounting hole patterns."""
    NONE = "none"
    CIRCULAR_4 = "circular_4"
    CIRCULAR_6 = "circular_6"
    RECTANGULAR_4 = "rectangular_4"


class FlangedStudParameters:
    """
    Container for all flanged stud parameters.
    
    Provides validation and default values.
    """
    
    def __init__(self):
        # Flange parameters
        self.flange_shape = FlangeShape.ROUNDED_RECT
        self.flange_width = 28.0       # mm (X dimension for rect, diameter for round)
        self.flange_length = 28.0      # mm (Y dimension, ignored for round)
        self.flange_thickness = 2.25   # mm
        self.flange_corner_radius = 8.0  # mm (for rounded rect)
        
        # Stud parameters
        self.stud_thread_spec = "3/8-24"
        self.stud_length = 16.0        # mm
        self.stud_modeled_threads = True
        
        # Bore hole (for thermocouple, wiring, etc.)
        self.bore_enabled = True
        self.bore_diameter = 2.0       # mm
        self.bore_depth = None         # None = through, else blind depth from stud end
        
        # Mounting holes
        self.mounting_pattern = MountingPattern.CIRCULAR_4
        self.mounting_hole_spec = "M3"  # Thread spec for tapped holes
        self.mounting_bcd = 19.0       # Bolt circle diameter (mm)
        self.mounting_through = True   # True = through holes, False = tapped
        self.mounting_hole_depth = 6.0 # Depth for blind tapped holes
        
        # Orientation
        self.stud_direction = "down"   # "up" or "down" relative to flange top
    
    def validate(self):
        """Validate parameter combinations."""
        errors = []
        
        if self.flange_thickness < 1.0:
            errors.append("Flange thickness should be >= 1mm")
        
        if self.stud_length < 3.0:
            errors.append("Stud length should be >= 3mm")
        
        if self.bore_enabled and self.bore_diameter >= self.get_stud_minor_dia():
            errors.append("Bore diameter must be less than thread minor diameter")
        
        if self.mounting_bcd >= self.flange_width - 4:
            errors.append("Mounting BCD too large for flange size")
        
        return errors
    
    def get_stud_major_dia(self):
        """Get stud major diameter from thread spec."""
        spec = get_thread_spec(self.stud_thread_spec)
        return spec["major_dia"]
    
    def get_stud_minor_dia(self):
        """Get stud minor diameter from thread spec."""
        spec = get_thread_spec(self.stud_thread_spec)
        return spec["minor_dia"]
    
    def to_dict(self):
        """Convert parameters to dictionary for preset saving."""
        return {
            "flange_shape": self.flange_shape,
            "flange_width": self.flange_width,
            "flange_length": self.flange_length,
            "flange_thickness": self.flange_thickness,
            "flange_corner_radius": self.flange_corner_radius,
            "stud_thread_spec": self.stud_thread_spec,
            "stud_length": self.stud_length,
            "stud_modeled_threads": self.stud_modeled_threads,
            "bore_enabled": self.bore_enabled,
            "bore_diameter": self.bore_diameter,
            "bore_depth": self.bore_depth,
            "mounting_pattern": self.mounting_pattern,
            "mounting_hole_spec": self.mounting_hole_spec,
            "mounting_bcd": self.mounting_bcd,
            "mounting_through": self.mounting_through,
            "mounting_hole_depth": self.mounting_hole_depth,
            "stud_direction": self.stud_direction,
        }
    
    @classmethod
    def from_dict(cls, data):
        """Create parameters from dictionary."""
        params = cls()
        for key, value in data.items():
            if hasattr(params, key):
                setattr(params, key, value)
        return params


class FlangedStudGenerator:
    """
    Generates flanged stud geometry from parameters.
    """
    
    def __init__(self, params):
        """
        Initialize generator with parameters.
        
        Args:
            params: FlangedStudParameters instance
        """
        self.params = params
    
    def _create_flange_profile(self):
        """Create the flange outline as a wire."""
        p = self.params
        
        if p.flange_shape == FlangeShape.ROUND:
            # Circular flange
            circle = Part.makeCircle(
                p.flange_width / 2,
                FreeCAD.Vector(0, 0, 0),
                FreeCAD.Vector(0, 0, 1)
            )
            return Part.Wire([circle])
        
        elif p.flange_shape == FlangeShape.SQUARE:
            # Square flange (no corner radius)
            hw = p.flange_width / 2
            hl = p.flange_length / 2
            points = [
                FreeCAD.Vector(-hw, -hl, 0),
                FreeCAD.Vector(hw, -hl, 0),
                FreeCAD.Vector(hw, hl, 0),
                FreeCAD.Vector(-hw, hl, 0),
                FreeCAD.Vector(-hw, -hl, 0),
            ]
            return Part.makePolygon(points)
        
        elif p.flange_shape == FlangeShape.ROUNDED_RECT:
            # Rounded rectangle
            hw = p.flange_width / 2
            hl = p.flange_length / 2
            r = min(p.flange_corner_radius, hw - 0.1, hl - 0.1)
            
            # Create rounded rectangle using fillet approach
            # First make sharp rectangle
            rect = Part.makePlane(p.flange_width, p.flange_length,
                                  FreeCAD.Vector(-hw, -hl, 0))
            wire = rect.OuterWire
            
            # Fillet corners
            if r > 0:
                try:
                    wire = wire.makeOffset2D(0)  # Clean up wire
                    # Create filleted version using 2D offset trick
                    # Actually, let's build it explicitly
                    
                    edges = []
                    # Bottom edge (with corners)
                    edges.append(Part.makeLine(
                        FreeCAD.Vector(-hw + r, -hl, 0),
                        FreeCAD.Vector(hw - r, -hl, 0)
                    ))
                    # Bottom-right corner
                    edges.append(Part.Arc(
                        FreeCAD.Vector(hw - r, -hl, 0),
                        FreeCAD.Vector(hw, -hl + r * (1 - math.cos(math.pi/4)), 0),
                        FreeCAD.Vector(hw, -hl + r, 0)
                    ).toShape())
                    # Right edge
                    edges.append(Part.makeLine(
                        FreeCAD.Vector(hw, -hl + r, 0),
                        FreeCAD.Vector(hw, hl - r, 0)
                    ))
                    # Top-right corner
                    edges.append(Part.Arc(
                        FreeCAD.Vector(hw, hl - r, 0),
                        FreeCAD.Vector(hw - r * (1 - math.cos(math.pi/4)), hl, 0),
                        FreeCAD.Vector(hw - r, hl, 0)
                    ).toShape())
                    # Top edge
                    edges.append(Part.makeLine(
                        FreeCAD.Vector(hw - r, hl, 0),
                        FreeCAD.Vector(-hw + r, hl, 0)
                    ))
                    # Top-left corner
                    edges.append(Part.Arc(
                        FreeCAD.Vector(-hw + r, hl, 0),
                        FreeCAD.Vector(-hw, hl - r * (1 - math.cos(math.pi/4)), 0),
                        FreeCAD.Vector(-hw, hl - r, 0)
                    ).toShape())
                    # Left edge
                    edges.append(Part.makeLine(
                        FreeCAD.Vector(-hw, hl - r, 0),
                        FreeCAD.Vector(-hw, -hl + r, 0)
                    ))
                    # Bottom-left corner
                    edges.append(Part.Arc(
                        FreeCAD.Vector(-hw, -hl + r, 0),
                        FreeCAD.Vector(-hw + r * (1 - math.cos(math.pi/4)), -hl, 0),
                        FreeCAD.Vector(-hw + r, -hl, 0)
                    ).toShape())
                    
                    wire = Part.Wire(edges)
                except Exception as e:
                    FreeCAD.Console.PrintWarning(f"Fillet failed: {e}, using sharp corners\n")
            
            return wire
        
        else:
            raise ValueError(f"Unknown flange shape: {p.flange_shape}")
    
    def _create_mounting_holes(self):
        """Create mounting hole geometry (as shapes to subtract)."""
        p = self.params
        
        if p.mounting_pattern == MountingPattern.NONE:
            return []
        
        # Determine hole positions
        positions = []
        
        if p.mounting_pattern == MountingPattern.CIRCULAR_4:
            radius = p.mounting_bcd / 2
            for i in range(4):
                angle = math.radians(45 + i * 90)  # Start at 45°
                x = radius * math.cos(angle)
                y = radius * math.sin(angle)
                positions.append(FreeCAD.Vector(x, y, 0))
        
        elif p.mounting_pattern == MountingPattern.CIRCULAR_6:
            radius = p.mounting_bcd / 2
            for i in range(6):
                angle = math.radians(i * 60)
                x = radius * math.cos(angle)
                y = radius * math.sin(angle)
                positions.append(FreeCAD.Vector(x, y, 0))
        
        elif p.mounting_pattern == MountingPattern.RECTANGULAR_4:
            # Use BCD as diagonal
            offset = p.mounting_bcd / 2 / math.sqrt(2)
            positions = [
                FreeCAD.Vector(-offset, -offset, 0),
                FreeCAD.Vector(offset, -offset, 0),
                FreeCAD.Vector(offset, offset, 0),
                FreeCAD.Vector(-offset, offset, 0),
            ]
        
        # Create hole cylinders
        holes = []
        
        if p.mounting_through:
            # Clearance holes (through)
            hole_dia = get_clearance_hole(p.mounting_hole_spec, "normal")
            depth = p.flange_thickness + 1  # Through with margin
        else:
            # Tapped holes (blind)
            spec = get_thread_spec(p.mounting_hole_spec)
            hole_dia = spec["tap_drill"]
            depth = p.mounting_hole_depth
        
        for pos in positions:
            hole = Part.makeCylinder(
                hole_dia / 2,
                depth,
                FreeCAD.Vector(pos.x, pos.y, -0.5),  # Start below surface
                FreeCAD.Vector(0, 0, 1)
            )
            holes.append(hole)
        
        return holes
    
    def _create_bore_hole(self):
        """Create central bore hole for thermocouple/wiring."""
        p = self.params
        
        if not p.bore_enabled:
            return None
        
        # Calculate bore depth
        total_height = p.flange_thickness + p.stud_length
        
        if p.bore_depth is None:
            # Through hole
            depth = total_height + 1
        else:
            # Blind hole from stud end
            depth = p.bore_depth
        
        # Position depends on stud direction
        if p.stud_direction == "down":
            # Stud goes negative Z, bore starts from stud tip
            start_z = -p.stud_length - 0.5
        else:
            # Stud goes positive Z
            start_z = p.flange_thickness + p.stud_length - depth
        
        bore = Part.makeCylinder(
            p.bore_diameter / 2,
            depth + 1,
            FreeCAD.Vector(0, 0, start_z),
            FreeCAD.Vector(0, 0, 1)
        )
        
        return bore
    
    def generate(self):
        """
        Generate the complete flanged stud solid.
        
        Returns:
            Part.Shape (solid)
        """
        p = self.params
        
        # Validate parameters
        errors = p.validate()
        if errors:
            for e in errors:
                FreeCAD.Console.PrintError(f"Parameter error: {e}\n")
            return None
        
        # 1. Create flange body
        flange_wire = self._create_flange_profile()
        flange_face = Part.Face(flange_wire)
        flange_solid = flange_face.extrude(FreeCAD.Vector(0, 0, p.flange_thickness))
        
        # 2. Create stud
        stud_major_dia = p.get_stud_major_dia()
        
        if p.stud_modeled_threads:
            thread_gen = ModeledThreadGenerator(
                p.stud_thread_spec,
                p.stud_length,
                external=True
            )
            stud_shape = thread_gen.generate_simplified()
        else:
            thread_gen = CosmeticThreadGenerator(
                p.stud_thread_spec,
                p.stud_length,
                external=True
            )
            stud_shape = thread_gen.generate()
        
        # Position stud based on direction
        if p.stud_direction == "down":
            # Stud extends in negative Z from bottom of flange
            stud_shape.Placement = FreeCAD.Placement(
                FreeCAD.Vector(0, 0, -p.stud_length),
                FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), 0)
            )
        else:
            # Stud extends in positive Z from top of flange
            stud_shape.Placement = FreeCAD.Placement(
                FreeCAD.Vector(0, 0, p.flange_thickness),
                FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), 0)
            )
        
        # 3. Fuse flange and stud
        try:
            result = flange_solid.fuse(stud_shape)
        except Exception as e:
            FreeCAD.Console.PrintWarning(f"Fuse failed: {e}\n")
            result = flange_solid
        
        # 4. Cut mounting holes
        mounting_holes = self._create_mounting_holes()
        for hole in mounting_holes:
            try:
                result = result.cut(hole)
            except Exception as e:
                FreeCAD.Console.PrintWarning(f"Mounting hole cut failed: {e}\n")
        
        # 5. Cut bore hole
        bore = self._create_bore_hole()
        if bore:
            try:
                result = result.cut(bore)
            except Exception as e:
                FreeCAD.Console.PrintWarning(f"Bore hole cut failed: {e}\n")
        
        # 6. Refine shape
        try:
            result = result.removeSplitter()
        except:
            pass
        
        return result


# ============================================================================
# FREECAD FEATURE CLASS
# ============================================================================

class FlangedStudFeature:
    """
    FreeCAD FeaturePython object for parametric flanged studs.
    """
    
    def __init__(self, obj, params=None):
        """
        Initialize the flanged stud feature.
        
        Args:
            obj: FreeCAD DocumentObject
            params: FlangedStudParameters (uses defaults if None)
        """
        obj.Proxy = self
        
        params = params or FlangedStudParameters()
        
        # Flange properties
        obj.addProperty("App::PropertyEnumeration", "FlangeShape", "Flange",
                       "Flange outline shape")
        obj.FlangeShape = [FlangeShape.ROUND, FlangeShape.SQUARE, FlangeShape.ROUNDED_RECT]
        obj.FlangeShape = params.flange_shape
        
        obj.addProperty("App::PropertyLength", "FlangeWidth", "Flange",
                       "Flange width (X dimension)")
        obj.FlangeWidth = mm(params.flange_width)
        
        obj.addProperty("App::PropertyLength", "FlangeLength", "Flange",
                       "Flange length (Y dimension)")
        obj.FlangeLength = mm(params.flange_length)
        
        obj.addProperty("App::PropertyLength", "FlangeThickness", "Flange",
                       "Flange thickness")
        obj.FlangeThickness = mm(params.flange_thickness)
        
        obj.addProperty("App::PropertyLength", "FlangeCornerRadius", "Flange",
                       "Corner radius for rounded rectangle")
        obj.FlangeCornerRadius = mm(params.flange_corner_radius)
        
        # Stud properties
        obj.addProperty("App::PropertyString", "StudThreadSpec", "Stud",
                       "Thread specification (e.g., 3/8-24, M6)")
        obj.StudThreadSpec = params.stud_thread_spec
        
        obj.addProperty("App::PropertyLength", "StudLength", "Stud",
                       "Stud length")
        obj.StudLength = mm(params.stud_length)
        
        obj.addProperty("App::PropertyBool", "StudModeledThreads", "Stud",
                       "Use 3D modeled threads")
        obj.StudModeledThreads = params.stud_modeled_threads
        
        obj.addProperty("App::PropertyEnumeration", "StudDirection", "Stud",
                       "Stud direction relative to flange")
        obj.StudDirection = ["down", "up"]
        obj.StudDirection = params.stud_direction
        
        # Bore properties
        obj.addProperty("App::PropertyBool", "BoreEnabled", "Bore",
                       "Enable central bore hole")
        obj.BoreEnabled = params.bore_enabled
        
        obj.addProperty("App::PropertyLength", "BoreDiameter", "Bore",
                       "Bore hole diameter")
        obj.BoreDiameter = mm(params.bore_diameter)
        
        obj.addProperty("App::PropertyLength", "BoreDepth", "Bore",
                       "Bore depth (0 = through)")
        obj.BoreDepth = mm(params.bore_depth or 0)
        
        # Mounting hole properties
        obj.addProperty("App::PropertyEnumeration", "MountingPattern", "Mounting",
                       "Mounting hole pattern")
        obj.MountingPattern = [MountingPattern.NONE, MountingPattern.CIRCULAR_4,
                               MountingPattern.CIRCULAR_6, MountingPattern.RECTANGULAR_4]
        obj.MountingPattern = params.mounting_pattern
        
        obj.addProperty("App::PropertyString", "MountingHoleSpec", "Mounting",
                       "Mounting hole thread/size (e.g., M3)")
        obj.MountingHoleSpec = params.mounting_hole_spec
        
        obj.addProperty("App::PropertyLength", "MountingBCD", "Mounting",
                       "Mounting hole bolt circle diameter")
        obj.MountingBCD = mm(params.mounting_bcd)
        
        obj.addProperty("App::PropertyBool", "MountingThrough", "Mounting",
                       "Through holes (vs tapped)")
        obj.MountingThrough = params.mounting_through
        
        obj.addProperty("App::PropertyLength", "MountingHoleDepth", "Mounting",
                       "Tapped hole depth (if not through)")
        obj.MountingHoleDepth = mm(params.mounting_hole_depth)
    
    def execute(self, obj):
        """Regenerate geometry when properties change."""
        # Build parameters from properties
        params = FlangedStudParameters()
        
        params.flange_shape = obj.FlangeShape
        params.flange_width = float(obj.FlangeWidth)
        params.flange_length = float(obj.FlangeLength)
        params.flange_thickness = float(obj.FlangeThickness)
        params.flange_corner_radius = float(obj.FlangeCornerRadius)
        
        params.stud_thread_spec = obj.StudThreadSpec
        params.stud_length = float(obj.StudLength)
        params.stud_modeled_threads = obj.StudModeledThreads
        params.stud_direction = obj.StudDirection
        
        params.bore_enabled = obj.BoreEnabled
        params.bore_diameter = float(obj.BoreDiameter)
        bore_depth = float(obj.BoreDepth)
        params.bore_depth = bore_depth if bore_depth > 0 else None
        
        params.mounting_pattern = obj.MountingPattern
        params.mounting_hole_spec = obj.MountingHoleSpec
        params.mounting_bcd = float(obj.MountingBCD)
        params.mounting_through = obj.MountingThrough
        params.mounting_hole_depth = float(obj.MountingHoleDepth)
        
        # Generate geometry
        generator = FlangedStudGenerator(params)
        shape = generator.generate()
        
        if shape:
            obj.Shape = shape


class ViewProviderFlangedStud:
    """View provider for flanged stud visualization."""
    
    def __init__(self, vobj):
        vobj.Proxy = self
    
    def getIcon(self):
        return ":/icons/PartDesign_Pad.svg"
    
    def attach(self, vobj):
        self.Object = vobj.Object
    
    def updateData(self, obj, prop):
        pass
    
    def onChanged(self, vobj, prop):
        pass
    
    def doubleClicked(self, vobj):
        FreeCADGui.Selection.addSelection(vobj.Object)
        return True


# ============================================================================
# COMMAND FUNCTIONS
# ============================================================================

def create_flanged_stud(params=None, name=None, register_params=True):
    """
    Create a flanged stud feature.
    
    Args:
        params: FlangedStudParameters (uses defaults if None)
        name: Feature name (auto-generated if None)
        register_params: Register with parameters spreadsheet
    
    Returns:
        The created FreeCAD object
    """
    doc = FreeCAD.ActiveDocument
    if doc is None:
        doc = FreeCAD.newDocument("FlangedStud")
    
    params = params or FlangedStudParameters()
    name = name or create_unique_name("FlangedStud", doc)
    
    # Create feature
    obj = doc.addObject("Part::FeaturePython", name)
    FlangedStudFeature(obj, params)
    ViewProviderFlangedStud(obj.ViewObject)
    
    # Register with spreadsheet
    if register_params:
        try:
            sheet = ParametricSpreadsheet(doc)
            param_dict = params.to_dict()
            
            # Convert to spreadsheet format
            sheet_params = {}
            for key, value in param_dict.items():
                if isinstance(value, bool):
                    sheet_params[key] = (str(value), "", key.replace("_", " ").title())
                elif isinstance(value, (int, float)):
                    unit = "mm" if "dia" in key or "length" in key or "thickness" in key or "depth" in key or "radius" in key or "bcd" in key or "width" in key else ""
                    sheet_params[key] = (value, unit, key.replace("_", " ").title())
                else:
                    sheet_params[key] = (str(value), "", key.replace("_", " ").title())
            
            sheet.register_feature(name, sheet_params)
        except Exception as e:
            FreeCAD.Console.PrintWarning(f"Spreadsheet registration failed: {e}\n")
    
    doc.recompute()
    return obj


def create_tech52_thermal_flange():
    """
    Create the Tech52 thermal sensor flanged stud with preset values.
    
    Based on the Tech52 thermal sensor project specifications:
    - 3/8-24 UNF stainless steel stud
    - 28mm square flange with 8mm corner radius
    - 2.25mm flange thickness
    - 4x M3 tapped mounting holes
    - 2mm thermocouple bore
    """
    params = FlangedStudParameters()
    
    # Tech52 specifications
    params.flange_shape = FlangeShape.ROUNDED_RECT
    params.flange_width = 28.0
    params.flange_length = 28.0
    params.flange_thickness = 2.25
    params.flange_corner_radius = 8.0
    
    params.stud_thread_spec = "3/8-24"
    params.stud_length = 16.0
    params.stud_modeled_threads = True
    params.stud_direction = "down"
    
    params.bore_enabled = True
    params.bore_diameter = 2.0
    params.bore_depth = 16.0 - 3.0  # 3mm from stud end = 13mm deep from flange
    
    params.mounting_pattern = MountingPattern.CIRCULAR_4
    params.mounting_hole_spec = "M3"
    params.mounting_bcd = 19.0
    params.mounting_through = False  # Tapped holes
    params.mounting_hole_depth = 6.0
    
    # Save as preset for reuse
    preset_mgr = PresetManager()
    preset_mgr.save_preset("Tech52_Thermal_Flange", "FlangedStud", params.to_dict())
    
    return create_flanged_stud(params, name="Tech52_Flange")
