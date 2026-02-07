# FreeCAD OnShape-Style Helpers

A toolkit that brings OnShape-like workflows to FreeCAD 1.0, designed for embedded product enclosure design.

## Features

### 🔩 Threaded Feature Generator
- **Modeled threads** - Full 3D helical geometry for 3D printing/FEA
- **Cosmetic threads** - Lightweight representation for documentation
- **Thread library** - UNC, UNF, ISO Metric pre-loaded (M2-M12, 1/4" to 1/2")
- **Tapped holes** - Internal thread support with tap drill sizing

### 📦 Enclosure Generator
- **Cylindrical body** - Parametric with wall thickness, base thickness
- **Snap-fit lid** - Cantilever or detent snaps with vibration tolerance
- **O-ring groove** - Standard AS568/ISO 3601 sizing
- **Flange recess** - For mounting stud integration

### 🔧 Flanged Stud Generator
- **Configurable flange** - Round, square, or rounded rectangle
- **Threaded stud** - Any spec from library
- **Mounting holes** - Tapped or clearance, circular or rectangular pattern
- **Bore hole** - For thermocouple/wiring pass-through

### ✏️ Smart Sketch Tools
- **Auto-constraint** - Coincident, horizontal, vertical detection
- **Press-Pull** - OnShape-style automatic extrude/cut
- **Construction toggle** - Quick G-key toggle
- **Quick datums** - Offset planes, midplanes, axes

### 📊 Parametric Control
- **Live preview** - See changes as you edit
- **Spreadsheet integration** - All parameters linked to editable table
- **Presets** - Save/load parameter sets as JSON
- **Import/Export** - Share presets across projects

---

## Installation

### Option 1: User Mod Folder (Recommended)

Copy the entire `FreeCAD_OnShape_Helpers` folder to your FreeCAD Mod directory:

| OS | Path |
|----|------|
| **Windows** | `%APPDATA%\FreeCAD\Mod\` |
| **Linux** | `~/.local/share/FreeCAD/Mod/` |
| **macOS** | `~/Library/Application Support/FreeCAD/Mod/` |

Then restart FreeCAD.

### Option 2: Symlink for Development

```bash
# Linux/macOS
ln -s /path/to/FreeCAD_OnShape_Helpers ~/.local/share/FreeCAD/Mod/OnShapeHelpers

# Windows (PowerShell as Admin)
New-Item -ItemType SymbolicLink -Path "$env:APPDATA\FreeCAD\Mod\OnShapeHelpers" -Target "C:\path\to\FreeCAD_OnShape_Helpers"
```

---

## Quick Start

### Using the Toolbar

After installation, the **OnShape Helpers** toolbar appears in Part Design workbench:

| Button | Function | Shortcut |
|--------|----------|----------|
| 🔩 Threaded Feature | Create threaded stud/hole | `T, F` |
| 📦 Flanged Stud | Parametric flanged mount | `F, S` |
| 🏠 Enclosure Body | Cylindrical enclosure | `E, B` |
| 🔝 Enclosure Lid | Snap-fit lid | `E, L` |
| ⬆️ Press-Pull | Smart extrude/cut | `P, P` |
| ✏️ Toggle Construction | Sketch element toggle | `G` |
| 📐 Offset Plane | Datum plane from face | `D, P` |

### Python Console Usage

```python
# Import the toolkit
from FreeCAD_OnShape_Helpers.flanged_stud import create_flanged_stud, FlangedStudParameters
from FreeCAD_OnShape_Helpers.enclosure_generator import create_enclosure_body, create_enclosure_lid
from FreeCAD_OnShape_Helpers.thread_generator import create_threaded_stud

# Create a flanged stud with custom parameters
params = FlangedStudParameters()
params.stud_thread_spec = "3/8-24"
params.stud_length = 16.0
params.flange_thickness = 2.25
params.flange_width = 28.0
params.flange_corner_radius = 8.0
params.bore_enabled = True
params.bore_diameter = 2.0

stud = create_flanged_stud(params)

# Create enclosure
from FreeCAD_OnShape_Helpers.enclosure_generator import EnclosureBodyParameters

body_params = EnclosureBodyParameters()
body_params.inner_diameter = 44.0
body_params.wall_thickness = 3.5
body_params.total_height = 40.0

body = create_enclosure_body(body_params)
```

---

## Tech52 Thermal Sensor Preset

The toolkit includes presets for the Tech52 industrial thermal sensor project:

```python
# Create complete Tech52 flanged stud
from FreeCAD_OnShape_Helpers.flanged_stud import create_tech52_thermal_flange
flange = create_tech52_thermal_flange()

