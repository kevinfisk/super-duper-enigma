"""
OnShape Helpers - FreeCAD Workbench & Toolbar
FreeCAD 1.0 compatible.
"""

import FreeCAD
import FreeCADGui
import os
import sys

FreeCAD.Console.PrintMessage("OnShape Helpers: Loading...\n")

# ============================================================================
# PATH SETUP
# ============================================================================

MODULE_NAME = "FreeCAD_OnShape_Helpers"
ONSHAPE_HELPERS_PATH = None

possible_paths = [
    os.path.join(FreeCAD.getUserAppDataDir(), "Mod", MODULE_NAME),
    os.path.join(FreeCAD.getResourceDir(), "Mod", MODULE_NAME),
]

for p in possible_paths:
    if os.path.exists(p):
        ONSHAPE_HELPERS_PATH = p
        break

if ONSHAPE_HELPERS_PATH is None:
    for p in sys.path:
        candidate = os.path.join(p, MODULE_NAME)
        if os.path.exists(candidate):
            ONSHAPE_HELPERS_PATH = candidate
            break

if ONSHAPE_HELPERS_PATH:
    if ONSHAPE_HELPERS_PATH not in sys.path:
        sys.path.insert(0, ONSHAPE_HELPERS_PATH)
    parent = os.path.dirname(ONSHAPE_HELPERS_PATH)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    FreeCAD.Console.PrintMessage(f"OnShape Helpers path: {ONSHAPE_HELPERS_PATH}\n")


# ============================================================================
# COMMANDS
# ============================================================================

class OSH_CmdThreadedFeature:
    def GetResources(self):
        return {
            'Pixmap': 'PartDesign_Hole',
            'MenuText': 'Threaded Feature',
            'ToolTip': 'Create threaded stud',
        }
    
    def IsActive(self):
        return FreeCAD.ActiveDocument is not None
    
    def Activated(self):
        import importlib
        import traceback
        try:
            from PySide2 import QtWidgets
            
            # 1. Thread specification
            thread_spec, ok = QtWidgets.QInputDialog.getItem(
                None, "Thread Specification", "Select thread:",
                ["3/8-24", "3/8-16", "1/4-20", "1/4-28", "M3", "M4", "M5", "M6", "M8"],
                0, False
            )
            if not ok:
                return
            
            # 2. Length
            length, ok = QtWidgets.QInputDialog.getDouble(
                None, "Thread Length", "Length (mm):", 16.0, 1.0, 500.0, 1
            )
            if not ok:
                return
            
            # 3. Thread class (tightness)
            thread_class, ok = QtWidgets.QInputDialog.getItem(
                None, "Thread Class", "Select fit tolerance:",
                ["2A - Standard fit", "3A - Close fit", "1A - Loose fit"],
                0, False
            )
            if not ok:
                return
            # Extract just the class code
            thread_class = thread_class.split(" ")[0]
            
            # 4. Handedness
            handedness, ok = QtWidgets.QInputDialog.getItem(
                None, "Thread Direction", "Select handedness:",
                ["Right-hand (standard)", "Left-hand"],
                0, False
            )
            if not ok:
                return
            right_handed = "Right" in handedness
            
            # Create the thread
            try:
                tg = importlib.import_module("FreeCAD_OnShape_Helpers.thread_generator")
            except ImportError:
                tg = importlib.import_module("thread_generator")
            
            tg.create_threaded_stud(
                thread_spec=thread_spec, 
                length=length,
                thread_class=thread_class,
                right_handed=right_handed
            )
            
            hand_str = "RH" if right_handed else "LH"
            FreeCAD.Console.PrintMessage(
                f"Created {thread_spec} {hand_str} stud, {length}mm, Class {thread_class}\n"
            )
                    
        except Exception as e:
            FreeCAD.Console.PrintError(f"ThreadedFeature error: {e}\n")
            traceback.print_exc()


class OSH_CmdFlangedStud:
    def GetResources(self):
        return {
            'Pixmap': 'PartDesign_Pad',
            'MenuText': 'Flanged Stud',
            'ToolTip': 'Create parametric flanged mounting stud',
        }
    
    def IsActive(self):
        return FreeCAD.ActiveDocument is not None
    
    def Activated(self):
        import importlib
        import traceback
        try:
            try:
                fs = importlib.import_module("FreeCAD_OnShape_Helpers.flanged_stud")
            except ImportError:
                fs = importlib.import_module("flanged_stud")
            
            fs.create_flanged_stud()
            FreeCAD.Console.PrintMessage("Created FlangedStud\n")
        except Exception as e:
            FreeCAD.Console.PrintError(f"FlangedStud error: {e}\n")
            traceback.print_exc()


