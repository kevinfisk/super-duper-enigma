"""
OnShape Helpers - Core Utilities
=================================

Spreadsheet integration, parameter management, and common utilities
for the FreeCAD OnShape-style helper toolkit.
"""

import FreeCAD
import FreeCADGui
import json
import os
from pathlib import Path

# ============================================================================
# CONSTANTS
# ============================================================================

PRESETS_DIR = Path(__file__).parent / "presets"
HARDWARE_LIBRARY = PRESETS_DIR / "hardware_library.json"
USER_PRESETS_FILE = PRESETS_DIR / "user_presets.json"

# ============================================================================
# HARDWARE LIBRARY ACCESS
# ============================================================================

_hardware_cache = None

def get_hardware_library():
    """Load and cache the hardware specification library."""
    global _hardware_cache
    if _hardware_cache is None:
        with open(HARDWARE_LIBRARY, 'r') as f:
            _hardware_cache = json.load(f)
    return _hardware_cache


def get_thread_spec(thread_name):
    """
    Get thread specifications by name.
    
    Args:
        thread_name: Thread designation (e.g., "3/8-24", "M3", "M6x0.75")
    
    Returns:
        dict with major_dia, pitch, minor_dia, tap_drill (all in mm)
    """
    lib = get_hardware_library()
    
    # Search through thread families
    for family_name, family in lib["threads"].items():
        specs = family.get("specs", {})
        if thread_name in specs:
            return specs[thread_name]
    
    raise ValueError(f"Thread specification '{thread_name}' not found in library")


def get_oring_groove(cord_diameter):
    """
    Get O-ring groove dimensions for a given cord cross-section.
    
    Args:
        cord_diameter: O-ring cord diameter in mm (e.g., 1.78, 2.62)
    
    Returns:
        dict with groove_width, groove_depth, gland_id_clearance
    """
    lib = get_hardware_library()
    key = str(cord_diameter)
    
    if key in lib["oring_grooves"]["cross_sections"]:
        return lib["oring_grooves"]["cross_sections"][key]
    
    # Find closest match
    available = [float(k) for k in lib["oring_grooves"]["cross_sections"].keys()]
    closest = min(available, key=lambda x: abs(x - cord_diameter))
    FreeCAD.Console.PrintWarning(
        f"O-ring cord {cord_diameter}mm not found, using closest: {closest}mm\n"
    )
    return lib["oring_grooves"]["cross_sections"][str(closest)]


def get_clearance_hole(thread_name, fit="normal"):
    """
    Get clearance hole diameter for a given thread size.
    
    Args:
        thread_name: Thread designation (e.g., "M3", "M4")
        fit: "close", "normal", or "loose"
    
    Returns:
        Clearance hole diameter in mm
    """
    lib = get_hardware_library()
    
    # Normalize thread name (extract base size)
    base = thread_name.split("x")[0].split("-")[0].upper()
    
    if base in lib["clearance_holes"]:
        holes = lib["clearance_holes"][base]
        return holes.get(fit, holes["normal"])
    
    raise ValueError(f"Clearance hole for '{thread_name}' not found")


def get_snap_fit_material(material_name):
    """Get snap-fit material properties."""
    lib = get_hardware_library()
    return lib["snap_fit"]["materials"].get(material_name)


# ============================================================================
# SPREADSHEET INTEGRATION
# ============================================================================

