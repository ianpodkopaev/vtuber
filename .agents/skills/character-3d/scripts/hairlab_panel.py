"""Run this script in the Blender text editor to enable the sidebar for this session."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import hairlab
hairlab.register()