class OSH_CmdTech52Flange:
    def GetResources(self):
        return {
            'Pixmap': 'PartDesign_Pad',
            'MenuText': 'Tech52 Thermal Flange',
            'ToolTip': 'Create Tech52 flanged stud preset',
        }
    
    def IsActive(self):
        return FreeCAD.ActiveDocument is not None
    
    def Activated(self):
        import importlib
        import traceback
        try:
            try:
                fs = importlib.import_module("FreeCAD_OnShape_Helpers.flanged_stud")
            except ImportError:
                fs = importlib.import_module("flanged_stud")
            
            fs.create_tech52_thermal_flange()
            FreeCAD.Console.PrintMessage("Created Tech52 Thermal Flange\n")
        except Exception as e:
            FreeCAD.Console.PrintError(f"Tech52Flange error: {e}\n")
            traceback.print_exc()


class OSH_CmdEnclosureBody:
    def GetResources(self):
        return {
            'Pixmap': 'PartDesign_Body',
            'MenuText': 'Enclosure Body',
            'ToolTip': 'Create cylindrical enclosure body',
        }
    
    def IsActive(self):
        return FreeCAD.ActiveDocument is not None
    
    def Activated(self):
        import importlib
        import traceback
        try:
            try:
                eg = importlib.import_module("FreeCAD_OnShape_Helpers.enclosure_generator")
            except ImportError:
                eg = importlib.import_module("enclosure_generator")
            
            eg.create_enclosure_body()
            FreeCAD.Console.PrintMessage("Created EnclosureBody\n")
        except Exception as e:
            FreeCAD.Console.PrintError(f"EnclosureBody error: {e}\n")
            traceback.print_exc()


class OSH_CmdEnclosureLid:
    def GetResources(self):
        return {
            'Pixmap': 'PartDesign_Body',
            'MenuText': 'Enclosure Lid',
            'ToolTip': 'Create snap-fit enclosure lid',
        }
    
    def IsActive(self):
        return FreeCAD.ActiveDocument is not None
    
    def Activated(self):
        import importlib
        import traceback
        try:
            try:
                eg = importlib.import_module("FreeCAD_OnShape_Helpers.enclosure_generator")
            except ImportError:
                eg = importlib.import_module("enclosure_generator")
            
            eg.create_enclosure_lid()
            FreeCAD.Console.PrintMessage("Created EnclosureLid\n")
        except Exception as e:
            FreeCAD.Console.PrintError(f"EnclosureLid error: {e}\n")
            traceback.print_exc()


class OSH_CmdTech52Enclosure:
    def GetResources(self):
        return {
            'Pixmap': 'PartDesign_Body',
            'MenuText': 'Tech52 Enclosure Set',
            'ToolTip': 'Create Tech52 body + lid',
        }
    
    def IsActive(self):
        return FreeCAD.ActiveDocument is not None
    
    def Activated(self):
        import importlib
        import traceback
        try:
            try:
                eg = importlib.import_module("FreeCAD_OnShape_Helpers.enclosure_generator")
            except ImportError:
                eg = importlib.import_module("enclosure_generator")
            
            eg.create_tech52_enclosure()
            FreeCAD.Console.PrintMessage("Created Tech52 Enclosure Set\n")
        except Exception as e:
            FreeCAD.Console.PrintError(f"Tech52Enclosure error: {e}\n")
            traceback.print_exc()


class OSH_CmdPressPull:
    def GetResources(self):
        return {
            'Pixmap': 'PartDesign_Pad',
            'MenuText': 'Press-Pull',
            'ToolTip': 'Extrude/cut from selected face',
        }
    
    def IsActive(self):
        return FreeCAD.ActiveDocument is not None
    
    def Activated(self):
        import importlib
        import traceback
        try:
            from PySide2 import QtWidgets
            
            distance, ok = QtWidgets.QInputDialog.getDouble(
                None, "Press-Pull", "Distance (mm):", 10.0, -1000.0, 1000.0, 2
            )
            if not ok:
                return
            
            try:
                sh = importlib.import_module("FreeCAD_OnShape_Helpers.sketch_helpers")
            except ImportError:
                sh = importlib.import_module("sketch_helpers")
            
            sh.press_pull(distance)
        except Exception as e:
            FreeCAD.Console.PrintError(f"PressPull error: {e}\n")
            traceback.print_exc()