class ParametricSpreadsheet:
    """
    Manages a linked FreeCAD Spreadsheet for parametric feature control.
    
    Creates or connects to a spreadsheet that stores all feature parameters,
    enabling OnShape-style parametric editing via a table interface.
    """
    
    SHEET_NAME = "OnShape_Parameters"
    
    def __init__(self, doc=None):
        """
        Initialize or connect to the parameters spreadsheet.
        
        Args:
            doc: FreeCAD document (uses ActiveDocument if None)
        """
        self.doc = doc or FreeCAD.ActiveDocument
        if self.doc is None:
            raise RuntimeError("No active document. Create or open a document first.")
        
        self.sheet = self._get_or_create_sheet()
        self._row_map = {}  # Maps "FeatureName.param" -> row number
        self._init_header()
    
    def _get_or_create_sheet(self):
        """Get existing sheet or create new one."""
        sheet = self.doc.getObject(self.SHEET_NAME)
        if sheet is None:
            sheet = self.doc.addObject("Spreadsheet::Sheet", self.SHEET_NAME)
            FreeCAD.Console.PrintMessage(f"Created parameters spreadsheet: {self.SHEET_NAME}\n")
        return sheet
    
    def _init_header(self):
        """Initialize spreadsheet header row if empty."""
        if self.sheet.getContents("A1") == "":
            self.sheet.set("A1", "Feature")
            self.sheet.set("B1", "Parameter")
            self.sheet.set("C1", "Value")
            self.sheet.set("D1", "Unit")
            self.sheet.set("E1", "Description")
            
            # Set column widths
            self.sheet.setColumnWidth("A", 120)
            self.sheet.setColumnWidth("B", 100)
            self.sheet.setColumnWidth("C", 80)
            self.sheet.setColumnWidth("D", 50)
            self.sheet.setColumnWidth("E", 200)
            
            # Bold header
            self.sheet.setStyle("A1:E1", "bold", "add")
            self.doc.recompute()
    
    def _find_next_row(self):
        """Find the next empty row in the spreadsheet."""
        row = 2
        while self.sheet.getContents(f"A{row}") != "":
            row += 1
        return row
    
    def _rebuild_row_map(self):
        """Rebuild the internal row mapping from spreadsheet contents."""
        self._row_map = {}
        row = 2
        while True:
            feature = self.sheet.getContents(f"A{row}")
            param = self.sheet.getContents(f"B{row}")
            if feature == "" and param == "":
                break
            if feature and param:
                key = f"{feature}.{param}"
                self._row_map[key] = row
            row += 1
    
    def set_parameter(self, feature_name, param_name, value, unit="", description=""):
        """
        Set or update a parameter in the spreadsheet.
        
        Args:
            feature_name: Name of the feature (e.g., "FlangedStud_001")
            param_name: Parameter name (e.g., "flange_thickness")
            value: Parameter value (number or string)
            unit: Unit string (e.g., "mm", "deg")
            description: Human-readable description
        
        Returns:
            Cell reference for linking (e.g., "OnShape_Parameters.C5")
        """
        key = f"{feature_name}.{param_name}"
        
        self._rebuild_row_map()
        
        if key in self._row_map:
            row = self._row_map[key]
        else:
            row = self._find_next_row()
            self._row_map[key] = row
        
        self.sheet.set(f"A{row}", feature_name)
        self.sheet.set(f"B{row}", param_name)
        self.sheet.set(f"C{row}", str(value))
        self.sheet.set(f"D{row}", unit)
        self.sheet.set(f"E{row}", description)
        
        self.doc.recompute()
        
        return f"{self.SHEET_NAME}.C{row}"
    
    def get_parameter(self, feature_name, param_name):
        """Get a parameter value from the spreadsheet."""
        self._rebuild_row_map()
        key = f"{feature_name}.{param_name}"
        
        if key not in self._row_map:
            return None
        
        row = self._row_map[key]
        return self.sheet.getContents(f"C{row}")
    
    def get_cell_reference(self, feature_name, param_name):
        """
        Get the cell reference for binding to a feature property.
        
        Returns:
            String like "OnShape_Parameters.C5" for use in expressions
        """
        self._rebuild_row_map()
        key = f"{feature_name}.{param_name}"
        
        if key not in self._row_map:
            return None
        
        row = self._row_map[key]
        return f"{self.SHEET_NAME}.C{row}"
    
    def register_feature(self, feature_name, parameters):
        """
        Register all parameters for a feature at once.
        
        Args:
            feature_name: Unique feature identifier
            parameters: dict of {param_name: (value, unit, description)}
        
        Returns:
            dict of {param_name: cell_reference}
        """
        refs = {}
        for param_name, (value, unit, desc) in parameters.items():
            refs[param_name] = self.set_parameter(
                feature_name, param_name, value, unit, desc
            )
        return refs
    
    def delete_feature(self, feature_name):
        """Remove all parameters for a feature from the spreadsheet."""
        self._rebuild_row_map()
        
        rows_to_clear = []
        for key, row in self._row_map.items():
            if key.startswith(f"{feature_name}."):
                rows_to_clear.append(row)
        
        for row in sorted(rows_to_clear, reverse=True):
            # Clear row contents
            for col in ["A", "B", "C", "D", "E"]:
                self.sheet.set(f"{col}{row}", "")
        
        self.doc.recompute()


# ============================================================================
# USER PRESETS MANAGEMENT
# ============================================================================