# Create complete enclosure set (body + lid)
from FreeCAD_OnShape_Helpers.enclosure_generator import create_tech52_enclosure
body, lid = create_tech52_enclosure()
```

**Tech52 Specifications:**
- 3/8"-24 UNF stainless stud
- 28mm square flange, 8mm corner radius, 2.25mm thick
- 4× M3 tapped mounting holes on 19mm BCD
- 2mm thermocouple bore (blind, 3mm from stud tip)
- 44mm ID enclosure, 3.5mm wall, 40mm total height
- Snap-fit lid with O-ring seal

---

## Editing Parameters

### Properties Panel
1. Select the feature in Model tree
2. Open **View → Panels → Properties**
3. Edit values in the Properties panel
4. Press Enter - geometry updates live

### Spreadsheet
All features auto-create entries in `OnShape_Parameters` spreadsheet:
1. Open the spreadsheet (in Model tree)
2. Edit values in column C
3. Press Enter - linked features update

---

## Presets

### Saving a Preset
```python
from FreeCAD_OnShape_Helpers.core_utils import PresetManager

pm = PresetManager()
pm.save_preset("My_Custom_Flange", "FlangedStud", params.to_dict())
```

### Loading a Preset
```python
preset = pm.load_preset("My_Custom_Flange")
params = FlangedStudParameters.from_dict(preset['parameters'])
```

### Export/Import
```python
# Export all presets
pm.export_presets("/path/to/my_presets.json")

# Import (merge with existing)
pm.import_presets("/path/to/shared_presets.json")
```

---

## Thread Library

### Available Threads

**ISO Metric (Coarse):** M2, M2.5, M3, M4, M5, M6, M8, M10, M12

**ISO Metric (Fine):** M3×0.35, M4×0.5, M5×0.5, M6×0.75, M8×1.0, M10×1.0, M10×1.25, M12×1.25, M12×1.5

**UNC (Unified Coarse):** #2-56, #4-40, #6-32, #8-32, #10-24, 1/4-20, 5/16-18, 3/8-16, 7/16-14, 1/2-13

**UNF (Unified Fine):** #2-64, #4-48, #6-40, #8-36, #10-32, 1/4-28, 5/16-24, 3/8-24, 7/16-20, 1/2-20

### Accessing Thread Data
```python
from FreeCAD_OnShape_Helpers.core_utils import get_thread_spec

spec = get_thread_spec("3/8-24")
# Returns: {'major_dia': 9.525, 'pitch': 1.058, 'minor_dia': 8.382, 'tap_drill': 8.5}
```

---

## Snap-Fit Design

The enclosure lid generator calculates snap-fit parameters based on material properties:

| Material | Strain Limit | Friction | Modulus (MPa) |
|----------|-------------|----------|---------------|
| ABS | 2% | 0.35 | 2300 |
| PC | 2% | 0.38 | 2400 |
| Nylon PA66 | 4% | 0.40 | 3000 |
| Nylon GF30 | 1.5% | 0.35 | 9000 |
| POM (Delrin) | 4% | 0.30 | 2800 |

---

## File Structure

```
FreeCAD_OnShape_Helpers/
├── __init__.py              # Package metadata
├── InitGui.py               # Workbench & toolbar registration
├── core_utils.py            # Spreadsheet, presets, utilities
├── thread_generator.py      # Threaded feature generator
├── flanged_stud.py          # Flanged stud generator
├── enclosure_generator.py   # Enclosure body & lid generator
├── sketch_helpers.py        # Smart sketch tools
└── presets/
    ├── hardware_library.json    # Thread specs, O-ring data
    └── user_presets.json        # User-saved presets
```

---

## Troubleshooting

### Toolbar not appearing
1. Check the Mod folder path is correct
2. Restart FreeCAD completely
3. Go to **View → Toolbars** and enable "OnShape Helpers"

### "Module not found" errors
```python
import sys
sys.path.append("/path/to/FreeCAD_OnShape_Helpers")
```

### Thread generation slow
- Use `modeled=False` for cosmetic threads (faster)
- Modeled threads are computationally expensive

### Geometry errors
- Check parameter validation errors in Report View
- Ensure dimensions are physically reasonable (e.g., bore < minor diameter)

---

## Contributing

This toolkit is designed for iteration. Key areas for enhancement:

1. **More snap-fit types** - Add bayonet, twist-lock
2. **Assembly constraints** - Automatic mating
3. **DXF/STEP export** - For manufacturing
4. **Thread visualization** - Cosmetic thread callouts

---

## License

MIT License - Use freely for personal and commercial projects.

---

## Version History

**0.1.0** - Initial prototype
- Threaded feature generator (modeled + cosmetic)
- Flanged stud generator with full parametric control
- Enclosure body/lid with snap-fit and O-ring
- Smart sketch helpers (auto-constraint, press-pull)
- Spreadsheet integration
- Preset save/load/export
# super-duper-enigma