class OSH_CmdToggleConstruction:
    def GetResources(self):
        return {
            'Pixmap': 'Sketcher_ToggleConstruction',
            'MenuText': 'Toggle Construction',
            'ToolTip': 'Toggle sketch element construction mode',
        }
    
    def IsActive(self):
        return FreeCAD.ActiveDocument is not None
    
    def Activated(self):
        import importlib
        import traceback
        try:
            try:
                sh = importlib.import_module("FreeCAD_OnShape_Helpers.sketch_helpers")
            except ImportError:
                sh = importlib.import_module("sketch_helpers")
            
            sh.toggle_construction()
        except Exception as e:
            FreeCAD.Console.PrintError(f"ToggleConstruction error: {e}\n")
            traceback.print_exc()


class OSH_CmdOffsetPlane:
    def GetResources(self):
        return {
            'Pixmap': 'PartDesign_Plane',
            'MenuText': 'Offset Plane',
            'ToolTip': 'Create datum plane from face',
        }
    
    def IsActive(self):
        return FreeCAD.ActiveDocument is not None
    
    def Activated(self):
        import importlib
        import traceback
        try:
            from PySide2 import QtWidgets
            
            distance, ok = QtWidgets.QInputDialog.getDouble(
                None, "Offset Plane", "Distance (mm):", 10.0, -1000.0, 1000.0, 2
            )
            if not ok:
                return
            
            try:
                sh = importlib.import_module("FreeCAD_OnShape_Helpers.sketch_helpers")
            except ImportError:
                sh = importlib.import_module("sketch_helpers")
            
            sh.offset_plane(distance)
        except Exception as e:
            FreeCAD.Console.PrintError(f"OffsetPlane error: {e}\n")
            traceback.print_exc()


class OSH_CmdShowHelp:
    def GetResources(self):
        return {
            'Pixmap': 'help-browser',
            'MenuText': 'Help',
            'ToolTip': 'Show help',
        }
    
    def IsActive(self):
        return True
    
    def Activated(self):
        try:
            from PySide2 import QtWidgets
            QtWidgets.QMessageBox.information(None, "OnShape Helpers", 
                "Toolbar for parametric enclosure design.\n\n"
                "1. Create new document (Ctrl+N)\n"
                "2. Click toolbar button\n"
                "3. Edit in Properties panel")
        except Exception as e:
            FreeCAD.Console.PrintError(f"Help error: {e}\n")


# ============================================================================
# REGISTER COMMANDS
# ============================================================================

FreeCAD.Console.PrintMessage("OnShape Helpers: Registering commands...\n")

FreeCADGui.addCommand('OSH_ThreadedFeature', OSH_CmdThreadedFeature())
FreeCADGui.addCommand('OSH_FlangedStud', OSH_CmdFlangedStud())
FreeCADGui.addCommand('OSH_Tech52Flange', OSH_CmdTech52Flange())
FreeCADGui.addCommand('OSH_EnclosureBody', OSH_CmdEnclosureBody())
FreeCADGui.addCommand('OSH_EnclosureLid', OSH_CmdEnclosureLid())
FreeCADGui.addCommand('OSH_Tech52Enclosure', OSH_CmdTech52Enclosure())
FreeCADGui.addCommand('OSH_PressPull', OSH_CmdPressPull())
FreeCADGui.addCommand('OSH_ToggleConstruction', OSH_CmdToggleConstruction())
FreeCADGui.addCommand('OSH_OffsetPlane', OSH_CmdOffsetPlane())
FreeCADGui.addCommand('OSH_Help', OSH_CmdShowHelp())

FreeCAD.Console.PrintMessage("OnShape Helpers: Commands registered.\n")


# ============================================================================
# WORKBENCH
# ============================================================================

class OnShapeHelpersWorkbench(FreeCADGui.Workbench):
    MenuText = "OnShape Helpers"
    ToolTip = "Parametric design helpers"
    
    def GetClassName(self):
        return "Gui::PythonWorkbench"
    
    def Initialize(self):
        self.list = [
            'OSH_ThreadedFeature',
            'OSH_FlangedStud',
            'Separator',
            'OSH_EnclosureBody',
            'OSH_EnclosureLid',
            'Separator',
            'OSH_PressPull',
            'OSH_ToggleConstruction',
            'OSH_OffsetPlane',
            'Separator',
            'OSH_Help',
        ]
        self.appendToolbar("OnShape Helpers", self.list)
        self.appendMenu("OnShape Helpers", self.list)
        FreeCAD.Console.PrintMessage("OnShape Helpers: Ready!\n")
    
    def Activated(self):
        pass
    
    def Deactivated(self):
        pass


FreeCADGui.addWorkbench(OnShapeHelpersWorkbench())
FreeCAD.Console.PrintMessage("OnShape Helpers: Workbench registered.\n")