class PresetManager:
    """
    Manages user-saved feature presets for quick reuse.
    
    Presets are stored as JSON and can be imported/exported.
    """
    
    def __init__(self):
        self.presets_file = USER_PRESETS_FILE
        self.presets = self._load_presets()
    
    def _load_presets(self):
        """Load presets from file."""
        if self.presets_file.exists():
            with open(self.presets_file, 'r') as f:
                return json.load(f)
        return {"version": "1.0", "presets": {}}
    
    def _save_presets(self):
        """Save presets to file."""
        self.presets_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.presets_file, 'w') as f:
            json.dump(self.presets, f, indent=2)
    
    def save_preset(self, name, feature_type, parameters):
        """
        Save a parameter set as a named preset.
        
        Args:
            name: Preset name (e.g., "Tech52_Thermal_Flange")
            feature_type: Feature type (e.g., "FlangedStud", "SnapFitLid")
            parameters: dict of parameter values
        """
        if "presets" not in self.presets:
            self.presets["presets"] = {}
        
        self.presets["presets"][name] = {
            "type": feature_type,
            "parameters": parameters
        }
        self._save_presets()
        FreeCAD.Console.PrintMessage(f"Saved preset: {name}\n")
    
    def load_preset(self, name):
        """
        Load a preset by name.
        
        Returns:
            dict with 'type' and 'parameters' keys, or None if not found
        """
        return self.presets.get("presets", {}).get(name)
    
    def list_presets(self, feature_type=None):
        """
        List available presets.
        
        Args:
            feature_type: Filter by type (optional)
        
        Returns:
            List of preset names
        """
        presets = self.presets.get("presets", {})
        if feature_type:
            return [name for name, data in presets.items() 
                    if data.get("type") == feature_type]
        return list(presets.keys())
    
    def delete_preset(self, name):
        """Delete a preset by name."""
        if name in self.presets.get("presets", {}):
            del self.presets["presets"][name]
            self._save_presets()
            return True
        return False
    
    def export_presets(self, filepath, preset_names=None):
        """
        Export presets to a JSON file.
        
        Args:
            filepath: Output file path
            preset_names: List of preset names to export (all if None)
        """
        if preset_names:
            export_data = {
                "version": "1.0",
                "presets": {name: self.presets["presets"][name] 
                           for name in preset_names 
                           if name in self.presets.get("presets", {})}
            }
        else:
            export_data = self.presets
        
        with open(filepath, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        FreeCAD.Console.PrintMessage(f"Exported presets to: {filepath}\n")
    
    def import_presets(self, filepath, overwrite=False):
        """
        Import presets from a JSON file.
        
        Args:
            filepath: Input file path
            overwrite: If True, overwrite existing presets with same name
        """
        with open(filepath, 'r') as f:
            import_data = json.load(f)
        
        imported = 0
        skipped = 0
        
        for name, data in import_data.get("presets", {}).items():
            if name in self.presets.get("presets", {}) and not overwrite:
                skipped += 1
                continue
            
            if "presets" not in self.presets:
                self.presets["presets"] = {}
            
            self.presets["presets"][name] = data
            imported += 1
        
        self._save_presets()
        FreeCAD.Console.PrintMessage(
            f"Imported {imported} presets, skipped {skipped} (already exist)\n"
        )


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def get_active_body():
    """Get the active PartDesign Body, or create one if needed."""
    doc = FreeCAD.ActiveDocument
    if doc is None:
        raise RuntimeError("No active document")
    
    # Try to get active body from GUI selection
    if FreeCADGui.ActiveDocument:
        sel = FreeCADGui.Selection.getSelection()
        for obj in sel:
            if obj.TypeId == "PartDesign::Body":
                return obj
            if hasattr(obj, "getParentGeoFeatureGroup"):
                body = obj.getParentGeoFeatureGroup()
                if body and body.TypeId == "PartDesign::Body":
                    return body
    
    # Look for any Body in the document
    for obj in doc.Objects:
        if obj.TypeId == "PartDesign::Body":
            return obj
    
    # Create new body
    body = doc.addObject("PartDesign::Body", "Body")
    FreeCAD.Console.PrintMessage("Created new PartDesign Body\n")
    return body


def ensure_sketcher_active():
    """Ensure the Sketcher workbench is active."""
    if FreeCADGui.activeWorkbench().name() != "SketcherWorkbench":
        FreeCADGui.activateWorkbench("SketcherWorkbench")


def ensure_partdesign_active():
    """Ensure the Part Design workbench is active."""
    if FreeCADGui.activeWorkbench().name() != "PartDesignWorkbench":
        FreeCADGui.activateWorkbench("PartDesignWorkbench")


def create_unique_name(base_name, doc=None):
    """
    Create a unique object name in the document.
    
    Args:
        base_name: Base name for the object
        doc: Document (uses ActiveDocument if None)
    
    Returns:
        Unique name string (e.g., "FlangedStud_003")
    """
    doc = doc or FreeCAD.ActiveDocument
    if doc is None:
        return f"{base_name}_001"
    
    existing = [obj.Name for obj in doc.Objects]
    
    counter = 1
    while True:
        name = f"{base_name}_{counter:03d}"
        if name not in existing:
            return name
        counter += 1


def mm(value):
    """Convert value to FreeCAD Length (mm units)."""
    return FreeCAD.Units.Quantity(f"{value} mm")


def deg(value):
    """Convert value to FreeCAD Angle (degree units)."""
    return FreeCAD.Units.Quantity(f"{value} deg")
